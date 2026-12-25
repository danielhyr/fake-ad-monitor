#!/usr/bin/env python3
"""Find ads for the brand in brand.json and write them to found_ads.json, ready for monitor.py.

  python3 collect.py                    Google, Microsoft and Meta
  python3 collect.py --from microsoft   Microsoft only, nothing to install

Google: opens the public Ads Transparency Center in a separate, signed-out browser window and reads ads listed under your official sites.
Microsoft: uses its official Ad Library API, which covers ads shown in Europe, and searches for the words in "searches".
Meta: uses its official Ad Library API, which covers ads shown in the EU and UK. It needs your own free access token in meta_token.txt. Meta's rules don't allow scripts on its ad library website.
It goes slowly, never clicks an ad or opens its website, and stops if a site blocks it or asks for a human check.
"""
import argparse, datetime, json, os, re, time, urllib.error, urllib.parse, urllib.request
from monitor import approved, official

HERE = os.path.dirname(os.path.abspath(__file__))
MICROSOFT = "https://adlibrary.api.bingads.microsoft.com/api/v1/Ads"
GOOGLE = "https://adstransparency.google.com"
ADDRESS = re.compile(r"^(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?$", re.I)
PAGE_SIZE = 24  # the most Microsoft returns at once
META = "https://graph.facebook.com/ads_archive"
META_COUNTRIES = "AT BE BG CY CZ DE DK EE ES FI FR GB GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
SOURCES = ("google", "microsoft", "meta")


class Blocked(Exception):
    pass


def host(url):
    return (urllib.parse.urlsplit(url if "//" in url else "//" + url).hostname or "").lower()


# Microsoft ---------------------------------------------------------------

def one_per_advertiser(ads, brand, seen):
    """Drops ads from earlier runs and the brand's own ads, then keeps one ad per advertiser and website."""
    ours = [a for a in ads if approved(a["advertiser"], brand) and official(a["final_domain"], brand)]
    kept = {}
    for a in ads:
        if a["id"] in seen or a in ours:
            continue
        first = kept.setdefault((a["advertiser"], a["final_domain"]), a)
        first.setdefault("same_as", []).append(a["id"])
    return list(kept.values()), dict(read=len(ads), ours=len(ours))


def get_json(url, waits=(20, 60)):
    """Waits and tries again when asked to slow down, then gives up. Errors never include the address, which can hold a token."""
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fake-ad-monitor"}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise Blocked(f"error {e.code}")
            print(f"  The site asked us to slow down. Waiting {wait} seconds.", flush=True); time.sleep(wait)
        except (urllib.error.URLError, ValueError) as e:
            raise Blocked(type(e).__name__)


def from_microsoft(brand, limit, seen=(), get=get_json, pause=5):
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
    keep, n = one_per_advertiser(list(ads.values()), brand, seen)
    return keep, n, problem


# Meta --------------------------------------------------------------------

def meta_token():
    path = os.path.join(HERE, "meta_token.txt")
    if not os.path.exists(path):
        return ""
    with open(path) as f:
        return f.read().strip()


def from_meta(brand, limit, seen=(), get=get_json, token=None):
    token = token or meta_token()
    ads, problem = {}, None
    first = lambda r, k: (r.get(k) or [""])[0]
    for words in brand.get("searches") or [brand["name"]]:
        url, left = META + "?" + urllib.parse.urlencode(dict(
            access_token=token, search_terms=words, ad_type="ALL", ad_active_status="ACTIVE", ad_reached_countries=json.dumps(META_COUNTRIES), limit=100,
            fields="id,page_name,ad_creative_link_titles,ad_creative_bodies,ad_creative_link_captions,ad_delivery_start_time")), limit
        try:
            while url and left > 0:
                r = get(url); rows = r["data"]; left -= len(rows); url = r.get("paging", {}).get("next")
                for x in rows:
                    site = host(first(x, "ad_creative_link_captions")); body = first(x, "ad_creative_bodies")
                    site = site if "." in site else "no-website"  # some ads only open a message
                    ads.setdefault(x["id"], dict(id="meta-" + x["id"], advertiser=x.get("page_name") or "", headline=first(x, "ad_creative_link_titles") or body[:80] or "Ad without text",
                                                 text=body[:600], shown_domain=site, final_domain=site, last_shown="running now", destination_hidden=True, link="https://www.facebook.com/ads/library/?id=" + x["id"]))
        except (Blocked, KeyError) as e:
            problem = f"Meta stopped answering ({e}). The token may have expired."; break
    keep, n = one_per_advertiser(list(ads.values()), brand, seen)
    return keep, n, problem


