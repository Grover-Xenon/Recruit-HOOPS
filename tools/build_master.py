#!/usr/bin/env python3
"""Merge all filled batches into master CSV + xlsx. Idempotent, conflict-detecting.
Master CSV is source of truth; xlsx generated from it."""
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
    master[key(r)] = {**r, 'instagram_handle':'','instagram_url':'','confidence':'',
                      'match_evidence':'','status':'needs_handle','source_batch':'universe'}
# v3 + handles known via queue status handled in universe build; overlay filled sources in priority order
sources = []
sources += [(BOT/'data/nash_handles.csv','v3')]
sources += [(WORK/'list1-merged.csv','list1')]
sources += [(WORK/'list1-blanks100-filled.csv','list1-ig')]
sources += [(WORK/'settled.csv','settled')]
for pat in ('d1-batch*-filled.csv','d1-igblanks-*-filled.csv','d2-batch*-filled.csv',
            'd3-batch*-filled.csv','queue-*-filled.csv','d1-medium-verify-*-filled.csv',
            'd2-medium-verify-*-filled.csv','d3-medium-verify-*-filled.csv'):
    for p in sorted(glob.glob(str(WORK/pat))):
        sources.append((Path(p), Path(p).stem))

conflicts, shared = [], collections.defaultdict(list)
applied = collections.Counter()
for path, tag in sources:
    if not Path(path).exists(): continue
    for r in read(path):
        k = key(r)
        if not (r.get('confidence') or '').strip():
            # medium-verify blanked a proven-wrong handle: clear it in master
            if 'medium-verify' in tag and k in master and master[k].get('instagram_handle'):
                master[k].update(instagram_handle='', instagram_url='', confidence='',
                                 match_evidence=r.get('match_evidence',''),
                                 status='needs_handle', source_batch=tag)
                applied[tag+'-blanked'] += 1
            continue
        h = (r.get('instagram_handle') or '').strip().lstrip('@').lower()
        if not h: continue
        if k not in master:
            master[k] = {'player_name':r['player_name'],'school':r['school'],'division':r['division'],
                         'gender':r['gender'],'minutes_or_games':r.get('ppg',''),'source':tag}
        cur = master[k].get('instagram_handle','')
        if cur and cur != h:
            conflicts.append((r['player_name'], r['school'], cur, h, tag))
            # keep higher confidence
            rank = {'high':2,'medium':1}
            if rank.get(r['confidence'],0) <= rank.get(master[k].get('confidence',''),0):
                continue
        master[k].update(instagram_handle=h, instagram_url=f'https://www.instagram.com/{h}/',
                         confidence=r['confidence'].strip().lower(),
                         match_evidence=r.get('match_evidence',''),
                         status='found' if r['confidence']=='high' else 'review_before_dm',
                         source_batch=tag)
        applied[tag] += 1

# mark bot-known (in handles.json by ESPN id, not in needs queue)
queue_keys = {key(r) for r in read(WORK/'universe-queue.csv')}
for k, r in master.items():
    if not r.get('instagram_handle') and k not in queue_keys:
        r['status'] = 'known_in_bot_by_id'
rows = sorted(master.values(), key=lambda r:(int(r['division']), r['gender'], r['school'], r['player_name']))
for r in rows:
    if r['instagram_handle']: shared[r['instagram_handle']].append(r['player_name']+'|'+r['school'])
shared = {h:v for h,v in shared.items() if len(set(v))>1}
fields = ['player_name','school','division','gender','minutes_or_games','instagram_handle',
          'instagram_url','confidence','match_evidence','status','source_batch','source']
with open(WORK/'master-handles.csv','w',newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print('master', len(rows), collections.Counter(r['confidence'] or 'blank' for r in rows))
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
ws.append(['Division','Gender','Total','High','Medium','Blank','Found %'])
for c in ws[1]: c.fill = hdr; c.font = hf
for d in '123':
    for g in 'MW':
        sub = [r for r in rows if str(r['division'])==d and r['gender']==g]
        hi = sum(r['confidence']=='high' for r in sub); md = sum(r['confidence']=='medium' for r in sub)
        ws.append([f'D{d}', g, len(sub), hi, md, len(sub)-hi-md,
                   round(100*(hi+md)/len(sub),1) if sub else 0])
sheet('All Players', rows, fields)
l1 = read(WORK/'list1-merged.csv'); sheet('List1', l1, list(l1[0].keys()))
l2 = read(BOT/'lists/2-fill-next-whole-season.csv'); sheet('List2', l2, list(l2[0].keys()))
sheet('Missing Queue', [r for r in rows if not r['confidence']], fields)
sheet('Medium Review', [r for r in rows if r['confidence']=='medium'], fields)
wb.save(WORK/'recruithoops-master.xlsx')
print('xlsx saved')
