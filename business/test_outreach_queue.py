import unittest
from datetime import date

import outreach_queue as oq

TODAY = date(2026, 12, 18)


def pick(**kw):
    base = dict(player_name="Jane Doe", school="State U", division="1",
                gender="W", handle="janedoe", confidence="high", pts=28,
                reb=9, ast=5, stl=2, blk=1, opponent="Rival U",
                game_date="2026-12-17", game_id="g1")
    base.update(kw)
    return base


class TierGating(unittest.TestCase):
    def test_high_is_send_ready(self):
        q, b = oq.build_queue([pick()], today=TODAY)
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]["action"], "send_ready")
        self.assertEqual(q[0]["channel"], "dm")

    def test_medium_is_check_first_never_ready(self):
        q, _ = oq.build_queue([pick(confidence="medium")], today=TODAY)
        self.assertEqual(q[0]["action"], "check_first")

    def test_unproven_never_drafted(self):
        q, b = oq.build_queue(
            [pick(confidence="unproven", handle="", possible_handle="maybe.jane")],
            today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(b[0]["blocked_reason"], "unproven_or_missing_handle_never_dm")
        self.assertEqual(b[0]["draft"], "")

    def test_blank_never_drafted(self):
        q, b = oq.build_queue([pick(confidence="", handle="")], today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(len(b), 1)

    def test_unproven_with_verified_email_uses_email_not_handle(self):
        q, _ = oq.build_queue(
            [pick(confidence="unproven", handle="", possible_handle="maybe.jane",
                  email="jane@stateu.edu", email_verified="true")], today=TODAY)
        self.assertEqual(len(q), 1)
        self.assertEqual(q[0]["channel"], "email")
        self.assertTrue(q[0]["draft_subject"])

    def test_unverified_email_does_not_bypass(self):
        q, b = oq.build_queue(
            [pick(confidence="unproven", handle="", email="jane@stateu.edu")],
            today=TODAY)
        self.assertEqual(q, [])


class TriggersAndOffers(unittest.TestCase):
    def test_quiet_line_no_trigger(self):
        q, b = oq.build_queue([pick(pts=14, reb=4, ast=2, stl=1, blk=0)], today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(b[0]["blocked_reason"], "no_outreach_trigger")

    def test_double_double_qualifies_write_up(self):
        q, _ = oq.build_queue([pick(pts=18, reb=12, ast=3)], today=TODAY)
        self.assertEqual(q[0]["trigger_type"], "double_double")
        self.assertEqual(q[0]["offer"], "write_up")
        self.assertEqual(q[0]["offer_price"], 30)

    def test_30_piece_game_feature(self):
        q, _ = oq.build_queue([pick(pts=34)], today=TODAY)
        self.assertEqual(q[0]["offer"], "game_feature")
        self.assertEqual(q[0]["offer_price"], 50)

    def test_draft_personalized_no_placeholders(self):
        q, _ = oq.build_queue([pick()], today=TODAY,
                              templates=oq.load_templates("templates"))
        draft = q[0]["draft"]
        self.assertIn("Jane", draft)
        self.assertIn("28 pts", draft)
        self.assertIn("Rival U", draft)
        self.assertNotIn("{", draft)

    def test_dedupe_keeps_best_line(self):
        q, _ = oq.build_queue([pick(pts=26), pick(pts=33)], today=TODAY)
        self.assertEqual(len(q), 1)
        self.assertIn("33 pts", q[0]["stat_line"])

    def test_daily_cap_ranks_ready_first(self):
        rows = [pick(player_name=f"P{i}", handle=f"p{i}", pts=25 + i)
                for i in range(5)]
        rows.append(pick(player_name="Med", handle="med", pts=40,
                         confidence="medium"))
        q, b = oq.build_queue(rows, today=TODAY, daily_cap=3)
        self.assertEqual(len(q), 3)
        self.assertTrue(all(r["action"] == "send_ready" for r in q))
        self.assertEqual(q[0]["rank"], 1)
        self.assertTrue(any(r["blocked_reason"].startswith("over_daily_cap")
                            for r in b))


class TouchRules(unittest.TestCase):
    def state_with_touches(self, touches, **flags):
        state = oq.empty_state()
        ps = oq._player_state(state, "ig:janedoe")
        ps["touches"] = touches
        ps.update(flags)
        return state

    def touch(self, d="2026-12-01", game="g0"):
        return {"date": d, "season": "2026-27", "kind": "cold",
                "channel": "dm", "game_id": game}

    def test_opt_out_permanent(self):
        state = oq.empty_state()
        oq.record_opt_out(state, "ig:janedoe")
        q, b = oq.build_queue([pick()], state=state, today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(b[0]["blocked_reason"], "opted_out_permanent")

    def test_two_touch_cap(self):
        state = self.state_with_touches([self.touch(), self.touch("2026-12-10", "g9")])
        q, b = oq.build_queue([pick()], state=state, today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(b[0]["blocked_reason"], "cold_touch_cap_2_per_season")

    def test_prior_season_touches_do_not_count(self):
        old = [dict(self.touch(), season="2025-26"),
               dict(self.touch("2026-01-10", "g9"), season="2025-26")]
        q, _ = oq.build_queue([pick()], state=self.state_with_touches(old),
                              today=TODAY)
        self.assertEqual(len(q), 1)
        self.assertFalse(q[0]["is_follow_up"])

    def test_follow_up_ok_new_game_after_5_days(self):
        state = self.state_with_touches([self.touch("2026-12-10", "g0")])
        q, _ = oq.build_queue([pick()], state=state, today=TODAY)
        self.assertEqual(len(q), 1)
        self.assertTrue(q[0]["is_follow_up"])
        self.assertIn("stop", q[0]["draft"])

    def test_follow_up_blocked_same_game(self):
        state = self.state_with_touches([self.touch("2026-12-01", "g1")])
        q, b = oq.build_queue([pick()], state=state, today=TODAY)
        self.assertEqual(q, [])
        self.assertEqual(b[0]["blocked_reason"], "follow_up_needs_new_trigger_game")

    def test_follow_up_blocked_too_soon(self):
        state = self.state_with_touches([self.touch("2026-12-16", "g0")])
        q, b = oq.build_queue([pick()], state=state, today=TODAY)
        self.assertEqual(q, [])
        self.assertTrue(b[0]["blocked_reason"].startswith("follow_up_too_soon"))

    def test_replied_and_converted_leave_cold_queue(self):
        for flags, reason in [({"replied": True}, "already_replied_conversation_queue"),
                              ({"converted": True}, "already_converted_no_cold")]:
            q, b = oq.build_queue([pick()], state=self.state_with_touches([], **flags),
                                  today=TODAY)
            self.assertEqual(q, [])
            self.assertEqual(b[0]["blocked_reason"], reason)

    def test_mark_sent_increments_touches(self):
        state = oq.empty_state()
        q, _ = oq.build_queue([pick()], state=state, today=TODAY)
        n = oq.mark_sent(state, q, "2026-27", when="2026-12-18")
        self.assertEqual(n, 1)
        self.assertEqual(len(oq.cold_touches(state["players"]["ig:janedoe"],
                                             "2026-27")), 1)


if __name__ == "__main__":
    unittest.main()
