import unittest

import dashboard as db


def ev(event, **kw):
    base = dict(date="2026-12-18", event=event, division="1", gender="W",
                channel="dm", trigger_type="big_game_25", offer="game_feature",
                amount="")
    base.update(kw)
    return base


EVENTS = (
    [ev("sent") for _ in range(10)]
    + [ev("replied") for _ in range(4)]
    + [ev("package_sent") for _ in range(3)]
    + [ev("paid", amount=50), ev("paid", amount=50),
       ev("paid", amount=30, offer="write_up", division="3", gender="M")]
    + [ev("posted") for _ in range(3)]
    + [ev("opt_out")]
)


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.r = db.aggregate(EVENTS)

    def test_funnel_and_rates(self):
        self.assertEqual(self.r["funnel"]["sent"], 10)
        self.assertEqual(self.r["rates"]["reply_rate"], 0.4)
        self.assertEqual(self.r["rates"]["close_rate_of_sends"], 0.3)
        self.assertEqual(self.r["rates"]["opt_out_rate"], 0.1)

    def test_revenue_economics(self):
        e = self.r["economics"]
        self.assertEqual(e["revenue"], 130)
        self.assertEqual(e["orders"], 3)
        self.assertEqual(e["revenue_per_send"], 13.0)

    def test_splits(self):
        self.assertEqual(self.r["by_division"]["3"]["revenue"], 30)
        self.assertEqual(self.r["by_offer"]["write_up"]["paid"], 1)
        self.assertEqual(self.r["by_gender"]["W"]["sent"], 10)

    def test_empty_no_div_zero(self):
        r = db.aggregate([])
        self.assertIsNone(r["rates"]["reply_rate"])
        self.assertIn("Funnel", db.render_markdown(r))

    def test_queue_summary(self):
        queue = [
            {"status": "queued", "action": "send_ready", "offer": "game_feature",
             "offer_price": 50, "blocked_reason": ""},
            {"status": "queued", "action": "check_first", "offer": "write_up",
             "offer_price": 30, "blocked_reason": ""},
            {"status": "blocked", "action": "blocked", "offer": "write_up",
             "offer_price": 30, "blocked_reason": "opted_out_permanent"},
        ]
        r = db.aggregate(EVENTS, queue)
        self.assertEqual(r["queue"]["queued"], 2)
        self.assertEqual(r["queue"]["pipeline_value_if_all_closed"], 80)
        self.assertEqual(r["queue"]["blocked_reasons"]["opted_out_permanent"], 1)
        self.assertIn("Today's queue", db.render_markdown(r))


if __name__ == "__main__":
    unittest.main()
