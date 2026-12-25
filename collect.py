#!/usr/bin/env python3
"""Find ads for the brand in brand.json and write them to found_ads.json, ready for monitor.py.

  python3 collect.py                    Google and Microsoft
  python3 collect.py --from microsoft   Microsoft only, nothing to install

Google: opens the public Ads Transparency Center in a separate, signed-out browser window and reads ads listed under your official sites.
Microsoft: uses its official Ad Library API, which covers ads shown in Europe, and searches for the words in "searches".
It goes slowly, never clicks an ad or opens its website, and stops if a site blocks it or asks for a human check.
"""
import argparse, datetime, json, os, re, time, urllib.error, urllib.parse, urllib.request
from monitor import approved, official

HERE = os.path.dirname(os.path.abspath(__file__))
MICROSOFT = "https://adlibrary.api.bingads.microsoft.com/api/v1/Ads"
GOOGLE = "https://adstransparency.google.com"
ADDRESS = re.compile(r"^(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?$", re.I)
PAGE_SIZE = 24  # the most Microsoft returns at once


class Blocked(Exception):
    pass


def host(url):
    return (urllib.parse.urlsplit(url if "//" in url else "//" + url).hostname or "").lower()


# Microsoft ---------------------------------------------------------------

def get_json(url, waits=(20, 60)):
    """Waits and tries again when asked to slow down, then gives up."""
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fake-ad-monitor"}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise Blocked(f"error {e.code}")
            print(f"  Microsoft asked us to slow down. Waiting {wait} seconds.", flush=True); time.sleep(wait)
        except (urllib.error.URLError, ValueError) as e:
            raise Blocked(type(e).__name__)


def from_microsoft(brand, limit, get=get_json, pause=5):
    ads, problem = {}, None
    since = (datetime.date.today() - datetime.timedelta(days=90)).isoformat()
    for words in brand.get("searches") or [brand["name"]]:
        for skip in range(0, limit, PAGE_SIZE):
            q = urllib.parse.urlencode({"searchText": words, "top": PAGE_SIZE, "skip": skip, "startDate": since, "endDate": datetime.date.today().isoformat()})
            try:
                rows = get(f"{MICROSOFT}?{q}")["value"]
            except Blocked as e:
                problem = f"Microsoft stopped answering ({e})."; break
            for r in rows:
                if r.get("Title") and (r.get("DisplayUrl") or r.get("DestinationUrl")):
                    ads.setdefault(f"microsoft-{r['AdId']}", dict(
                        id=f"microsoft-{r['AdId']}", advertiser=r.get("AdvertiserName") or "", headline=r["Title"], text=r.get("Description") or "",
                        shown_domain=host(r.get("DisplayUrl") or r["DestinationUrl"]), final_domain=host(r.get("DestinationUrl") or r["DisplayUrl"])))
            time.sleep(pause)
            if len(rows) < PAGE_SIZE:
                break
        if problem:
            break
    ads = list(ads.values())
    # Ads run by the brand itself don't need a check, and one advertiser often runs hundreds of near-identical ads.
    ours = [a for a in ads if approved(a["advertiser"], brand) and official(a["final_domain"], brand)]
    seen, keep = set(), []
    for a in ads:
        k = (a["advertiser"], a["final_domain"])
        if a not in ours and k not in seen:
            seen.add(k); keep.append(a)
    return keep, dict(read=len(ads), ours=len(ours)), problem


# Google ------------------------------------------------------------------

def parse_text_ad(text):
    """Turns the words of a search ad into its parts: name, address, headline, then the rest."""
    lines = [l.strip() for l in text.replace("\u200b", "").splitlines() if l.strip() and l.strip() not in ("Sponsored", "Ad", "·")]
    found = [i for i, l in enumerate(lines[:3]) if ADDRESS.match(l)]
    at = next((i for i in found if "/" in lines[i]), found[-1] if found else None)
    if at is None or at + 1 >= len(lines):
        return None
    return dict(shown_domain=host(lines[at]), headline=lines[at + 1], text=" ".join(lines[at + 2:])[:600])


def check_open(page):
    t = page.locator("body").inner_text()[:3000].lower()
    if "/sorry/" in page.url or "unusual traffic" in t or "not a robot" in t:
        raise Blocked("it asked for a human check")


