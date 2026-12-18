"""Tests for handle_index. Run: python -m unittest test_handle_index -v
(from product/). No network, no Instagram, stdlib only."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from handle_index import (HandleIndex, Player, benchmark, classify_tier,
                          clean_handle, name_key, name_tokens)

ROWS = [
    # name, school, div, gender, handle, possible, confidence, status, evidence
    ("Jane Doe", "State U", "1", "W", "janedoe23", "", "high", "found", "team tag #23"),
    ("John Smith", "State U", "1", "M", "johnsmith", "", "medium", "found", "photo match"),
    ("John Smith Jr.", "State U", "1", "M", "johnsmithjr", "", "high", "found", "school bio"),
    ("IV Pettit", "Other College", "2", "M", "ivpettit", "", "high", "found", ""),
    ("Hoban, Siena", "Maryville (MO)", "2", "W", "", "sienahoban", "unproven",
     "unproven_candidate", "name-only candidate"),
    ("Stale Guess", "Nowhere", "3", "W", "", "staleguess", "", "needs_handle", "old queue"),
    ("No Handle", "Nowhere", "3", "M", "", "", "", "needs_handle", ""),
    ("Dup Name", "Alpha", "1", "W", "dupalpha", "", "high", "found", ""),
    ("Dup Name", "Beta", "1", "W", "dupbeta", "", "high", "found", ""),
    ("Acuña, José", "State U", "1", "M", "joseacuna", "", "HIGH", "whatever", ""),
]


def write_master(tmp):
    path = Path(tmp) / "master.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["player_name", "school", "division", "gender", "minutes_or_games",
                    "instagram_handle", "instagram_url", "possible_handle",
                    "confidence", "match_evidence", "status", "source_batch", "source"])
        for r in ROWS:
            w.writerow([r[0], r[1], r[2], r[3], "20min/10gp", r[4], "", r[5],
                        r[6], r[7 + 1], r[7], "test", "test"])
    return path


class IndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.idx = HandleIndex.from_master_csv(write_master(cls.tmp.name))

    def test_confidence_not_status(self):  # status='whatever', confidence=HIGH still imports
        p = self.idx.lookup("Jose Acuna", "State U", "M", "1")
        self.assertEqual((p.handle, p.tier), ("joseacuna", "high"))

    def test_exact_lookup_and_url(self):
        p = self.idx.lookup("Jane Doe", "State U", "W", "1")
        self.assertEqual(p.code, "l"); self.assertTrue(p.counted_found)
        self.assertEqual(p.url, "https://www.instagram.com/janedoe23/")
        self.assertEqual(p.jersey, "23")  # parsed from evidence #23

    def test_medium_is_check_first_code_r(self):
        p = self.idx.lookup("John Smith", "State U", "M", "1")
        self.assertEqual((p.tier, p.code), ("medium", "r"))

    def test_jr_teammates_do_not_merge(self):
        # name_key merges Jr by design (bot-compatible); school+name lookup
        # must still surface a player, and reverse lookup separates handles.
        self.assertEqual(name_key("John Smith Jr."), name_key("John Smith"))
        self.assertEqual(self.idx.lookup_handle("johnsmithjr")[0].tier, "high")
        self.assertEqual(self.idx.lookup_handle("@JohnSmith")[0].tier, "medium")
        self.assertEqual(self.idx.lookup("John Smith", "State U", "M", "1").handle, "johnsmith")
        self.assertEqual(self.idx.lookup("John Smith Jr.", "State U", "M", "1").handle, "johnsmithjr")

    def test_iv_is_a_name_not_suffix(self):
        self.assertEqual(name_tokens("IV Pettit"), ["iv", "pettit"])
        self.assertEqual(self.idx.lookup("IV Pettit", "Other College", "M", "2").handle, "ivpettit")

    def test_unproven_never_counted_found(self):
        p = self.idx.lookup("Siena Hoban", "Maryville (MO)", "W", "2")
        self.assertEqual((p.tier, p.code, p.handle, p.possible_handle),
                         ("unproven", "u", "", "sienahoban"))
        self.assertFalse(p.counted_found)
        s = self.idx.stats()
        self.assertEqual(s["found_high_plus_medium"], s["high"] + s["medium"])
        self.assertEqual(s["unproven"], 1)

    def test_stale_possible_without_unproven_confidence_ignored(self):
        p = self.idx.lookup("Stale Guess", "Nowhere", "W", "3")
        self.assertEqual((p.tier, p.possible_handle), ("blank", ""))
        self.assertEqual(self.idx.lookup_handle("staleguess"), [])

    def test_blank_and_missing(self):
        self.assertEqual(self.idx.lookup("No Handle", "Nowhere", "M", "3").tier, "blank")
        self.assertIsNone(self.idx.lookup("Nobody Here", "Nowhere", "M", "3"))

    def test_ambiguous_name_only_returns_none(self):
        self.assertIsNone(self.idx.lookup("Dup Name", gender="W"))
        self.assertEqual(self.idx.lookup("Dup Name", "Alpha", "W", "1").handle, "dupalpha")

    def test_reverse_lookup_conflict_visible(self):
        idx = HandleIndex([Player("A One", "X", "1", "M", "shared", tier="high"),
                           Player("B Two", "Y", "1", "M", "shared", tier="high")])
        self.assertEqual(len(idx.lookup_handle("shared")), 2)

    def test_handles_json_codes(self):
        path = Path(self.tmp.name) / "handles.json"
        path.write_text(json.dumps({
            "handles": {"M:1": "readyguy", "W:2": ["checkgal", "r"], "W:3": ["maybe", "u"]},
            "names": {"W|stateu|janedoe": "janedoe23", "M|stateu|johnsmith": ["johnsmith", "r"]},
            "ask": ["checkgal"]}))
        idx = HandleIndex.from_handles_json(path)
        self.assertEqual(idx.lookup_handle("readyguy")[0].tier, "high")
        self.assertEqual(idx.lookup_handle("checkgal")[0].tier, "medium")
        u = idx.lookup_handle("maybe")[0]
        self.assertEqual((u.tier, u.handle, u.possible_handle), ("unproven", "", "maybe"))
        self.assertFalse(u.counted_found)

    def test_merge_unproven_never_displaces_high(self):
        a = HandleIndex([Player("Jane Doe", "State U", "1", "W", "janedoe23", tier="high")])
        b = HandleIndex([Player("Jane Doe", "State U", "1", "W", "",
                                possible_handle="janedoe", tier="unproven")])
        p = a.merge(b).lookup("Jane Doe", "State U", "W", "1")
        self.assertEqual((p.tier, p.handle), ("high", "janedoe23"))

    def test_clean_handle(self):
        self.assertEqual(clean_handle("@Jane.Doe "), "jane.doe")
        self.assertEqual(clean_handle("https://www.instagram.com/janedoe/"), "janedoe")
        self.assertEqual(clean_handle("not a handle"), "")
        self.assertEqual(clean_handle(".leadingdot"), "")

    def test_candidates_ranked_leads_only(self):
        cands = self.idx.candidates("Jane Doe", "State U", jersey=23, top=10)
        self.assertTrue(cands and all(c.lead_only for c in cands))
        self.assertEqual(cands[0].handle, "janedoe")       # first+last, top model pattern
        handles = [c.handle for c in cands]
        self.assertIn("jane.doe", handles)
        self.assertNotIn("janedoe23", handles)             # known owner excluded
        scores = [c.score for c in cands]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_candidates_jersey_digit_boosted_and_nickname(self):
        cands = self.idx.candidates("William Smith", jersey=7, top=60)
        handles = [c.handle for c in cands]
        self.assertIn("williamsmith7", handles)
        self.assertTrue(any(h.startswith("will") and "smith" in h for h in handles))
        plain = [c.handle for c in self.idx.candidates("William Smith", top=60)]
        self.assertLess(handles.index("williamsmith7"), plain.index("williamsmith7")
                        if "williamsmith7" in plain else 999)

    def test_candidates_known_owner_flagged_when_not_excluded(self):
        cands = self.idx.candidates("Jane Doe", top=30, exclude_known=False)
        flagged = [c for c in cands if c.handle == "janedoe23"]
        self.assertTrue(flagged); self.assertEqual(flagged[0].known_owner, "Jane Doe")

    def test_pattern_index_counts(self):
        self.assertGreaterEqual(self.idx.pattern_counts["first+last"], 1)

    def test_benchmark_shape(self):
        b = benchmark(self.idx, sample=5)
        self.assertGreater(b["build_ms"], 0)
        self.assertIn("candidate_gen_ms_per_player_top25", b)


class TierTest(unittest.TestCase):
    def test_official_page_is_high(self):
        d = classify_tier({"official_school_or_nil": True})
        self.assertEqual((d.tier, d.code, d.dm_allowed), ("high", "l", "ready"))

    def test_team_tag_plus_jersey_is_high(self):
        d = classify_tier({"team_tag": True, "jersey_match": True, "name_match": True})
        self.assertEqual(d.tier, "high"); self.assertTrue(d.counted_found)

    def test_school_content_alone_is_medium_not_high(self):
        d = classify_tier({"school_content": True})
        self.assertEqual((d.tier, d.dm_allowed), ("medium", "check-first"))

    def test_strong_content_no_school_is_medium(self):
        d = classify_tier({"photo_match": True, "highlight_match": True})
        self.assertEqual(d.tier, "medium")

    def test_name_only_is_unproven_never_found(self):
        d = classify_tier({"name_only_candidate": True})
        self.assertEqual((d.tier, d.code, d.counted_found, d.dm_allowed),
                         ("unproven", "u", False, "never-without-proof"))

    def test_weak_single_signal_is_unproven(self):
        self.assertEqual(classify_tier({"photo_match": True}).tier, "unproven")
        self.assertEqual(classify_tier({"name_match": True}).tier, "unproven")

    def test_conflicting_school_rejected_blank(self):
        d = classify_tier({"team_tag": True, "photo_match": True, "conflicting_school": True})
        self.assertEqual(d.tier, "blank")

    def test_no_evidence_blank(self):
        self.assertEqual(classify_tier({}).tier, "blank")
        self.assertEqual(classify_tier(None).tier, "blank")


if __name__ == "__main__":
    unittest.main()
