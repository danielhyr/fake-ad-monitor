"""Checks the scheduled run with made-up ads, without going online or starting the AI."""
import json, os, tempfile, unittest
from unittest import mock
import collect, monitor, watch

BRAND = {"name": "Sample Exchange", "domains": ["sampleexchange.example"], "advertisers": ["Sample Exchange Inc"], "model_url": "http://127.0.0.1:9/v1/systemone"}


def ad(i, who="Marla Quill", to="sampleexchange.example", **k):
    return dict(id=f"google-{i}", advertiser=who, headline="Help <script>alert(1)</script>", text="", shown_domain="sampleexchange.example", final_domain=to, **k)


class T(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        for p in (mock.patch.object(watch, "RUNS", t.name), mock.patch.object(watch, "tell", lambda *a: self.told.append(a))):
            p.start(); self.addCleanup(p.stop)
        self.told, self.batch, self.problem = [], [], None

    def go(self):
        def gather(brand, sources, limit, seen, pictures):
            new = [dict(a) for a in self.batch if a["id"] not in seen]
            return new, [dict(source="Google", read=len(self.batch), to_check=len(new), problem=self.problem)]
        return watch.run(BRAND, gather=gather)

    def test_flags_only_what_is_new(self):
        self.batch = [ad(1, same_as=["google-1", "google-9"])]; r = self.go()
        self.assertEqual([x["verdict"] for x in r["results"]], ["check"]); self.assertTrue(self.told[-1][2])
        self.batch += [ad(2, to="elsewhere.example"), ad(9)]; r = self.go()
        self.assertEqual([(x["id"], x["verdict"]) for x in r["results"]], [("google-2", "fake")])
        r = self.go(); self.assertEqual(r["results"], []); self.assertIn("No new ads", self.told[-1][1]); self.assertIsNone(self.told[-1][2])

    def test_unread_ads_are_tried_again(self):
        self.batch = [ad(1, unread=True)]; self.go(); self.assertEqual(len(self.go()["results"]), 1)

    def test_a_blocked_source_is_never_silent(self):
        self.problem = "Google asked for a human check."; r = self.go()
        self.assertIn("Not a complete check", self.told[-1][1]); self.assertIn("human check", open(r["folder"] + "/report.html").read())
        self.problem = None; r = self.go(); self.assertIn("returned no ads", r["notes"][0])

    def test_ai_that_wont_start_means_a_person_checks(self):
        self.batch = [dict(ad(3), shown_domain="other.example", final_domain="other.example")]
        with mock.patch.object(watch, "model") as m:
            m.return_value.__enter__.return_value = False; r = self.go()
        self.assertEqual(r["results"][0]["verdict"], "check"); self.assertIn("AI didn't start", r["notes"][0])

    def test_report_is_safe_to_open(self):
        self.batch = [ad(1, link="javascript:alert(1)")]; page = open(self.go()["folder"] + "/report.html").read()
        self.assertNotIn("<script>", page); self.assertNotIn("javascript:", page)

    def test_crash_means_the_ads_come_up_again(self):
        self.batch = [ad(1)]
        with mock.patch.object(monitor, "check", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError): self.go()
        self.assertEqual(len(self.go()["results"]), 1)


if __name__ == "__main__":
    unittest.main()
