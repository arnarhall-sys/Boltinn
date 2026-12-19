#!/usr/bin/env python3
"""Lifandi stig yfirstandandi umferðar í Fantasy Premier League (event/{gw}/live + fixtures).
Skrifar data/fplgw.js (window.FPLGW=...) svo appið geti sett saman besta lið umferðarinnar."""
import json, sys, urllib.request
boot = json.load(open(sys.argv[1]))
ev = next((e for e in boot["events"] if e.get("is_current")), None) or next((e for e in reversed(boot["events"]) if e.get("finished")), None)
if not ev: sys.exit(0)
gw = ev["id"]
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 Boltinn"}), timeout=40))
live = get(f"https://fantasy.premierleague.com/api/event/{gw}/live/")
fx = get(f"https://fantasy.premierleague.com/api/fixtures/?event={gw}")
pts = {}
for el in live.get("elements", []):
    s = el["stats"]
    if s.get("minutes", 0) > 0 or s.get("total_points", 0) != 0:
        pts[el["id"]] = [s["total_points"], s["minutes"], s["goals_scored"], s["assists"], s["clean_sheets"], s["bonus"], s["saves"]]
out = {"gw": gw, "name": ev.get("name", f"Gameweek {gw}"), "finished": ev.get("finished", False),
       "fixtures": [{"h": f["team_h"], "a": f["team_a"], "hs": f["team_h_score"], "as": f["team_a_score"], "started": f["started"], "done": f["finished"] or f.get("finished_provisional", False), "ko": f["kickoff_time"]} for f in fx],
       "pts": pts}
nxt = next((e for e in boot["events"] if e.get("is_next")), None)
if nxt:
    nf = get(f"https://fantasy.premierleague.com/api/fixtures/?event={nxt['id']}")
    out["next"] = {"gw": nxt["id"], "name": nxt.get("name", ""), "deadline": nxt.get("deadline_time"),
                   "fixtures": [{"h": f["team_h"], "a": f["team_a"], "hd": f["team_h_difficulty"], "ad": f["team_a_difficulty"], "ko": f["kickoff_time"]} for f in nf]}
open(sys.argv[2] + "/fplgw.js", "w").write("window.FPLGW=" + json.dumps(out, separators=(",", ":")) + ";\n")
print(f"FPL umferð {gw}: {len(pts)} leikmenn með stig, {sum(1 for f in fx if f['finished'] or f.get('finished_provisional'))}/{len(fx)} leikjum lokið", file=sys.stderr)
