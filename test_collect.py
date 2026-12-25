"""Checks the collector without going online."""
import unittest
from unittest import mock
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

    def test_ads_from_earlier_runs_are_skipped(self):
        rows = [row(1, "Shop", "shop.example"), row(2, "Shop", "shop.example", "Other"), row(3, "Shop", "shop.example", "Third")]
        ads, _, _ = collect.from_microsoft(BRAND, 24, seen={"microsoft-1"}, get=lambda url: {"value": rows}, pause=0)
        self.assertEqual([(a["id"], a["same_as"]) for a in ads], [("microsoft-2", ["microsoft-2", "microsoft-3"])])

    def test_meta_ads(self):
        pages = [{"data": [{"id": "1", "page_name": "Free Coins", "ad_creative_link_titles": ["Claim"], "ad_creative_bodies": ["Now"], "ad_creative_link_captions": ["claim.example"]}], "paging": {"next": "more"}},
                 {"data": [{"id": "2", "page_name": "Chat Desk", "ad_creative_bodies": ["Message us"]}, {"id": "3", "page_name": "Sample Exchange Inc", "ad_creative_link_captions": ["sampleexchange.example"]}]}]
        ads, n, problem = collect.from_meta(BRAND, 200, get=lambda url: pages.pop(0), token="t")
        self.assertEqual([(a["id"], a["headline"], a["final_domain"]) for a in ads], [("meta-1", "Claim", "claim.example"), ("meta-2", "Message us", "no-website")])
        self.assertEqual((n, problem), (dict(read=3, ours=1), None)); self.assertNotIn("access_token", str(ads))
        with mock.patch.object(collect, "meta_token", lambda: ""):
            self.assertIn("token", collect.collect(BRAND, ("meta",))[1][0]["off"])


if __name__ == "__main__":
    unittest.main()
