"""RecruitHoops handle index — O(1) player<->handle lookup, ranked candidate
leads, and content-verification tiers. Standard library only, bot-compatible.

Drop-in beside the bot (cloud/) or used standalone from product/.
It never sends anything, never guesses a handle into the data, and never
upgrades a tier on its own: candidates are LEADS for a human/searcher to
evidence-check, exactly as work/model/candidate_report.md requires
(held-out hit@1 = 10.2%, hit@10 = 31.5% — the #1 lead is usually wrong).

Tier codes match cloud/match.py exactly:
  l  high      ready/trusted, counted found
  r  medium    check-first, counted found, person reviews before any DM
  u  unproven  listed "(unproven)", NEVER ready/check, NEVER counted found,
               never DM without human proof
  '' blank     none found; never guessed
Filter master rows on `confidence`, NEVER on `status`.

Usage:
  from handle_index import HandleIndex, classify_tier
  idx = HandleIndex.from_master_csv("data/master-handles.csv")
  idx = HandleIndex.from_handles_json("cloud/handles.json")   # or both merged
  idx.lookup("Siena Hoban", school="...", gender="W", division="1")
  idx.lookup_handle("@some.handle")          # reverse: who is this?
  idx.candidates("Jane Doe", jersey=23)      # ranked leads, unverified
  classify_tier({"team_tag": True, "jersey_match": True})     # -> high

CLI (benchmark + smoke):
  python handle_index.py --master ../../work/master-handles.csv \
      --handles ../../recruithoops-bot/cloud/handles.json --bench
  python handle_index.py --master master.csv --candidates "Jane Doe" --jersey 23
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

__all__ = ["HandleIndex", "Player", "Candidate", "TierDecision",
           "classify_tier", "clean_handle", "fold", "name_tokens",
           "name_key", "school_key", "TIER_CODE", "CODE_TIER"]

TIER_CODE = {"high": "l", "medium": "r", "unproven": "u", "blank": "",
             "confirmed": "c", "sheet": "s", "wrong": "x"}
CODE_TIER = {v: k for k, v in TIER_CODE.items() if v}
# Weakest first, mirrors cloud/match.py CODE_STRENGTH: a fallback lookup
# must never upgrade a tier (unproven stays 'u' however it surfaces).
CODE_STRENGTH = {"x": -2, "u": -1, "r": 0, "s": 1, "l": 2, "c": 3, "": -3}
SUFFIXES = frozenset(("jr", "sr", "ii", "iii", "iv", "v"))
_TRANSLITERATE = str.maketrans({
    "ø": "o", "Ø": "o", "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d",
    "Ð": "d", "þ": "th", "Þ": "th", "ß": "ss", "æ": "ae", "Æ": "ae",
    "œ": "oe", "Œ": "oe", "ı": "i", "ŋ": "n", "ħ": "h", "Ħ": "h",
    "ŧ": "t", "Ŧ": "t"})
_NON_LETTER = re.compile(r"[^a-z]")
_NON_ALNUM = re.compile(r"[^a-z0-9]")
_HANDLE_OK = re.compile(r"^[a-z0-9._]{1,30}$")
_JERSEY_RE = re.compile(r"#\s?(\d{1,2})\b")

# Common first-name nicknames seen in handles (nick+last etc. in the model).
# Leads only: a nickname variant is a search lead, never evidence.
NICKNAMES = {
    "alexander": ("alex", "xander"), "alexandra": ("alex", "lexi"),
    "andrew": ("drew", "andy"), "anthony": ("ant", "tony"),
    "benjamin": ("ben", "benji"), "cameron": ("cam",), "charles": ("charlie", "chuck"),
    "christopher": ("chris", "topher"), "daniel": ("dan", "danny"),
    "david": ("dave",), "dominic": ("dom",), "edward": ("ed", "eddie", "ted"),
    "elizabeth": ("liz", "beth", "liza"), "gabriella": ("gabby", "gabi"),
    "isabella": ("bella", "isa", "izzy"), "jacob": ("jake",),
    "james": ("jim", "jimmy", "jamie"), "jennifer": ("jen", "jenny"),
    "jessica": ("jess", "jessie"), "jonathan": ("jon", "jonny"),
    "joseph": ("joe", "joey"), "joshua": ("josh",), "katherine": ("kat", "kate", "katie"),
    "kenneth": ("ken", "kenny"), "madeline": ("maddie", "maddy"),
    "margaret": ("maggie", "meg"), "matthew": ("matt", "matty"),
    "michael": ("mike", "mikey"), "nicholas": ("nick", "nico"),
    "olivia": ("liv", "livvy"), "patrick": ("pat",), "richard": ("rick", "rich", "ricky"),
    "robert": ("rob", "bobby", "bert"), "samuel": ("sam", "sammy"),
    "samantha": ("sam", "sammie"), "sebastian": ("seb", "bash"),
    "stephanie": ("steph",), "theodore": ("theo", "teddy"),
    "thomas": ("tom", "tommy"), "victoria": ("tori", "vicky"),
    "william": ("will", "willie", "liam", "bill"), "zachary": ("zach", "zack"),
    "abigail": ("abby",), "alexis": ("lexi", "lex"), "allison": ("alli", "allie"),
    "catherine": ("cat", "cate"), "danielle": ("dani",), "gabriel": ("gabe",),
    "hannah": ("han",), "jacqueline": ("jackie",), "kaitlyn": ("kait", "katie"),
    "makayla": ("kayla", "mak"), "mckenzie": ("kenzie", "mack"),
    "natasha": ("tasha",), "rebecca": ("becca", "becky"), "sophia": ("soph",),
    "taylor": ("tay",), "vanessa": ("nessa",), "veronica": ("roni",),
}

# Pattern weights = train shares from work/model/candidate_patterns.csv
# (6,204 high-confidence train handles). Ranking only; see candidate_report.md
# for held-out hit rates. School-token patterns are deliberately near-zero:
# only 0.7% of found handles contain a school token/acronym.
PATTERN_WEIGHTS = {
    "first+last": 0.0937, "first.last": 0.0727, "first_last": 0.0488,
    "first+last+digits": 0.0448, "first+last+trail_": 0.0330,
    "first.last+digits": 0.0284, "first_last+digits": 0.0272,
    "first+last+doubled": 0.0155, "first+initial+last": 0.0113,
    "first+last_digits": 0.0100, "lead_+first+last": 0.0094,
    "prefix+firstlast": 0.0081, "first+last.digits": 0.0074,
    "initial+last+digits": 0.0060, "last+first": 0.0050,
    "first_last+trail_": 0.0044, "first.last+trail_": 0.0039,
    "last.first": 0.0036, "first+middle+last": 0.0034,
    "nick+last": 0.0013, "nick.last": 0.0013, "nick_last": 0.0011,
    "initial+last": 0.0021, "first+initial": 0.0010,
    "first_only+digits": 0.0018, "first_only": 0.0016,
    "trunc+last": 0.0024, "first+trunclast": 0.0023,
    "firstlast+jr": 0.0024, "school+last": 0.0007, "last+school": 0.0005,
}
# Trailing-digit frequency (model report): jersey first if known, else these.
COMMON_DIGITS = ("1", "3", "2", "11", "23", "5", "10", "4", "0", "24", "7", "12", "22", "30")
PREFIXES = ("iam", "its", "the", "official", "real", "just")


def _repair_mojibake(text: str) -> str:
    if "Ã" in text or "Â" in text:
        for enc in ("cp1252", "latin-1"):
            try:
                return text.encode(enc).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return text


def fold(text) -> str:
    """Accents gone, lower case, apostrophes/full-stops gone (bot-compatible)."""
    text = _repair_mojibake(str(text or "")).translate(_TRANSLITERATE)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return text.replace("'", "").replace("’", "").replace(".", "")


@lru_cache(maxsize=None)
def _name_tokens_cached(name: str) -> tuple:
    """['Siena','Hoban'] from 'Hoban, Siena' / 'Siena Hoban'; suffix dropped
    unless it IS the name ('IV Pettit' keeps iv, 'John Smith Jr.' drops jr)."""
    parts = [p.strip() for p in fold(name).split(",")]
    parts = [p for p in parts if p and p not in SUFFIXES]
    if len(parts) > 1:
        parts = [parts[1], parts[0], *parts[2:]]
    words = [_NON_LETTER.sub("", w) for w in " ".join(parts).split()]
    words = [w for w in words if w]
    kept = [w for i, w in enumerate(words) if i == 0 or w not in SUFFIXES]
    return tuple(kept if len(kept) >= 2 else words)


def name_tokens(name) -> list:
    return list(_name_tokens_cached(str(name or '')))


def name_key(name) -> str:
    return "".join(name_tokens(name))


def suffix_token(name) -> str:
    """'John Smith Jr.' -> 'jr'; 'IV Pettit' -> '' (it is his name).
    Distinguishes same-name teammates that name_key deliberately merges:
    without it, a Jr's ready handle could surface for his father/teammate."""
    parts = [x.strip() for x in fold(name).split(",")]
    for part in parts[1:]:
        if part in SUFFIXES:
            return part
    words = " ".join(parts).split()
    return words[-1] if len(words) >= 2 and words[-1] in SUFFIXES else ""


