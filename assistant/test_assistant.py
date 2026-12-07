"""Run: python3 -m unittest -v test_assistant  (from homelab/assistant)."""

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import checkins
import messages
from checkins import parse

T = datetime(2027, 1, 4, 7, 0)  # a Monday


def at(day, hour=7):
    return datetime(2027, 1, day, hour, 0)


class Parse(unittest.TestCase):
    def test_prefixes(self):
        self.assertEqual(parse(T, "legs 2").data, {"score": 2})
        self.assertEqual(parse(T, "Legs:3").data, {"score": 3})
        self.assertEqual(parse(T, "shoulder: 10").data, {"score": 10})
        self.assertEqual(parse(T, "football was fun").kind, "note")

    def test_run(self):
        self.assertEqual(parse(T, "run: 4mi easy 9:40/mi").data,
                         {"miles": 4.0, "pace": 580, "type": "easy"})
        self.assertEqual(parse(T, "run: tt 8:55/mi 4.0 miles").data,
                         {"miles": 4.0, "pace": 535, "type": "time trial"})
        self.assertEqual(parse(T, "run 3").data, {"miles": 3.0})

    def test_pt(self):
        self.assertEqual(parse(T, "pt: done").data, {"sessions": 1})
        self.assertEqual(parse(T, "pt: done x2").data, {"sessions": 2})

    def test_fn(self):
        r = parse(T, "fn: football x, dishes p, seatbelt e, hoodie easy, belt with pain").data
        self.assertEqual(r["ratings"], {"football": "can't", "dishes": "with pain",
                                        "seatbelt": "easy", "hoodie": "easy", "belt": "with pain"})

    def test_qd(self):
        self.assertEqual(parse(T, "qd: 1 1 1 1 1 1 1 1 1 1 1").data, {"score": 0.0})
        self.assertEqual(parse(T, "qd: 3 3 3 3 3 3 3 3 3 3").data, {"score": 50.0})  # 1 missing
        self.assertEqual(parse(T, "qd: 18").data, {"score": 18.0})
        self.assertEqual(parse(T, "qd: 1 2 3").data, {})  # too few answers: kept, not scored

    def test_writing(self):
        self.assertEqual(parse(T, "writing: stuck").data, {"reason": "stuck"})

    def test_load_multiline(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "2027-01.md").write_text(
                "- 2027-01-04 07:00 idea: a post\n  with a second line\n- 2027-01-04 08:00 legs 1\n")
            cs = checkins.load(Path(d))
        self.assertEqual([c.kind for c in cs], ["idea", "legs"])
        self.assertEqual(cs[0].text, "a post\nwith a second line")


class Messages(unittest.TestCase):
    def setUp(self):
        week1 = [(4, "run: 3mi easy"), (6, "run: 3mi easy"), (8, "run: 3mi easy")]
        week2 = [(11, "run: 4mi easy 9:40/mi"), (13, "run: 3.5mi"), (15, "run: 4mi tempo 8:50/mi"),
                 (12, "legs 3"), (14, "legs 4"), (16, "legs 1"),
                 (11, "shoulder 2"), (12, "shoulder 3"),
                 (12, "flare: reaching into back seat"),
                 (11, "pt: done"), (11, "pt: done"), (12, "pt: done"), (14, "pt: done x2"),
                 (10, "fn: football x, dishes p, seatbelt p, hoodie e, belt p"),
                 (13, "idea: race report"), (16, "writing: busy")]
        self.cs = [parse(at(d), t) for d, t in week1 + week2]
        self.cs.insert(0, parse(at(1), "fn: football x, dishes x, seatbelt p, hoodie p, belt p"))

    def test_digest(self):
        title, body = messages.life_digest(self.cs, date(2027, 1, 17), date(2026, 12, 20))
        self.assertIn("Running: 11.5 mi in 3 runs (last week 9.0)", body)
        self.assertIn("mileage up 28%", body)
        self.assertIn("leg pain 3+ on 2 days", body)
        self.assertIn("Baseline pain: 2.5", body)
        self.assertIn("10/10 flares: 1", body)
        self.assertIn("PT: 3 of 7 days, 5 of 14 sessions, 2 full days", body)
        self.assertIn("dishes: can't -> with pain", body)
        self.assertIn("Last post Dec 20, 2026 (28 days ago)", body)
        self.assertIn("Ideas captured this week: 1", body)
        self.assertIn("busy 1", body)
        self.assertIn("QuickDASH due", body)

    def test_pt_summary(self):
        title, body = messages.pt_summary(self.cs, date(2027, 1, 17))
        self.assertIn("10/10 flares: 1", body)
        self.assertIn("Jan 12: reaching into back seat", body)
        self.assertIn("football can't", body)

    def test_writing(self):
        _, body = messages.writing_prompt(self.cs, date(2027, 1, 15), date(2026, 12, 20), ["x"])
        self.assertIn("Idea: race report", body)
        self.assertIsNone(messages.writing_check(date(2027, 1, 16), date(2027, 1, 16)))
        self.assertIsNotNone(messages.writing_check(date(2027, 1, 16), date(2027, 1, 9)))


