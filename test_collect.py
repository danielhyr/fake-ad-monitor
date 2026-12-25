"""Checks the collector without going online."""
import unittest
import collect

BRAND = {"name": "Sample Exchange", "domains": ["sampleexchange.example"], "advertisers": ["Sample Exchange Inc"], "searches": ["sample exchange"]}


def row(i, who, to, title="Sample Exchange Login"):
    return dict(AdId=i, AdvertiserName=who, Title=title, Description="d", DisplayUrl="www.shown.example/Path", DestinationUrl=f"https://{to}/x?y=1")


class T(unittest.TestCase):
    def test_reads_a_search_ad(self):
        for text, want in (("Sample Exchange\nwww.sampleexchange.example/\nLog In Now\nFast.\nHelp", ("www.sampleexchange.example", "Log In Now", "Fast. Help")),
                           ("sampleexchange.example\nhelp.sampleexchange.example/\nOfficial Number\nCall us.", ("help.sampleexchange.example", "Official Number", "Call us.")),
                           ("Sponsored\nwww.sampleexchange.example/\nOfficial Site", ("www.sampleexchange.example", "Official Site", ""))):
            ad = collect.parse_text_ad(text); self.assertEqual((ad["shown_domain"], ad["headline"], ad["text"]), want)
        for text in ("", "No address here\nat all", "www.sampleexchange.example/"):
            self.assertIsNone(collect.parse_text_ad(text))

    def test_microsoft_ads(self):
        rows = [row(1, "Sample Exchange Inc", "sampleexchange.example"), row(2, "Sample Exchange Inc", "elsewhere.example"), row(3, "Shop", "shop.example"), row(4, "Shop", "shop.example", "Other"), row(5, "Shop", "shop2.example"), row(5, "Shop", "shop2.example")]
        ads, n, problem = collect.from_microsoft(BRAND, 24, get=lambda url: {"value": rows}, pause=0)
        self.assertEqual([a["id"] for a in ads], ["microsoft-2", "microsoft-3", "microsoft-5"])
        self.assertEqual((ads[0]["shown_domain"], ads[0]["final_domain"], n, problem), ("www.shown.example", "elsewhere.example", dict(read=5, ours=1), None))

    def test_keeps_what_it_has_when_blocked(self):
        calls = []
        def get(url):
            calls.append(url)
            if len(calls) > 1: raise collect.Blocked("error 429")
            return {"value": [row(i, "Shop", f"s{i}.example") for i in range(24)]}
        ads, n, problem = collect.from_microsoft(BRAND, 72, get=get, pause=0)
        self.assertEqual((len(ads), len(calls)), (24, 2)); self.assertIn("429", problem)


if __name__ == "__main__":
    unittest.main()