def school_key(school) -> str:
    return _NON_ALNUM.sub("", fold(school))


def clean_handle(raw) -> str:
    """'@Jane.Doe ' / 'instagram.com/janedoe/' -> 'janedoe'; '' if invalid.
    A handle with spaces or illegal chars is rejected, never 'fixed' into a
    different account."""
    h = str(raw or "").strip().lower()
    h = re.sub(r"^https?://(www\.)?instagram\.com/", "", h)
    h = h.strip("/").lstrip("@").split("/")[0].split("?")[0]
    return h if _HANDLE_OK.match(h) and not h.startswith(".") and not h.endswith(".") else ""


def _gender(v) -> str:
    t = str(v or "").strip().lower()
    return "M" if t in ("m", "men", "male", "mens", "men's") else \
           "W" if t in ("w", "women", "female", "f", "womens", "women's") else ""


def _division(v) -> str:
    t = str(v or "").strip().lower().removeprefix("division").strip().removeprefix("d").strip()
    if t.endswith(".0"):
        t = t[:-2]
    return t if t in ("1", "2", "3") else ""


@dataclass(frozen=True)
class Player:
    name: str
    school: str = ""
    division: str = ""          # '1'|'2'|'3'|''
    gender: str = ""            # 'M'|'W'|''
    handle: str = ""            # proven handle (high/medium) or ''
    possible_handle: str = ""   # unproven candidate only
    tier: str = "blank"         # high|medium|unproven|blank
    evidence: str = ""
    jersey: str = ""
    source: str = ""

    @property
    def code(self) -> str:
        return TIER_CODE.get(self.tier, "")

    @property
    def counted_found(self) -> bool:
        """Unproven is NEVER counted as found/coverage."""
        return self.tier in ("high", "medium") and bool(self.handle)

    @property
    def url(self) -> str:
        h = self.handle or self.possible_handle
        return f"https://www.instagram.com/{h}/" if h else ""


