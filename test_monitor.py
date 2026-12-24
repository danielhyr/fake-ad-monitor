"""Checks the plumbing with a stand-in server. It says nothing about how good the model is."""
import http.server, json, threading, unittest
import lost_traffic, monitor

REPLY = {}


class Stub(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        REPLY["sent"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        body = REPLY["raw"].encode()
        self.send_response(REPLY.get("status", 200)); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass


def reply(p, kind="fake support", unknown=0.01, abstained=False):
    ps = {k: (0.95 if k == kind else 0.01) for k in monitor.KINDS}
    REPLY.update(status=200, raw=json.dumps({"answers": {"pretends": {"noul": p, "unknown_probability": unknown, "abstained": abstained}, "kind": {"choice": kind, "probabilities": ps}}}))


class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = http.server.HTTPServer(("127.0.0.1", 0), Stub); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
        c.brand = {"name": "Sample Exchange", "domains": ["sampleexchange.example"], "model_url": f"http://127.0.0.1:{c.srv.server_port}/v1/systemone"}
        c.ad = json.load(open(monitor.HERE + "/ads_first.json"))[6]
        c.shot = next(a for a in json.load(open(monitor.HERE + "/ads_fresh.json")) if a["screenshot"])

    @classmethod
    def tearDownClass(c): c.srv.shutdown(); c.srv.server_close()

    def verdict(self): return monitor.ask(self.ad, self.brand)[0]

    def test_cutoffs(self):
        for p, kind, want in ((.95, "fake support", "fake"), (.8, "fake support", "fake"), (.79, "fake support", "check"), (.21, monitor.HONEST, "check"), (.05, monitor.HONEST, "fine")):
            reply(p, kind); self.assertEqual(self.verdict(), want, p)

    def test_disagreement_goes_to_a_person(self):
        reply(.95, monitor.HONEST); self.assertEqual(self.verdict(), "check")
        reply(.05, "fake app"); self.assertEqual(self.verdict(), "check")

    def test_cant_tell_goes_to_a_person(self):
        reply(.05, monitor.HONEST, unknown=.4); self.assertEqual(self.verdict(), "check")
        reply(.05, monitor.HONEST, abstained=True); self.assertEqual(self.verdict(), "check")

    def test_broken_answers_go_to_a_person(self):
        for raw, status in (("not json", 200), ("{}", 200), ("{}", 500)):
            REPLY.update(raw=raw, status=status); self.assertEqual(self.verdict(), "check")
        reply(float("nan")); self.assertEqual(self.verdict(), "check")
        self.assertEqual(monitor.ask(self.ad, {**self.brand, "model_url": "http://127.0.0.1:9/x"})[0], "check")

    def test_screenshot_is_sent_and_answers_are_not(self):
        reply(.95); monitor.ask(self.shot, self.brand)
        self.assertTrue(REPLY["sent"]["images"][0].startswith("data:image/png;base64,"))
        self.assertNotIn("screenshot", json.dumps(REPLY["sent"]["state"])); self.assertNotIn('"id"', json.dumps(REPLY["sent"]))

    def test_estimate(self):
        r = lost_traffic.estimate({"brand_searches_per_month": 1000, "share_of_searches_showing_a_fake": .1, "share_of_those_clicking_the_fake": .5, "share_who_were_new_customers": .4, "new_visitor_to_funded_account": .5, "value_per_funded_account": 10})
        self.assertEqual([round(v, 6) for v in r.values()], [50, 30, 10, 100])


if __name__ == "__main__":
    unittest.main()
