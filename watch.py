#!/usr/bin/env python3
"""The whole check in one go, by hand or every day: collect ads, check the new ones, and tell you what needs a look.

  python3 watch.py                 run it now
  python3 watch.py --daily 10:00   run it every day at 10:00 (macOS)
  python3 watch.py --weekly 10:00  run it every Monday instead
  python3 watch.py --off           stop the schedule

Each run is kept in runs/<date and time>/: the ads as found, pictures of the Google ones, the decisions and report.html.
Nothing is reported to an ad platform.
"""
import argparse, contextlib, datetime, html, json, os, plistlib, signal, subprocess, sys, time, urllib.request
import collect, monitor

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "runs")
LABEL = "fake-ad-monitor"
PLIST = os.path.expanduser(f"~/Library/LaunchAgents/{LABEL}.plist")


def load(path, empty):
    return json.load(open(path)) if os.path.exists(path) else empty


def save(path, data):
    with open(path + ".part", "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(path + ".part", path)


def model_up(url):
    try:
        urllib.request.urlopen(url.rsplit("/", 1)[0] + "/models", timeout=5).close(); return True
    except OSError:
        return False


@contextlib.contextmanager
def model(url, log, wait=300):
    """Starts the AI if it isn't running, and stops it afterwards only if we started it."""
    if model_up(url):
        yield True; return
    with open(log, "w") as f:
        p = subprocess.Popen(["bash", os.path.join(HERE, "start_model.sh")], stdout=f, stderr=f, start_new_session=True)
    try:
        end = time.time() + wait
        while time.time() < end and p.poll() is None and not model_up(url):
            time.sleep(2)
        yield model_up(url)
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, signal.SIGTERM)
        p.wait(30)