@dataclass(frozen=True)
class Candidate:
    handle: str
    pattern: str
    score: float                # pattern weight (ranking only, NOT a probability of being right)
    lead_only: bool = True      # always True: evidence-check before any use
    known_owner: str = ""       # set if this handle already belongs to someone else in the index


@dataclass
class TierDecision:
    tier: str                   # high|medium|unproven|blank
    code: str
    counted_found: bool
    dm_allowed: str             # 'ready' | 'check-first' | 'never-without-proof' | 'none'
    reasons: list = field(default_factory=list)


# ---------------------------------------------------------------- tiers
# Evidence keys (booleans) a searcher records from PUBLIC content only:
#   official_school_or_nil  school/NIL page lists this handle for this player
#   team_tag / teammate_tag / coauthor_post   official team/teammate account
#                           tags or co-authors this account as the player
#   recruitment_post        signing/commitment post naming player+school
#   school_content          posts show the player in this school's uniform/
#                           gym/branding, or bio names the school+team
#   jersey_match            visible jersey number matches the roster
#   photo_match             face/photos clearly the same person as roster photo
#   highlight_match         highlights are this player's games/plays
#   name_match              profile name/handle matches the player's name
#   same_person_elsewhere   content is clearly this person, no school tie
#                           (hometown, prior school, family, other sport)
#   conflicting_school      content ties account to a DIFFERENT current school
#   name_only_candidate     best name-pattern candidate, content unseen/neutral
def classify_tier(evidence: dict) -> TierDecision:
    """Content-verification tier. Accuracy over coverage: when in doubt the
    tier goes DOWN, never up. A medium upgrades to high only on an
    independent school tie; name similarity alone is unproven at best."""
    e = {k: bool(v) for k, v in (evidence or {}).items()}
    reasons = []
    if e.get("conflicting_school"):
        return TierDecision("blank", "", False, "none",
                            ["content ties account to a different current school — rejected, leave blank"])
    school_ties = [k for k in ("official_school_or_nil", "team_tag", "teammate_tag",
                               "coauthor_post", "recruitment_post", "school_content")
                   if e.get(k)]
    person_ties = [k for k in ("photo_match", "highlight_match", "jersey_match",
                               "same_person_elsewhere") if e.get(k)]
    if school_ties and (person_ties or e.get("name_match") or
                        "official_school_or_nil" in school_ties or
                        "recruitment_post" in school_ties):
        reasons.append("school tie: " + ", ".join(school_ties))
        if person_ties:
            reasons.append("person tie: " + ", ".join(person_ties))
        return TierDecision("high", "l", True, "ready", reasons)
    if school_ties:
        # School content but nothing tying it to THIS player (could be a
        # teammate/fan/team-adjacent account): check-first, not ready.
        return TierDecision("medium", "r", True, "check-first",
                            ["school tie without person tie: " + ", ".join(school_ties),
                             "upgrade to high only with photo/jersey/highlight/name tie"])
    if len(person_ties) >= 2 or (person_ties and e.get("name_match")):
        return TierDecision("medium", "r", True, "check-first",
                            ["strong content match, no school tie: " + ", ".join(person_ties),
                             "upgrade to high only on a second independent school tie"])
    if person_ties or e.get("name_match") or e.get("name_only_candidate"):
        return TierDecision("unproven", "u", False, "never-without-proof",
                            ["name/weak-content candidate only — listed (unproven), "
                             "excluded from found/coverage, never DM without human proof"])
    return TierDecision("blank", "", False, "none", ["no evidence — leave blank, never guess"])