class House(unittest.TestCase):
    def test_inventory(self):
        import house
        with tempfile.TemporaryDirectory() as d:
            Path(d, "fridge.yaml").write_text(
                "name: Refrigerator\nmaintenance:\n  interval_months: 6\n  next_due: 2026-10-10\n")
            Path(d, "phone.yaml").write_text("name: Pixel 10a\nwarranty_expires: 2027-02-01\n")
            Path(d, "old.yaml").write_text(
                "name: Old\nretired_date: 2025-01-01\nwarranty_expires: 2027-01-01\n")
            Path(d, "car.yaml").write_text(
                "name: Car\nmaintenance:\n  - task: Inspection\n    next_due: 2026-12-20\n"
                "  - task: Oil\n    next_due:\n")
            body = "\n".join(house.inventory_lines(date(2026, 12, 6), Path(d)))
        self.assertIn("Refrigerator: service (due Oct 10, 2026)", body)
        self.assertIn("Car: Inspection (due Dec 20)", body)
        self.assertIn("Pixel 10a (ends Feb 01, 2027)", body)
        self.assertNotIn("Old", body)

    def test_roadmap_on_this_repo(self):
        import house
        lines = house.roadmap_lines(date.today(), Path(__file__).resolve().parent.parent)
        self.assertTrue(any(l.startswith("  WS23 ") for l in lines), lines)
        self.assertTrue(any(l.startswith("  WS31 ") for l in lines), lines)

    def test_changes_and_carry_over(self):
        import house
        prev = {"disk:/": "Disk / is 90% full", "kuma:jellyfin": "jellyfin is down"}
        found = {"disk:/": "Disk / is 90% full", "scrutiny:1": "Disk sda: failed"}
        cur = house.carry_over(prev, found, ["Uptime Kuma"])  # kuma unreachable: keep its problem
        self.assertEqual(house.changes(prev, cur), (["Disk sda: failed"], []))
        self.assertEqual(house.changes(prev, found), (["Disk sda: failed"], ["jellyfin is down"]))


class Schedule(unittest.TestCase):
    def test_due(self):
        import os
        os.environ.update(NTFY_URL="http://x", ASSISTANT_TOPIC_IN="i", ASSISTANT_TOPIC_OUT="o")
        import main
        sun_8am = datetime(2027, 1, 17, 8, 0)
        self.assertEqual([n for n, _ in main.due(sun_8am, {})], ["life_digest", "house_digest"])
        sent = {"life_digest": datetime(2027, 1, 17, 7, 0).isoformat(),
                "house_digest": datetime(2027, 1, 17, 7, 5).isoformat()}
        self.assertEqual(list(main.due(sun_8am, sent)), [])
        self.assertEqual(list(main.due(datetime(2027, 1, 17, 14, 0), {})), [])  # too late


if __name__ == "__main__":
    unittest.main()