def report_page(brand, ads, res, sources, when, notes):
    e, by = html.escape, {r["id"]: r for r in res}
    out = [f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Ads using the name {e(brand['name'])}</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:820px;margin:32px auto;padding:0 16px;color:#1c2430;background:#fff}}h2{{margin-top:36px}}article{{border-top:1px solid #d5dbe3;padding:14px 0}}
h3{{margin:0 0 4px;font-size:17px}}p{{margin:4px 0;overflow-wrap:anywhere}}.dim{{color:#596475}}.bad{{background:#fff1d6;border-left:4px solid #b26a00;padding:10px 14px}}pre{{white-space:pre-wrap;background:#f3f5f8;padding:12px}}img{{max-width:100%;border:1px solid #d5dbe3;margin-top:8px}}
</style><h1>Ads using the name {e(brand['name'])}</h1><p class="dim">{e(when)}. New ads only. Nothing has been reported to anyone.</p>"""]
    for n in notes:
        out.append(f'<p class="bad"><b>Not a complete check.</b> {e(n)}</p>')
    out.append("<ul>" + "".join(f"<li>{e(s['source'])}: not checked. {e(s['off'])}</li>" if s.get("off") else f"<li>{e(s['source'])}: {'not fully checked' if s['problem'] else 'checked'}, {s['read']} ads read, {s['to_check']} new to check</li>" for s in sources) + "<li>TikTok: not checked. It asks scripts to prove they're human.</li></ul>")
    for v, title in (("fake", "Likely fake"), ("check", "Needs a person"), ("fine", "Left alone")):
        group = [a for a in ads if by[a["id"]]["verdict"] == v]
        out.append(f"<h2>{title} ({len(group)})</h2>" + ("" if group else '<p class="dim">None.</p>'))
        for a in group:
            more = len(a.get("same_as", [])) - 1
            out.append(f"<article><h3>{e(a['headline'])}</h3><p>{e(a['text'])}</p><p><b>Why:</b> {e(by[a['id']]['reason'])}</p><p class=\"dim\">{e(a['id'].split('-')[0].capitalize())} ad by {e(a['advertiser'] or 'an unnamed advertiser')}. Shows {e(a['shown_domain'])}" + (". The library doesn't say where it really goes." if a.get("destination_hidden") else f", goes to {e(a['final_domain'])}.")
                       + (f" Last shown: {e(a['last_shown'])}." if a.get("last_shown") else "") + (f" Plus {more} more like it." if more > 0 else "") + "</p>"
                       + (f'<p><a href="{e(a["link"])}">See it in the ad library</a></p>' if a.get("link", "").startswith((collect.GOOGLE + "/", "https://www.facebook.com/ads/library/")) else "")
                       + (f'<img alt="The ad in the library" src="{e(a["picture"])}" loading="lazy">' if a.get("picture") and v != "fine" else "")
                       + (f"<details><summary>Draft report</summary><pre>{e(monitor.draft(a, by[a['id']], brand))}</pre></details>" if v == "fake" else "") + "</article>")
    return "\n".join(out)


def tell(title, text, page=None):
    print(f"{title}. {text}")
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run a", "-e", "display notification (item 2 of a) with title (item 1 of a)", "-e", "end run", title, text], capture_output=True)
        if page:
            subprocess.run(["open", page], capture_output=True)


def run(brand, sources=collect.SOURCES, limit=2500, gather=collect.collect, open_page=True):
    now = datetime.datetime.now()
    folder = name = os.path.join(RUNS, now.strftime("%Y-%m-%d_%H%M%S")); k = 1
    while os.path.exists(folder):
        k += 1; folder = f"{name}_{k}"
    pictures = os.path.join(folder, "pictures"); os.makedirs(pictures)
    seen_file = os.path.join(RUNS, "seen.json"); seen = load(seen_file, {})
    ads, report = gather(brand, sources, limit, seen, pictures=pictures)
    save(os.path.join(folder, "ads.json"), ads)
    ads = monitor.load_ads(os.path.join(folder, "ads.json"))
    notes = [s["problem"] for s in report if s["problem"]]
    notes += [f"{s['source']} returned no ads at all, which is unusual." for s in report if not s["problem"] and not s.get("off") and not s["read"]]
    if any(monitor.rules(a, brand) is None for a in ads):
        with model(brand["model_url"], os.path.join(folder, "model.log")) as ready:
            if not ready:
                notes.append("The AI didn't start, so a person has to check the ads it would have judged. See model.log.")
            res = monitor.check(ads, brand, ready)
    else:
        res = monitor.check(ads, brand, False)
    for a in ads:
        if os.path.exists(os.path.join(pictures, a["id"] + ".png")):
            a["picture"] = f"pictures/{a['id']}.png"
    save(os.path.join(folder, "results.json"), dict(when=now.isoformat(timespec="seconds"), sources=report, notes=notes, ads=ads, results=res))
    page = os.path.join(folder, "report.html")
    with open(page, "w") as f:
        f.write(report_page(brand, ads, res, report, now.strftime("%B %-d, %Y at %H:%M"), notes))
    for a in ads:  # only once everything is saved, so a crash means the ads come up again
        if a.get("unread"):
            continue  # try again next time
        for i in {a["id"], *a.get("same_as", [])}:
            seen.setdefault(i, now.date().isoformat())
    save(seen_file, seen)
    n = lambda v: sum(r["verdict"] == v for r in res)
    look = n("fake") + n("check")
    text = f"{n('fake')} likely fake and {n('check')} to check" if look else "No new ads need a look"
    if notes:
        text += f". Not a complete check: {len(notes)} problem{'s' if len(notes) > 1 else ''}, see the report"
    tell(f"Ads using the name {brand['name']}", text + ".", page if open_page and look else None)
    print(f"Report: {page}")
    return dict(folder=folder, results=res, notes=notes)


def schedule(at, weekly):
    if sys.platform != "darwin":
        raise SystemExit("The schedule only works on a Mac. Elsewhere, have cron run: python3 watch.py")
    home = os.path.expanduser("~")
    if any(HERE.startswith(os.path.join(home, d) + os.sep) for d in ("Documents", "Desktop", "Downloads")) or "/Library/Mobile Documents/" in HERE:
        raise SystemExit("macOS stops scheduled scripts from reading Documents, Desktop, Downloads and iCloud. Move this folder to your home folder, then try again.")
    try:
        t = datetime.datetime.strptime(at, "%H:%M")
    except ValueError:
        raise SystemExit("Give the time like this: 10:00")
    collect.load_brand(); os.makedirs(RUNS, exist_ok=True); os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    log = os.path.join(RUNS, "schedule.log")
    with open(PLIST, "wb") as f:
        plistlib.dump(dict(Label=LABEL, ProgramArguments=[sys.executable, os.path.join(HERE, "watch.py")], WorkingDirectory=HERE, StandardOutPath=log, StandardErrorPath=log,
                           EnvironmentVariables=dict(PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", PYTHONUNBUFFERED="1"),
                           StartCalendarInterval=dict(Hour=t.hour, Minute=t.minute, **({"Weekday": 1} if weekly else {}))), f)
    where = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{where}/{LABEL}"], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", where, PLIST], check=True)
    print(f"On. It runs {'every Monday' if weekly else 'every day'} at {at}. If the Mac is asleep then, it runs when it wakes. If it's switched off, that run is missed.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--daily", metavar="TIME"); g.add_argument("--weekly", metavar="TIME"); g.add_argument("--off", action="store_true")
    ap.add_argument("--from", dest="source", choices=("all", *collect.SOURCES), default="all"); ap.add_argument("--limit", type=int, default=2500)
    a = ap.parse_args()
    if a.off:
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)
        if os.path.exists(PLIST): os.remove(PLIST)
        return print("Off.")
    if a.daily or a.weekly:
        return schedule(a.daily or a.weekly, bool(a.weekly))
    try:
        run(collect.load_brand(), collect.SOURCES if a.source == "all" else (a.source,), a.limit)
    except Exception as e:
        tell("Fake ad check failed", f"Nothing was checked this time ({type(e).__name__}). See runs/schedule.log."); raise


if __name__ == "__main__":
    main()