# ---------------------------------------------------------------- index
class HandleIndex:
    """All lookups O(1) after build. Build once per run, reuse everywhere."""

    def __init__(self, players=()):
        self.players = list(players)
        self.by_player = {}        # (gender, division, name_key, school_key) -> Player
        self.by_name_gender = {}   # (gender, name_key) -> Player, unique only
        self.by_handle = {}        # handle -> [Player] (proven + unproven, tier on Player)
        self.by_token = defaultdict(set)     # name token -> player indexes
        self.by_initials = defaultdict(set)  # 'jd' -> player indexes
        self.by_school = defaultdict(set)    # school_key -> player indexes
        self.by_jersey = defaultdict(set)    # (school_key, jersey) -> player indexes
        self.pattern_counts = Counter()      # template -> found handles matching it
        self._build()

    # -- construction ----------------------------------------------------
    @classmethod
    def from_master_csv(cls, path):
        """Master CSV, filtered on confidence (never status). Unproven rows
        keep instagram_handle blank and carry possible_handle."""
        players = []
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                conf = (row.get("confidence") or "").strip().lower()
                handle = clean_handle(row.get("instagram_handle"))
                possible = clean_handle(row.get("possible_handle"))
                if conf in ("high", "medium") and handle:
                    tier, possible = conf, ""
                elif conf == "unproven" and (possible or handle):
                    tier, possible, handle = "unproven", possible or handle, ""
                else:
                    # Blank, or a stale possible_handle without
                    # confidence=unproven: never imported as a candidate.
                    tier, handle, possible = "blank", "", ""
                evidence = row.get("match_evidence") or ""
                m = _JERSEY_RE.search(evidence)
                players.append(Player(
                    name=(row.get("player_name") or "").strip(),
                    school=(row.get("school") or "").strip(),
                    division=_division(row.get("division")),
                    gender=_gender(row.get("gender")),
                    handle=handle, possible_handle=possible, tier=tier,
                    evidence=evidence, jersey=m.group(1) if m else "",
                    source=row.get("source_batch") or ""))
        return cls(players)

    @classmethod
    def from_handles_json(cls, path):
        """Bot cloud/handles.json: {'handles': {id: handle|[handle,code]},
        'names': {'M|schoolkey|namekey': handle|[handle,code]}, 'ask': [...]}.
        Bare string = ready ('l'); [handle,'r'] check-first; [handle,'u']
        unproven. Names entries become Players; by-id entries are indexed
        by handle so reverse lookup still answers."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        players, seen = [], set()
        for key, value in (data.get("names") or {}).items():
            handle, code = (value if isinstance(value, list) else (value, "l"))
            handle = clean_handle(handle)
            if not handle:
                continue
            gender, _, rest = key.partition("|")
            school_k, _, name_k = rest.partition("|")
            tier = CODE_TIER.get(code, "high")
            players.append(Player(name=name_k, school=school_k, gender=_gender(gender),
                                  handle=handle if tier != "unproven" else "",
                                  possible_handle=handle if tier == "unproven" else "",
                                  tier=tier if tier in ("high", "medium", "unproven") else "high",
                                  source="handles.json:names"))
            seen.add(handle)
        for pid, value in (data.get("handles") or {}).items():
            handle, code = (value if isinstance(value, list) else (value, "l"))
            handle = clean_handle(handle)
            if not handle or handle in seen:
                continue
            tier = CODE_TIER.get(code, "high")
            gender = pid.split(":", 1)[0]
            players.append(Player(name=pid, gender=_gender(gender),
                                  handle=handle if tier != "unproven" else "",
                                  possible_handle=handle if tier == "unproven" else "",
                                  tier=tier if tier in ("high", "medium", "unproven") else "high",
                                  source="handles.json:by-id"))
            seen.add(handle)
        return cls(players)

    def merge(self, other: "HandleIndex") -> "HandleIndex":
        """Master + handles.json in one index. Master rows win; entries from
        `other` are added only when their handle is not already indexed
        (handles.json name keys are pre-folded, so player-key merging would
        double-count). Unproven never displaces high/medium."""
        known = set(self.by_handle)
        extra = [p for p in other.players
                 if (p.handle or p.possible_handle) not in known]
        return HandleIndex([*self.players, *extra])

    def _build(self):
        name_gender_counts = Counter()
        for i, p in enumerate(self.players):
            nk, sk = name_key(p.name), school_key(p.school)
            key = (p.gender, p.division, nk, sk, suffix_token(p.name))
            cur = self.by_player.get(key)
            if cur is None or CODE_STRENGTH[p.code] > CODE_STRENGTH[cur.code]:
                self.by_player[key] = p
            name_gender_counts[(p.gender, nk)] += 1
            for tok in set(name_tokens(p.name)):
                self.by_token[tok].add(i)
            toks = name_tokens(p.name)
            if len(toks) >= 2:
                self.by_initials[toks[0][0] + toks[-1][0]].add(i)
            if sk:
                self.by_school[sk].add(i)
            if p.jersey:
                self.by_jersey[(sk, p.jersey)].add(i)
            for h in (p.handle, p.possible_handle):
                if h:
                    self.by_handle.setdefault(h, []).append(p)
            if p.counted_found:
                self.pattern_counts[self._template(p)] += 1
        for p in self.players:  # unique name+gender only: ambiguity = no answer
            k = (p.gender, name_key(p.name))
            if name_gender_counts[k] == 1 and p.tier != "blank":
                self.by_name_gender[k] = p

    @staticmethod
    def _template(p: Player) -> str:
        """Classify a found handle into a model template (pattern index)."""
        toks = name_tokens(p.name)
        if len(toks) < 2:
            return "other"
        first, last, h = toks[0], toks[-1], p.handle
        core = re.sub(r"\d+$", "", h).rstrip("._")
        digits = h != core
        for sep, label in ((".", "first.last"), ("_", "first_last"), ("", "first+last")):
            if core == first + sep + last:
                return label + ("+digits" if digits else "")
        if core == last + first:
            return "last+first"
        if core.startswith(first) and core.endswith(last):
            return "first+initial+last"
        if core == first[0] + last:
            return "initial+last" + ("+digits" if digits else "")
        if first in core and last in core:
            return "prefix+firstlast"
        return "other"

    # -- lookup ------------------------------------------------------------
    def lookup(self, name, school="", gender="", division=""):
        """Player or None. Exact (gender,division,name,school) first, then
        school-agnostic exact name+gender+division, then unique name+gender.
        Ambiguous name-only matches return None — never a guessed player.
        A returned unproven Player is labelled by .tier; callers must not
        treat it as found (see Player.counted_found)."""
        nk, sk, g, d = name_key(name), school_key(school), _gender(gender), _division(division)
        sfx = suffix_token(name)
        for key in ((g, d, nk, sk, sfx), (g, d, nk, "", sfx), (g, "", nk, sk, sfx)):
            if key in self.by_player:
                return self.by_player[key]
        # division/school may be unknown on one side: scan the token bucket
        hits = [self.players[i] for i in self.by_token.get(name_tokens(name)[-1], ())
                if name_key(self.players[i].name) == nk
                and suffix_token(self.players[i].name) == sfx
                and (not g or self.players[i].gender == g)
                and (not d or not self.players[i].division or self.players[i].division == d)
                and (not sk or not school_key(self.players[i].school)
                     or school_key(self.players[i].school) == sk)]
        found = [p for p in hits if p.tier != "blank"]
        pool = found or hits
        if len({(p.gender, p.division, school_key(p.school)) for p in pool}) == 1 and pool:
            return max(pool, key=lambda p: CODE_STRENGTH[p.code])
        return self.by_name_gender.get((g, nk)) if g else None

    def lookup_handle(self, handle):
        """Reverse O(1): every indexed player claiming this handle (usually
        one; >1 = conflict to resolve before any DM)."""
        return list(self.by_handle.get(clean_handle(handle), ()))

    def teammates(self, school):
        return [self.players[i] for i in self.by_school.get(school_key(school), ())]

    def stats(self) -> dict:
        c = Counter(p.tier for p in self.players)
        return {"players": len(self.players), "high": c["high"], "medium": c["medium"],
                "unproven": c["unproven"], "blank": c["blank"],
                "found_high_plus_medium": c["high"] + c["medium"],
                "handles_indexed": len(self.by_handle),
                "top_patterns": self.pattern_counts.most_common(10)}

    # -- candidate leads ---------------------------------------------------
    def candidates(self, name, school="", jersey="", nicknames=(), top=25,
                   exclude_known=True):
        """Ranked candidate LEADS from model patterns. lead_only=True on
        every row: evidence-check (classify_tier) before recording anything.
        Handles already owned by another indexed player are flagged via
        known_owner and, by default, excluded — a lead that is someone
        else's proven handle is a wrong-DM waiting to happen."""
        toks = name_tokens(name)
        if not toks:
            return []
        first, last = toks[0], toks[-1] if len(toks) > 1 else ""
        middle = toks[1] if len(toks) > 2 else ""
        nicks = list(nicknames) or list(NICKNAMES.get(first, ()))
        digits = ([str(jersey)] if str(jersey).strip() else []) + \
                 [d for d in COMMON_DIGITS if d != str(jersey).strip()]
        raw = []  # (handle, pattern, score)

        def add(handle, pattern, scale=1.0):
            h = clean_handle(handle)
            if h:
                raw.append((h, pattern, PATTERN_WEIGHTS.get(pattern, 0.0005) * scale))

        if last:
            for sep, label in (("", "first+last"), (".", "first.last"), ("_", "first_last")):
                base = first + sep + last
                add(base, label)
                add(base + "_", "first+last+trail_" if not sep else label + "+trail_")
                add(base + base[-1], "first+last+doubled")
                for rank, d in enumerate(digits[:8]):
                    add(base + d, label + "+digits", 1.0 / (1 + rank * 0.55))
                    if sep:
                        add(base + sep + d, "first+last_digits" if sep == "_" else "first+last.digits",
                            1.0 / (1 + rank * 0.55))
            for d in digits[:6]:
                add(first + last + d + "_", "first+last+digits", 0.35 / (1 + digits.index(d) * 0.5))
            add(first + (middle[0] if middle else "") + last, "first+middle+last" if middle else "first+initial+last")
            for initial in "abcdefghijklmnopqrstuvwxyz":  # unknown middle initial (model: 1.1%)
                if initial != (middle[0] if middle else ""):
                    add(first + initial + last, "first+initial+last", 0.06)
            add(last + first, "last+first"); add(last + "." + first, "last.first")
            add(last + "_" + first, "last+first", 0.6)
            for rank, d in enumerate(digits[:5]):
                add(last + first + d, "last+first", 0.5 / (1 + rank * 0.5))
                add(first[0] + last + d, "initial+last+digits", 1.0 / (1 + rank * 0.55))
                add(first[0] + "." + last + d, "initial+last+digits", 0.6 / (1 + rank * 0.55))
                add(first + last[0] + d, "first+initial", 0.8 / (1 + rank * 0.55))
            add(first[0] + last, "initial+last"); add(first + last[0], "first+initial")
            add(first[:3] + last, "trunc+last"); add(first + last[:4], "first+trunclast")
            add(first + last + "jr", "firstlast+jr", 0.7)
            for nick in nicks:
                add(nick + last, "nick+last"); add(nick + "." + last, "nick.last")
                add(nick + "_" + last, "nick_last")
                for rank, d in enumerate(digits[:4]):
                    add(nick + last + d, "nick+last", 0.6 / (1 + rank * 0.5))
            for pre in PREFIXES:
                add(pre + first + last, "prefix+firstlast", 1.0 if pre == "iam" else 0.55)
                add(pre + "." + first + last, "prefix+firstlast", 0.4)
            add("_" + first + last, "lead_+first+last"); add(first + last + "__", "first+last+trail_", 0.4)
            sk = school_key(school)
            if sk:  # near-useless per model (0.7%) — included, ranked last
                add(sk + last, "school+last"); add(last + sk, "last+school")
        for rank, d in enumerate(digits[:6]):
            add(first + d, "first_only+digits", 1.0 / (1 + rank * 0.55))
            add(first + "." + d, "first_only+digits", 0.55 / (1 + rank * 0.55))
        add(first, "first_only")

        best = {}
        for h, pattern, score in raw:
            if h not in best or score > best[h][1]:
                best[h] = (pattern, score)
        out = []
        for h, (pattern, score) in sorted(best.items(), key=lambda kv: -kv[1][1]):
            owners = [p for p in self.by_handle.get(h, ()) if p.counted_found]
            owner = owners[0].name if owners else ""
            if owner and exclude_known:
                continue
            out.append(Candidate(h, pattern, round(score, 6), True, owner))
            if len(out) >= top:
                break
        return out