LIST = """() => [...document.querySelectorAll('creative-preview')].map(c => ({
  link: (c.querySelector('a') || {}).href || '',
  advertiser: (c.innerText.split('\\n').map(s => s.trim()).filter(s => s && !['videocam', 'Verified', 'hide_image'].includes(s) && !s.startsWith('Sorry, we')).pop() || '')}))"""


def read_google_ad(page, link):
    page.goto(link, wait_until="domcontentloaded"); page.wait_for_timeout(6000); check_open(page)
    details = page.locator("body").inner_text()
    found = {}
    for f in page.frames[1:]:
        try:
            ad = parse_text_ad(f.locator("body").inner_text(timeout=2000))
        except Exception:
            continue  # empty or helper frames
        if ad:
            found = ad; break
    grab = lambda label: (re.search(label + r":\s*(.+)", details) or [None, ""])[1].strip()
    return found, grab("Last shown"), grab("Ad funded by")


def from_google(brand, limit, show):
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError:
        return [], dict(read=0, ours=0), "Google was skipped, because Playwright isn't installed. See the README."
    ads, read, ours, problem = [], 0, 0, None
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=not show)
        except Error:
            return [], dict(read=0, ours=0), "Google was skipped, because Google Chrome isn't installed."
        page = browser.new_page()
        try:
            for site in brand["domains"]:
                page.goto(f"{GOOGLE}/?region=anywhere&domain={site}", wait_until="domcontentloaded"); page.wait_for_timeout(5000); check_open(page)
                more = page.get_by_text("See all ads", exact=True)
                if more.count():
                    more.first.click(); page.wait_for_timeout(2500)
                rows, same = [], 0
                while len(rows) < limit and same < 3:
                    page.evaluate("scrollTo(0, document.body.scrollHeight)"); page.wait_for_timeout(1500)
                    new = page.evaluate(LIST); same = same + 1 if len(new) == len(rows) else 0; rows = new
                read += len(rows)
                others = [r for r in rows if r["link"] and not approved(r["advertiser"], brand)]
                ours += len(rows) - len(others)
                print(f"  {site}: read {len(rows)} ads, {len(others)} from advertisers you haven't approved", flush=True)
                for r in others:
                    page.wait_for_timeout(2000)
                    ad, last, payer = read_google_ad(page, r["link"])
                    ads.append(dict(id="google-" + r["link"].split("/creative/")[-1].split("?")[0], advertiser=r["advertiser"], paid_by=payer,
                                    headline=ad.get("headline") or "Couldn't read this ad. Open its library link.", text=ad.get("text", ""),
                                    shown_domain=ad.get("shown_domain") or site, final_domain=ad.get("shown_domain") or site, last_shown=last, link=r["link"]))
        except Blocked as e:
            problem = f"Google's page was stopped early: {e}."
        except Error as e:
            problem = f"Google's page didn't load as expected ({str(e).splitlines()[0][:100]})."
        browser.close()
    return ads, dict(read=read, ours=ours), problem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="source", choices=("all", "google", "microsoft"), default="all")
    ap.add_argument("--limit", type=int, default=400, help="how many ads to read per site or search")
    ap.add_argument("--show", action="store_true", help="show the browser window while it works")
    ap.add_argument("--out", default=os.path.join(HERE, "found_ads.json"))
    a = ap.parse_args()
    brand = json.load(open(os.path.join(HERE, "brand.json")))
    if any(d.endswith(".example") for d in brand["domains"]):
        ap.error("brand.json still has the sample brand. Put in your own first (see the README).")
    ads, problems = [], []
    if a.source in ("all", "google"):
        print("Google"); got, n, bad = from_google(brand, a.limit, a.show)
        ads += got; problems += [bad] if bad else []
    if a.source in ("all", "microsoft"):
        print("Microsoft"); got, n, bad = from_microsoft(brand, min(a.limit, 240))
        print(f"  read {n['read']} ads, {n['ours']} of them yours, {len(got)} to check after merging repeats")
        ads += got; problems += [bad] if bad else []
    with open(a.out, "w") as f:
        json.dump(ads, f, indent=1, ensure_ascii=False)
    for bad in problems:
        print("Incomplete: " + bad)
    print(f"{len(ads)} ads saved to {a.out}" + (f"\nNext: python3 monitor.py --ads {os.path.relpath(a.out)}" if ads else ""))


if __name__ == "__main__":
    main()
