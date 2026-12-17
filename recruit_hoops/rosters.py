"""Conservative Sidearm, Presto, WMT and generic athlete identity extraction."""
import json
import re
from urllib.parse import urljoin, urlsplit

from .handles import Document, clean_handle, roster_key, global_social_scope

BIO_PATH = re.compile(r'/(?:roster|players|player|bios)/[^?#]+', re.I)
NON_PLAYER_PATH = re.compile(r'/(?:coaches?|staff|staff-directory)(?:/|$)', re.I)


def non_player_bio(url):
    """Explicit staff paths are not athlete identities, even on a roster page."""
    return bool(NON_PLAYER_PATH.search(urlsplit(url or '').path))


def person_name(value):
    value = re.sub(r'\s+', ' ', value).strip()
    # Sidearm often repeats each athlete as both First Last and Last, First.
    if value.count(',') == 1:
        last, first = (part.strip() for part in value.split(','))
        if first.lower().rstrip('.') not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}:
            value = first + ' ' + last
    parts = roster_key(value).split()
    if (not 2 <= len(parts) <= 6 or any(c.isdigit() for c in value)
            or re.search(r'\b(?:roster|basketball|instagram|profile|view|full bio|coaches|team|university|athletics)\b', value, re.I)):
        return ''
    return value


def excluded(node):
    if global_social_scope(node):
        return True
    parent = node
    while parent is not None:
        labels = parent.attrs.get('class', '') + ' ' + parent.attrs.get('id', '')
        if re.search(r'(?:^|[\s_-])(?:coaches?|staff)(?:$|[\s_-])', labels, re.I):
            return True
        parent = parent.parent
    return False


def platform(html):
    low = html.lower()
    return ('sidearm' if 'sidearm' in low else 'presto' if any(x in low for x in ('prestosports', '/bios/'))
            else 'wmt' if any(x in low for x in ('wmt', '__next_data__', '/player/')) else 'generic')


def roster_players(html, url):
    """Only named profile anchors or Person JSON-LD; no name/handle guesses."""
    doc = Document(html).root
    found = {}
    for a in doc.walk():
        if a.tag != 'a' or excluded(a):
            continue
        href = urljoin(url, a.attrs.get('href', ''))
        if (urlsplit(href).hostname != urlsplit(url).hostname
                or not BIO_PATH.search(urlsplit(href).path) or non_player_bio(href)):
            continue
        name = person_name(a.text())
        if not name:
            continue
        key = roster_key(name)
        found.setdefault(key, {'name': name, 'bio_url': href, 'number': '', 'class_year': ''})
        node = a.parent
        for _ in range(4):
            if node is None:
                break
            classes = node.attrs.get('class', '').lower()
            if node.tag in {'tr', 'article', 'li'} or any(x in classes for x in ('roster-player', 'roster-card', 'player-card')):
                for item in node.walk():
                    label = item.attrs.get('class', '').lower()
                    if 'number' in label or 'jersey' in label:
                        match = re.fullmatch(r'#?\s*(\d{1,2})', item.text())
                        if match:
                            found[key]['number'] = match[1]
                    if 'year' in label or 'academic' in label:
                        found[key]['class_year'] = item.text()[:60]
                break
            node = node.parent
    if len(found) < 5:
        # Client-rendered Sidearm rosters (e.g. George Mason) only embed JSON.
        from .sidearm_json import players as embedded
        for row in embedded(html, url):
            found.setdefault(roster_key(row['name']), {k: row[k] for k in ('name', 'bio_url', 'number', 'class_year')})
    return list(found.values())


def card(node, cls):
    """A player row/card. WMT wraps icons in li.social-item and ul.social-links inside the
    row; that icon item is not the card, so keep climbing to the table row."""
    if 'social' in cls:
        return False
    return node.tag in {'tr', 'article', 'li'} or any(x in cls for x in ('roster-player', 'roster-card', 'player-card'))


def extract_handles(html):
    """A labelled athlete or a single named player card, never the team footer."""
    doc = Document(html).root
    found, conflicts = {}, set()
    for a in doc.walk():
        if a.tag != 'a' or excluded(a) or 'instagram.com' not in a.attrs.get('href', ''):
            continue
        handle = clean_handle(a.attrs['href'])
        if not handle:
            continue
        parent, staff_card = a.parent, False
        for _ in range(8):
            if parent is None or parent.tag in {'main', 'body', 'root'}:
                break
            cls = parent.attrs.get('class', '').lower()
            if card(parent, cls):
                staff_card = any(n.tag == 'a' and non_player_bio(n.attrs.get('href', '')) for n in parent.walk())
                break
            parent = parent.parent
        if staff_card:
            continue
        label = a.attrs.get('aria-label', '') or a.attrs.get('title', '')
        m = re.match(r"^(.*?)(?:'s)?\s+(?:on\s+)?Instagram\b", label, re.I)
        name = person_name(m[1]) if m else ''
        if not name:
            parent = a.parent
            for _ in range(8):
                if parent is None or parent.tag in {'main', 'body', 'root'}:
                    break
                cls = parent.attrs.get('class', '').lower()
                if card(parent, cls):
                    profiles = [n for n in parent.walk() if n.tag == 'a' and BIO_PATH.search(n.attrs.get('href', ''))]
                    if any(non_player_bio(n.attrs.get('href', '')) for n in profiles):
                        break
                    names = {person_name(n.text()) for n in profiles} - {''}
                    if len(names) == 1:
                        name = names.pop()
                    break
                parent = parent.parent
        if name:
            key = roster_key(name)
            if key in found and found[key][1] != handle:
                conflicts.add(key)
            found[key] = (name, handle)
    result = {k: v for k, v in found.items() if k not in conflicts}
    if not result:
        # Same school page, embedded Sidearm roster JSON (athlete-level socials only).
        from .sidearm_json import handles as embedded
        result = embedded(html, '')
    return result


def team_accounts(html):
    """Official-site program-labelled links only; return candidates with labels."""
    result = []
    for a in Document(html).root.walk():
        if a.tag != 'a' or 'instagram.com' not in a.attrs.get('href', ''):
            continue
        label = ' '.join((a.text(), a.attrs.get('aria-label', ''), a.attrs.get('title', '')))
        handle = clean_handle(a.attrs.get('href', ''))
        if handle and re.search(r'\b(?:basketball|mbb|wbb)\b', label, re.I):
            result.append({'handle': handle, 'label': label})
    return result
