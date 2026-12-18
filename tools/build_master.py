#!/usr/bin/env python3
"""Merge all filled batches into master CSV + xlsx. Idempotent, conflict-detecting.
Master CSV is source of truth; xlsx generated from it.

Nash tiers (filter on confidence, never status):
  high     content evidence ties account to player+school -> found, ready
  medium   strong content similarity, no school tie -> found, check-first
  unproven name-only candidate -> possible_handle column (instagram_handle
           stays blank), status unproven_candidate, match_evidence holds
           the reason; listed "(unproven)" in the bot, NEVER counted as
           found/coverage, never ready, prove before any DM
  blank    none. A possible_handle WITHOUT confidence=unproven is a stale
           queue guess (often already rejected) and is never promoted.
"""
import csv, glob, json, collections, re, unicodedata
from pathlib import Path
WORK = Path(__file__).resolve().parent
BOT = WORK.parent / 'recruithoops-bot'

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii','ignore').decode().lower()
    return ' '.join(re.sub(r'[^a-z0-9 ]',' ',s).split())
def key(r): return (norm(r['player_name']), norm(r['school']), str(r['division']), r['gender'])

def read(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))

# universe base
universe = read(WORK/'universe.csv')
master = {}
for r in universe:
    master[key(r)] = {**r, 'instagram_handle':'','instagram_url':'','possible_handle':'','confidence':'',
                      'match_evidence':'','status':'needs_handle','source_batch':'universe'}
# v3 + handles known via queue status handled in universe build; overlay filled sources in priority order
sources = []
sources += [(BOT/'data/nash_handles.csv','v3')]
sources += [(WORK/'list1-merged.csv','list1')]
sources += [(WORK/'list1-blanks100-filled.csv','list1-ig')]
sources += [(WORK/'settled.csv','settled')]
# Partial recheck files held for a later checkpoint (still being searched;
# remove the stem here to merge it). recheck-d2mpg2: 130/300 searched,
# stopped on a 429 at 2026-12-18 ~11:43 EST, held from sync-2026-12-18.5.
RECHECK_HOLD = set()  # d2mpg2 released 2026-12-18 11:52 EST; pending rows are blank-confidence and skipped by merge
for pat in ('d1-batch*-filled.csv','d1-igblanks-*-filled.csv','d2-batch*-filled.csv',
            'd3-batch*-filled.csv','queue-*-filled.csv','d1-medium-verify-*-filled.csv',
            'd2-medium-verify-*-filled.csv','d3-medium-verify-*-filled.csv',
            'mpg-batch*-filled.csv',  # >=10mpg queue wave
            'innovation-*-filled.csv',  # innovation channels (graph/roster-nil/caption)
            'recheck-*-filled.csv'):  # >=10mpg recheck wave, latest search wins
    for p in sorted(glob.glob(str(WORK/pat))):
        if Path(p).stem in RECHECK_HOLD:
            continue
        sources.append((Path(p), Path(p).stem))

conflicts, shared = [], collections.defaultdict(list)
applied = collections.Counter()
for path, tag in sources:
    if not Path(path).exists(): continue
    for r in read(path):
        # some batches use handle/url/evidence columns and confidence 'blank'
        if not (r.get('instagram_handle') or '').strip() and (r.get('handle') or '').strip():
            r['instagram_handle'] = r['handle']
        if not (r.get('match_evidence') or '').strip() and (r.get('evidence') or '').strip():
            r['match_evidence'] = r['evidence']
        conf = (r.get('confidence') or '').strip().lower()
        if conf == 'blank':
            conf = ''
        r['confidence'] = conf
        k = key(r)
        if not conf:
            # medium-verify blanked a proven-wrong handle: clear it in master
            # (a stale possible_handle on the row is NOT promoted to unproven)
            if 'medium-verify' in tag and k in master and (master[k].get('instagram_handle') or master[k].get('possible_handle')):
                master[k].update(instagram_handle='', instagram_url='', possible_handle='', confidence='',
                                 match_evidence=r.get('match_evidence',''),
                                 status='needs_handle', source_batch=tag)
                applied[tag+'-blanked'] += 1
            continue
        if conf not in ('high', 'medium', 'unproven'):
            continue  # e.g. not_found: recorded nowhere as a handle, never guessed
        # Unproven candidate lives in possible_handle; accept it from
        # instagram_handle/handle too, but store it only as possible_handle.
        raw = ((r.get('possible_handle') or '') if conf == 'unproven' else '') or r.get('instagram_handle') or ''
        # searchers may label the candidate 'handle (unproven)' (Nash tier
        # label); the label is not part of the handle
        h = re.sub(r'\s*\(unproven\)\s*$', '', raw.strip().lower()).lstrip('@')
        if not h: continue
        if k not in master:
            master[k] = {'player_name':r['player_name'],'school':r['school'],'division':r['division'],
                         'gender':r['gender'],'minutes_or_games':r.get('ppg',''),'source':tag,
                         'instagram_handle':'','instagram_url':'','possible_handle':'','confidence':''}
        cur = master[k].get('instagram_handle','') or master[k].get('possible_handle','')
        if cur and cur != h:
            conflicts.append((r['player_name'], r['school'], cur, h, tag))
            # keep higher tier: high > medium > unproven > blank
            rank = {'high':3,'medium':2,'unproven':1}
            if rank.get(conf,0) <= rank.get(master[k].get('confidence',''),0):
                continue
        # Same handle at a weaker tier later (e.g. medium-verify) demotes:
        # source order is priority order, corrections must land.
        if conf == 'unproven':
            master[k].update(instagram_handle='', instagram_url='', possible_handle=h,
                             confidence='unproven',
                             match_evidence=r.get('match_evidence',''),
                             status='unproven_candidate', source_batch=tag)
        else:
            master[k].update(instagram_handle=h, instagram_url=f'https://www.instagram.com/{h}/',
                             possible_handle='', confidence=conf,
                             match_evidence=r.get('match_evidence',''),
                             status='found' if conf=='high' else 'review_before_dm',
                             source_batch=tag)
        applied[tag] += 1

