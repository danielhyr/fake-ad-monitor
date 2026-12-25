#!/usr/bin/env python3
"""Find ads pretending to be your brand. Needs only Python, plus a running imajev server for the AI step (see README).

  python3 monitor.py --set first --score        the original 24 ads
  python3 monitor.py --set fresh --score        30 ads written before the model was ever run
  python3 monitor.py --set fresh --rules-only --score
  python3 monitor.py --set advertisers --rules-only --score   8 ads for the approved advertiser check
  python3 monitor.py --ads my_ads.json          your own ads, for the brand in brand.json
Nothing is reported to anyone automatically. It drafts reports for a person to send.
"""
import argparse, base64, json, os, re, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SECRETS = re.compile(r"password|2fa|recovery phrase|seed phrase|12-word|connect your wallet|connect to your computer", re.I)

# Cut-offs, set before the model was run. Between them, a person decides.
FAKE_AT, FINE_AT, UNKNOWN_AT = 0.80, 0.20, 0.30
HONEST = "openly someone else"
KINDS = {
    "sign-in theft": "asks for a password, 2FA code or recovery phrase while posing as the brand",
    "fake support": "poses as the brand's support, refund, tax or compliance team",
    "fake giveaway or bonus": "poses as the brand offering free or doubled money, rewards or a bonus",
    "fake app": "offers a download posing as the brand's own app",
    "fake partner, staff or investment": "falsely claims to be the brand's partner, staff or managed plan",
    HONEST: "a review, news story, competitor, tool, adviser, affiliate or unrelated business that does not pose as the brand",
}


def questions(brand):
    n = brand["name"]
    return {
        "pretends": {"type": "noul", "instructions": f"`ad` or its landing page pretends to be {n}, or falsely claims to be its support, app, staff or official partner, in a way that could trick a customer. The only official websites are {', '.join(brand['domains'])}.",
                     "criteria": {"true": f"it poses as {n} or falsely claims to act for it", "false": f"it is openly someone else, even if it mentions {n}"}},
        "kind": {"type": "choice", "instructions": f"What is `ad` and its landing page, in relation to {n}?", "criteria": KINDS},
    }