def benchmark(index: HandleIndex, sample=2000) -> dict:
    """Build/lookup/candidate timings on this machine. Lookup = exact-key
    path a nightly run uses; candidate gen = top-25 leads per player."""
    t0 = time.perf_counter()
    rebuilt = HandleIndex(index.players)
    build_ms = (time.perf_counter() - t0) * 1000
    found = [p for p in index.players if p.counted_found][:sample] or index.players[:sample]
    t0 = time.perf_counter()
    for p in found:
        rebuilt.lookup(p.name, p.school, p.gender, p.division)
    lookup_us = (time.perf_counter() - t0) * 1e6 / max(len(found), 1)
    t0 = time.perf_counter()
    for p in found:
        rebuilt.lookup_handle(p.handle)
    reverse_us = (time.perf_counter() - t0) * 1e6 / max(len(found), 1)
    blanks = [p for p in index.players if p.tier == "blank"][:200] or found[:200]
    t0 = time.perf_counter()
    for p in blanks:
        rebuilt.candidates(p.name, p.school, p.jersey, top=25)
    cand_ms = (time.perf_counter() - t0) * 1000 / max(len(blanks), 1)
    return {"players": len(index.players), "build_ms": round(build_ms, 1),
            "lookup_us_per_player": round(lookup_us, 2),
            "reverse_lookup_us": round(reverse_us, 2),
            "candidate_gen_ms_per_player_top25": round(cand_ms, 3),
            "sample_found": len(found), "sample_blank": len(blanks)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--master", help="master-handles.csv")
    ap.add_argument("--handles", help="cloud/handles.json")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--candidates", metavar="NAME", help="ranked leads for NAME (unverified)")
    ap.add_argument("--school", default=""); ap.add_argument("--jersey", default="")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args(argv)
    index = None
    if args.master:
        index = HandleIndex.from_master_csv(args.master)
    if args.handles:
        other = HandleIndex.from_handles_json(args.handles)
        index = other if index is None else index.merge(other)
    if index is None:
        ap.error("give --master and/or --handles")
    print(json.dumps(index.stats(), indent=1))
    if args.bench:
        print(json.dumps(benchmark(index), indent=1))
    if args.candidates:
        for c in index.candidates(args.candidates, args.school, args.jersey, top=args.top):
            print(f"{c.score:.5f}  @{c.handle}  [{c.pattern}]  LEAD ONLY — evidence-check first"
                  + (f"  (known owner: {c.known_owner})" if c.known_owner else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