# Cross-player handle corrections (evidence in the named recheck file):
# @imaniimoneaa was a medium for Imani Johnson, Salem (WV) (tagged in
# comments on a Salem HS playoff post), but recheck-d2mpg1 found the
# official Apprentice School gameday post tagging @imaniimoneaa for its
# own Imani Johnson #5 (Fr, Virginia Beach/Salem HS) -- a different
# person from the Salem (WV) RS-Jr. The Apprentice high wins; the wrong
# Salem (WV) medium is blanked, never DM'd. Guarded so it only fires
# while both rows still carry that handle at those tiers.
_appr = master.get(('imani johnson', 'apprentice', '2', 'W'), {})
_salem = master.get(('imani johnson', 'salem wv', '2', 'W'), {})
if (_appr.get('instagram_handle') == 'imaniimoneaa'
        and _appr.get('confidence') == 'high'
        and _salem.get('instagram_handle') == 'imaniimoneaa'
        and _salem.get('confidence') == 'medium'):
    _salem.update(instagram_handle='', instagram_url='', possible_handle='',
                  confidence='',
                  match_evidence=('[recheck-d2mpg1 correction] @imaniimoneaa blanked: '
                                  'official Apprentice School tag ties it to Apprentice '
                                  'Imani Johnson #5 (different person); prior Salem (WV) '
                                  'medium was wrong, do not DM'),
                  status='needs_handle', source_batch='recheck-d2mpg1-correction')
    applied['recheck-d2mpg1-correction-blanked'] += 1

# mark bot-known (in handles.json by ESPN id, not in needs queue)
queue_keys = {key(r) for r in read(WORK/'universe-queue.csv')}
for k, r in master.items():
    # A correction-blanked row is NOT known in the bot: its old entry is
    # wrong-marked, so it stays needs_handle and out of effective-known.
    if (not r.get('instagram_handle') and not r.get('possible_handle')
            and k not in queue_keys
            and not (r.get('source_batch') or '').endswith('-correction')):
        r['status'] = 'known_in_bot_by_id'
rows = sorted(master.values(), key=lambda r:(int(r['division']), r['gender'], r['school'], r['player_name']))
for r in rows:
    if r['instagram_handle']: shared[r['instagram_handle']].append(r['player_name']+'|'+r['school'])
shared = {h:v for h,v in shared.items() if len(set(v))>1}
fields = ['player_name','school','division','gender','minutes_or_games','instagram_handle',
          'instagram_url','possible_handle','confidence','match_evidence','status','source_batch','source']
with open(WORK/'master-handles.csv','w',newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
_c = collections.Counter(r['confidence'] or 'blank' for r in rows)
print('master', len(rows), _c, 'found(high+medium)', _c['high'] + _c['medium'],
      'unproven(not found)', _c['unproven'])
print('applied', dict(applied)); print('conflicts', len(conflicts), conflicts[:10])
print('shared handles', len(shared), list(shared.items())[:10])
json.dump({'conflicts':conflicts,'shared':shared}, open(WORK/'master-conflicts.json','w'), indent=1)

# xlsx
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
wb = Workbook(); hdr = PatternFill('solid', fgColor='990D5B'); hf = Font(color='FFFFFF', bold=True)
def sheet(name, data, cols):
    ws = wb.create_sheet(name) if name != 'Summary' else wb.active
    ws.title = name
    ws.append(cols)
    for c in ws[1]: c.fill = hdr; c.font = hf
    for r in data: ws.append([r.get(c,'') for c in cols])
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    return ws
# Summary
ws = wb.active; ws.title = 'Summary'
ws.append(['Division','Gender','Total','High','Medium','Unproven (not found)','Blank','Found %'])
for c in ws[1]: c.fill = hdr; c.font = hf
for d in '123':
    for g in 'MW':
        sub = [r for r in rows if str(r['division'])==d and r['gender']==g]
        hi = sum(r['confidence']=='high' for r in sub); md = sum(r['confidence']=='medium' for r in sub)
        un = sum(r['confidence']=='unproven' for r in sub)
        ws.append([f'D{d}', g, len(sub), hi, md, un, len(sub)-hi-md-un,
                   round(100*(hi+md)/len(sub),1) if sub else 0])  # found excludes unproven
sheet('All Players', rows, fields)
l1 = read(WORK/'list1-merged.csv'); sheet('List1', l1, list(l1[0].keys()))
l2 = read(BOT/'lists/2-fill-next-whole-season.csv'); sheet('List2', l2, list(l2[0].keys()))
sheet('Missing Queue', [r for r in rows if r['confidence'] in ('', 'unproven')], fields)
sheet('Medium Review', [r for r in rows if r['confidence']=='medium'], fields)
sheet('Unproven Candidates', [r for r in rows if r['confidence']=='unproven'], fields)
wb.save(WORK/'recruithoops-master.xlsx')
print('xlsx saved')