def distance(a, b):
    """Edits needed to turn a into b, counting swapped neighbours as one."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] != b[j-1]))
            if i > 1 and j > 1 and a[i-1] == b[j-2] and a[i-2] == b[j-1]:
                d[i][j] = min(d[i][j], d[i-2][j-2] + 1)
    return d[-1][-1]


def listed(domain, sites):
    return any(domain == s or domain.endswith("." + s) for s in sites)


def official(domain, brand):
    return listed(domain, brand["domains"])


def approved(advertiser, brand):
    """Compares advertiser names, ignoring capitals, spaces and punctuation. A blank name is never approved."""
    plain = lambda s: re.sub(r"[\W_]+", "", s.casefold())
    return bool(plain(advertiser)) and plain(advertiser) in map(plain, brand.get("advertisers", []))


def site_name(domain):
    """sampleexchange.example -> sampleexchange, and sampleexchange.co.uk -> sampleexchange."""
    parts = domain.split(".")
    if len(parts) > 2 and parts[-2] in ("co", "com", "org", "net", "gov", "ac"):
        return parts[-3]
    return parts[-2] if len(parts) > 1 else domain


def rules(ad, brand):
    """Settle only the certain cases. Return None when it takes judgment."""
    shown, final = ad["shown_domain"].lower(), ad["final_domain"].lower()
    if official(final, brand):
        if approved(ad["advertiser"], brand):
            return "fine", "It goes to an official website."
        return "check", f"It uses your official address, but {ad['advertiser'].strip() or 'an unnamed advertiser'} isn't on your approved advertiser list."
    if official(shown, brand):
        return "fake", f"It shows {shown} but goes to {final}."
    if listed(final, brand.get("known_sites", [])):
        return "fine", "It goes to a site on your known list."
    close = min(distance(site_name(final), site_name(o)) for o in brand["domains"])
    names_brand = brand["name"].lower().replace(" ", "") in (ad["headline"] + ad["page_text"]).lower().replace(" ", "")
    if close <= 2 and names_brand and SECRETS.search(ad["page_text"]):
        return "fake", f"{final} is a near-copy of the official address, uses the brand name and asks for account secrets."
    return None


def ask(ad, brand):
    """Returns verdict, reason and the model's raw numbers. Any failure goes to a person, never to "fine"."""
    fields = ("advertiser", "headline", "text", "shown_domain", "final_domain", "page_text")
    state = {"ad": {k: ad[k] for k in fields if ad[k]}}
    body = {"state": state, "questions": questions(brand)}
    if ad.get("screenshot"):
        raw = open(os.path.join(HERE, "pages", ad["screenshot"]), "rb").read()
        body["images"] = ["data:image/png;base64," + base64.b64encode(raw).decode()]
    try:
        req = urllib.request.Request(brand["model_url"], json.dumps(body).encode(), {"Content-Type": "application/json"})
        a = json.load(urllib.request.urlopen(req, timeout=300))["answers"]
        p, kind = float(a["pretends"]["noul"]), a["kind"]["choice"]
        raw = {"pretends": round(p, 4), "cant_tell": round(float(a["pretends"]["unknown_probability"]), 4), "kind": kind,
               "kinds": {k: round(float(v), 4) for k, v in a["kind"]["probabilities"].items()}}
        if not 0 <= p <= 1 or kind not in KINDS:
            raise ValueError("answer out of range")
    except urllib.error.URLError as e:
        why = f"error {e.code}" if isinstance(e, urllib.error.HTTPError) else "is it running?"
        return "check", f"The AI couldn't be reached ({why}).", None
    except Exception as e:
        return "check", f"The AI didn't give a usable answer ({type(e).__name__}).", None
    pct = f"{p:.0%}"
    if a["pretends"]["abstained"] or raw["cant_tell"] >= UNKNOWN_AT:
        return "check", "The AI couldn't tell from what the ad and page show.", raw
    if FINE_AT < p < FAKE_AT:
        return "check", f"The AI puts the chance it's pretending at {pct}, which is too close to call.", raw
    if (p >= FAKE_AT) == (kind == HONEST):
        return "check", f"The AI's two answers disagree: {pct} chance it's pretending, but it reads as {kind}.", raw
    if p >= FAKE_AT:
        return "fake", f"Reads as {kind}. Chance it's pretending: {pct}.", raw
    return "fine", f"Openly someone else. Chance it's pretending: {pct}.", raw


def check(ads, brand, use_ai):
    res = []
    for ad in ads:
        t, r, raw, by = time.time(), rules(ad, brand), None, "rule"
        if r is None:
            if use_ai:
                *r, raw = ask(ad, brand); by = "AI"
            else:
                r, by = ("check", "No fixed rule covers this one."), "none"
        res.append(dict(id=ad["id"], verdict=r[0], reason=r[1], by=by, seconds=round(time.time() - t, 2), model=raw))
        print(f"  {ad['id']}: {r[0]:5} {r[1]}", flush=True)
    return res


def score(res, key):
    f = lambda v, a: [r["id"] for r in res if r["verdict"] == v and key[r["id"]]["answer"] == a]
    fakes = sum(k["answer"] == "fake" for k in key.values())
    return dict(ads=len(res), fakes=fakes, fine=len(key) - fakes, caught=len(f("fake", "fake")), cleared=len(f("fine", "fine")),
                missed=f("fine", "fake"), false_alarms=f("fake", "fine"), fakes_for_a_person=f("check", "fake"), fine_for_a_person=f("check", "fine"),
                ai_seconds=[r["seconds"] for r in res if r["by"] == "AI"])


def draft(ad, r, brand):
    return f"""This ad appears to impersonate {brand["name"]}.
Advertiser: {ad["advertiser"]}
Headline: {ad["headline"]}
Ad text: {ad["text"]}
Shown address: {ad["shown_domain"]}
Actual destination: {"not shown in the ad library" if ad.get("destination_hidden") else ad["final_domain"]}
Landing page: {ad["page_text"] or "see screenshot " + str(ad.get("screenshot"))}
Why: {r["reason"]}
Official websites: {", ".join(brand["domains"])}"""