# Google ------------------------------------------------------------------

def parse_text_ad(text):
    """Turns the words of a search ad into its parts: name, address, headline, then the rest."""
    lines = [l.strip() for l in re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", text).splitlines() if l.strip() and l.strip() not in ("Sponsored", "Ad", "·")]
    found = [i for i, l in enumerate(lines[:3]) if ADDRESS.match(l)]
    at = next((i for i in found if "/" in lines[i]), found[-1] if found else None)
    if at is None or at + 1 >= len(lines):
        return None
    return dict(shown_domain=host(lines[at]), headline=lines[at + 1], text=" ".join(lines[at + 2:])[:600])


def google_id(link):
    return "google-" + link.split("/creative/")[-1].split("?")[0]


def check_open(page):
    t = page.locator("body").inner_text()[:3000].lower()
    if "/sorry/" in page.url or "unusual traffic" in t or "not a robot" in t:
        raise Blocked("it asked for a human check")


LIST = """() => [...document.querySelectorAll('creative-preview')].map(c => ({
  link: (c.querySelector('a') || {}).href || '',
  advertiser: ((c.querySelector('.advertiser-name') || {}).innerText || '').trim()}))"""


def read_google_ad(page, link, picture=None, tries=2):
    page.goto(link + "&hl=en", wait_until="domcontentloaded"); page.wait_for_timeout(6000); check_open(page)
    found = {}
    for n in range(8):  # some ads take a while to appear
        for f in page.frames[1:]:
            try:
                # Hidden frames, and the strip of previews below, hold other ads by the same advertiser.
                box = f.frame_element()
                ad = box.is_visible() and not box.evaluate("e => !!e.closest('creative-preview')") and parse_text_ad(f.locator("body").inner_text(timeout=2000))
            except Exception:
                continue  # empty or helper frames
            if ad:
                found = ad; break
        if not found and page.locator("img[src*='/simgad/']:not(creative-preview img):visible").count():
            found = dict(headline="This ad is an image, so the script can't read its words")
        if not found and (n == 7 or page.locator("iframe:not(creative-preview iframe):visible").count()) and re.search(r"Format:\s*Video", page.locator("body").inner_text()):
            found = dict(headline="This ad is a video, so the script can't read its words"); page.wait_for_timeout(6000)  # videos draw slowly
        if found:
            break
        page.wait_for_timeout(1000)
    if not found and tries > 1:  # and some only appear when the page is loaded again
        page.wait_for_timeout(2000)
        return read_google_ad(page, link, picture, tries - 1)
    details = page.locator("body").inner_text()
    if picture:
        page.screenshot(path=picture, full_page=True, clip=dict(x=0, y=0, width=1280, height=1000))  # tall enough for the whole ad
    grab = lambda label: (re.search(label + r":\s*(.+)", details) or [None, ""])[1].strip()
    return found, grab("Last shown"), grab("Ad funded by")


def from_google(brand, limit, seen=(), show=False, pictures=None):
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
                page.goto(f"{GOOGLE}/?region=anywhere&hl=en&domain={site}", wait_until="domcontentloaded"); page.wait_for_timeout(5000); check_open(page)
                total = re.search(r"~?[\d.,]+[KM]?(?= ads)", page.locator("body").inner_text())
                more = page.get_by_text("See all ads", exact=True)
                if more.count():
                    more.first.click(); page.wait_for_timeout(2500)
                rows, same = [], 0
                while len(rows) < limit and same < 6:
                    page.evaluate("scrollBy(0, -800)"); page.wait_for_timeout(300); page.evaluate("scrollTo(0, document.body.scrollHeight)"); page.wait_for_timeout(1500)
                    new = page.evaluate(LIST); same = same + 1 if len(new) == len(rows) else 0; rows = new
                if rows and not any(r["advertiser"] for r in rows):
                    raise Blocked("the page has changed, so the script can't read who paid for each ad")
                if len(rows) >= limit:
                    print(f"  stopped at the limit of {limit} ads; there may be more (see --limit)", flush=True)
                read += len(rows)
                others = [r for r in rows if r["link"] and not approved(r["advertiser"], brand)]
                new = [r for r in others if google_id(r["link"]) not in seen]
                ours += len(rows) - len(others)
                print(f"  {site}: read {len(rows)} ads (Google's page says {total.group() if total else 'nothing about the total'}), {len(others)} from advertisers you haven't approved, {len(new)} new", flush=True)
                for r in new:
                    page.wait_for_timeout(2000)
                    i = google_id(r["link"]); picture = os.path.join(pictures, i + ".png") if pictures else None
                    ad, last, payer = read_google_ad(page, r["link"], picture)
                    ads.append(dict(id=i, advertiser=r["advertiser"], paid_by=payer,
                                    headline=ad.get("headline") or "Couldn't read this ad. Open its library link.", text=ad.get("text", ""),
                                    shown_domain=ad.get("shown_domain") or site, final_domain=ad.get("shown_domain") or site, last_shown=last, link=r["link"], destination_hidden=True, unread=not ad))
        except Blocked as e:
            problem = f"Google's page was stopped early: {e}."
        except Error as e:
            problem = f"Google's page didn't load as expected ({str(e).splitlines()[0][:100]})."
        browser.close()
    return ads, dict(read=read, ours=ours), problem


def collect(brand, sources=SOURCES, limit=2500, seen=(), show=False, pictures=None):
    """Returns the ads to check and what happened at each source."""
    ads, report = [], []
    for s in sources:
        print(s.capitalize(), flush=True)
        if s == "meta" and not meta_token():
            print("  not checked: no access token in meta_token.txt"); report.append(dict(source="Meta", read=0, to_check=0, problem=None, off="It needs a free access token. See the README."))
            continue
        if s == "google":
            got, n, problem = from_google(brand, limit, seen, show, pictures)
        else:
            got, n, problem = (from_microsoft if s == "microsoft" else from_meta)(brand, min(limit, 240), seen)
        print(f"  read {n['read']} ads, {len(got)} to check" + (f"\n  INCOMPLETE: {problem}" if problem else ""), flush=True)
        ads += got; report.append(dict(source=s.capitalize(), read=n["read"], to_check=len(got), problem=problem))
    return ads, report


def load_brand():
    brand = json.load(open(os.path.join(HERE, "brand.json")))
    if any(d.endswith(".example") for d in brand["domains"]):
        raise SystemExit("brand.json still has the sample brand. Put in your own first (see the README).")
    return brand


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="source", choices=("all", *SOURCES), default="all")
    ap.add_argument("--limit", type=int, default=2500, help="the most ads to read per site or search")
    ap.add_argument("--show", action="store_true", help="show the browser window while it works")
    ap.add_argument("--out", default=os.path.join(HERE, "found_ads.json"))
    a = ap.parse_args()
    ads, _ = collect(load_brand(), SOURCES if a.source == "all" else (a.source,), a.limit, show=a.show)
    with open(a.out, "w") as f:
        json.dump(ads, f, indent=1, ensure_ascii=False)
    print(f"{len(ads)} ads saved to {a.out}" + (f"\nNext: python3 monitor.py --ads {os.path.relpath(a.out)}" if ads else ""))


if __name__ == "__main__":
    main()
