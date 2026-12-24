"""Builds page/index.html from the saved results. Run monitor.py on both sets first."""
import base64, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); L = lambda f: json.load(open(os.path.join(HERE, f)))
tag = "rules_only" if "--preview" in sys.argv else "imajev"
ads, S, R = [], {}, {}
for s in ("fresh", "first"):
    r, key = L(f"results/{s}_{tag}.json"), L(f"answers_{s}.json"); S[s] = r["score"]; R[s] = L(f"results/{s}_rules_only.json")["score"]
    by = {x["id"]: x for x in r["results"]}
    for a in L(f"ads_{s}.json"):
        shot = a.pop("screenshot"); a.update({k: by[a["id"]][k] for k in ("verdict", "reason", "model")}, draft=r["drafts"].get(a["id"]), **key[a["id"]])
        if shot: a["shot"] = "data:image/png;base64," + base64.b64encode(open(os.path.join(HERE, "pages", shot), "rb").read()).decode()
        ads.append(a)
def tot(d, k): return sum(len(x[k]) if isinstance(x[k], list) else x[k] for x in d.values())
def run(name, d): return dict(name=name, right=tot(d, "caught") + tot(d, "cleared"), person=tot(d, "fakes_for_a_person") + tot(d, "fine_for_a_person"), wrong=tot(d, "missed") + tot(d, "false_alarms"))
runs = [run("Fixed rules only", R), run("Fixed rules plus the local AI", S)]
T = {a["id"]: a["headline"] + ": " + a["tests"] for a in ads}
names = lambda *ks: [T[i] for k in ks for d in S.values() for i in d[k]]
sec = [t for d in S.values() for t in d["ai_seconds"]]
f = S["fresh"]
D = dict(ads=ads, runs=runs, calc=L("lost_traffic.json")["cases"]["middle"],
    find=f"With the AI, a person has {runs[1]['person']} ads to look at instead of {runs[0]['person']}",
    findp=f"It caught {tot(S,'caught')} of {tot(S,'fakes')} fakes across {len(ads)} ads, let {tot(S,'missed')} through and raised {tot(S,'false_alarms')} false alarms. On the {f['ads']} ads written before the model was run, it caught {f['caught']} of {f['fakes']}." + (f" Each AI check took about {sum(sec)/len(sec):.1f} seconds on a Mac." if sec else ""),
    lists=[dict(name="Fakes it let through", items=names("missed")), dict(name="False alarms", items=names("false_alarms")), dict(name="Sent to a person", items=names("fakes_for_a_person", "fine_for_a_person"))])
os.makedirs(os.path.join(HERE, "page"), exist_ok=True)
open(os.path.join(HERE, "page", "index.html"), "w").write(open(os.path.join(HERE, "page_template.html")).read().replace("__DATA__", json.dumps(D, ensure_ascii=False).replace("<", "\\u003c")))
print(D["find"]); print(D["findp"])