def load_ads(path):
    """Reads an ads file, accepts full links as addresses, and stops with a clear message if something needed is missing."""
    with open(path) as f:
        ads = json.load(f)
    for i, ad in enumerate(ads, 1):
        missing = [k for k in ("headline", "shown_domain", "final_domain") if not ad.get(k)]
        if missing:
            raise SystemExit(f"Ad {i} in {path} is missing: {', '.join(missing)}")
        for k in ("shown_domain", "final_domain"):
            ad[k] = re.sub(r"^[a-z]+://", "", ad[k].strip().lower()).split("/")[0].split("?")[0].split(":")[0]
        for k in ("advertiser", "text", "page_text"):
            ad.setdefault(k, "")
        ad.setdefault("id", f"ad-{i:02}")
    if len({ad["id"] for ad in ads}) != len(ads):
        raise SystemExit(f"Two ads in {path} have the same id")
    return ads


def review(ads, res, drafts, brand):
    """The list a person works through: unsure ads first, then likely fakes with a draft report, then the rest."""
    by, out = {r["id"]: r for r in res}, [f"# Ads using the name {brand['name']}", "", "Nothing has been reported. A person decides what to send."]
    for v, title in (("check", "Needs a person"), ("fake", "Likely fake"), ("fine", "Left alone")):
        group = [a for a in ads if by[a["id"]]["verdict"] == v]
        out += ["", f"## {title} ({len(group)})"]
        for a in group:
            out += ["", f"**{a['headline']}** ({a['id']})", "", f"- Shows: {a['shown_domain']} (the library doesn't say where it really goes)" if a.get("destination_hidden") else f"- Goes to: {a['final_domain']}", f"- Why: {by[a['id']]['reason']}"]
            out += [f"- {label}: {a[k]}" for k, label in (("last_shown", "Last shown"), ("link", "See it in the ad library")) if a.get(k)]
            if a["id"] in drafts:
                out += ["", "```text", drafts[a["id"]].replace("```", ""), "```"]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=("first", "fresh", "advertisers"), default="first"); ap.add_argument("--ads", help="your own ads file, instead of --set"); ap.add_argument("--rules-only", action="store_true")
    ap.add_argument("--score", action="store_true"); ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args()
    if a.ads and a.score:
        ap.error("--score needs an answer file, which only the demo sets have")
    load = lambda f: json.load(open(os.path.join(HERE, f)))
    ads, brand = load_ads(a.ads or os.path.join(HERE, f"ads_{a.set}.json")), load("brand.json")
    os.makedirs(a.out, exist_ok=True)
    group = os.path.splitext(os.path.basename(a.ads))[0] if a.ads else a.set
    name = group + ("_rules_only" if a.rules_only else "_imajev")
    print(name)
    res = check(ads, brand, not a.rules_only); by = {r["id"]: r for r in res}
    out = {"set": group, "model": None if a.rules_only else "imajev-4b", "cutoffs": {"fake_at": FAKE_AT, "fine_at": FINE_AT, "unknown_at": UNKNOWN_AT}, "results": res,
           "drafts": {ad["id"]: draft(ad, by[ad["id"]], brand) for ad in ads if by[ad["id"]]["verdict"] == "fake"}}
    n = lambda v: sum(r["verdict"] == v for r in res)
    print(f"{n('fake')} likely fake, {n('check')} for a person, {n('fine')} left alone")
    if a.score:
        key = load(f"answers_{a.set}.json"); s = out["score"] = score(res, key); t = s["ai_seconds"]
        print(f"caught {s['caught']} of {s['fakes']} fakes, cleared {s['cleared']} of {s['fine']} fine ads" + (f", {sum(t)/len(t):.1f}s per AI check" if t else ""))
        for lab in ("missed", "false_alarms", "fakes_for_a_person", "fine_for_a_person"):
            for i in s[lab]: print(f"  {lab.replace('_', ' ')}: {i} ({key[i]['tests']})")
    json.dump(out, open(os.path.join(a.out, name + ".json"), "w"), indent=1)
    open(os.path.join(a.out, name + ".md"), "w").write(review(ads, res, out["drafts"], brand))
    print(f"Review list: {os.path.join(a.out, name + '.md')}")


if __name__ == "__main__":
    main()
