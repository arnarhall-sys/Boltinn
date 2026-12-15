#!/usr/bin/env python3
"""Ítalska kvennadeildin (Serie A Women) – staða, úrslit og markahæstu leikmenn úr Wikipedia-síðu tímabilsins.
ESPN er ekki með deildina og FIGC býður ekki opin gögn. Skrifar data/itaw.js (window.ITAW=...)."""
import json, re, sys, urllib.request, urllib.parse, datetime

def raw(title):
    u = "https://en.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"title": title, "action": "raw"})
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Boltinn/1.0 (github.com/arnarhall-sys/Boltinn)"}), timeout=40).read().decode()

now = datetime.date.today()
y = now.year if now.month >= 7 else now.year - 1
title = f"{y}–{str(y+1)[2:]} Serie A (women)"
txt = raw(title)

def section(name):
    m = re.search(r"^==+\s*" + re.escape(name) + r"\s*==+\s*$", txt, re.M)
    if not m: return ""
    rest = txt[m.end():]
    n = re.search(r"^==[^=]", rest, re.M)
    return rest[:n.start()] if n else rest

def link_text(s):
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    return re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", s).strip()

tbl = section("League table")
P = lambda k: {m.group(1): m.group(2).strip() for m in re.finditer(r"\|\s*" + k + r"_([A-Z0-9]+)\s*=\s*([^|\n]*)", tbl)}
names = {k: link_text(v) for k, v in re.findall(r"\|\s*name_([A-Z0-9]+)\s*=\s*(\[\[[^\]]*\]\]|[^|\n]*)", tbl)}
targets = {k: v for k, v in re.findall(r"\|\s*name_([A-Z0-9]+)\s*=\s*\[\[([^|\]]+)", tbl)}
order = [x.strip() for x in re.search(r"team_order\s*=\s*([^\n|]*)", tbl).group(1).split(",") if x.strip()]
W, D, L, GF, GA = P("win"), P("draw"), P("loss"), P("gf"), P("ga")
adj = P("adjust_points")
table = []
for i, c in enumerate(order):
    w, d, l, gf, ga = (int(x.get(c) or 0) for x in (W, D, L, GF, GA))
    table.append({"pos": i + 1, "code": c, "name": names.get(c, c), "p": w + d + l, "w": w, "d": d, "l": l, "gf": gf, "ga": ga, "pts": w * 3 + d + int(adj.get(c) or 0)})
upd = (re.search(r"\|update\s*=\s*([^\n|]*)", tbl) or [None, ""])[1].strip()

res = section("Results")
results, remaining = [], []
for h, a, s in re.findall(r"\|\s*match_([A-Z0-9]+)_([A-Z0-9]+)\s*=\s*([^\n|]*)", res):
    s = link_text(s).replace("-", "–").strip()
    if re.match(r"^\d+\s*–\s*\d+", s): results.append({"h": h, "a": a, "s": re.sub(r"\s", "", s)})
    else: remaining.append({"h": h, "a": a})

sc = section("Top scorers")
scorers, rank, goals = [], None, None
for row in sc.split("|-")[1:]:
    cells = [c.strip() for c in re.split(r"\n\s*\|", "\n" + row) if c.strip() and not c.strip().startswith("!")]
    cells = [re.sub(r'^(rowspan|align|style)="[^"]*"\s*\|\s*', "", c) for c in cells]
    cells = [re.sub(r'^align="[^"]*"\s*\|\s*', "", c) for c in cells]
    if not cells: continue
    if re.match(r"^\d+$", cells[0]): rank = int(cells[0]); cells = cells[1:]
    if len(cells) >= 2:
        flag = (re.search(r"flagicon\|([A-Z]{3})", cells[0]) or [None, ""])[1]
        if len(cells) >= 3 and re.match(r"^\d+", cells[2]): goals = int(re.match(r"\d+", cells[2]).group())
        scorers.append({"rank": rank, "name": link_text(cells[0]), "club": link_text(cells[1]), "g": goals, "flag": flag})
    if "|}" in row: break

# Lið: þjálfari og leikmannahópur af Wikipedia-síðu hvers liðs ({{Fs player}})
POS = {"GK": "Markvörður", "DF": "Varnarmaður", "MF": "Miðjumaður", "FW": "Sóknarmaður"}
teams = {}
for c, t in targets.items():
    try:
        w = raw(t)
        mg = re.search(r"\|\s*(?:manager|head_coach|coach)\s*=\s*([^\n]*)", w)
        # Leikmenn: {{Fs player}} eða {{Football squad player}} undir fyrsta "squad"-kaflanum (ekki lán/ungmenni/fyrrverandi)
        squad, head, started = [], "", False
        for line in w.split("\n"):
            hm_ = re.match(r"^=+\s*(.*?)\s*=+\s*$", line)
            if hm_:
                head = hm_.group(1).lower()
                if started and re.search(r"loan|youth|primavera|former|notable|retired|staff|record|honour|history", head): break
                continue
            m = re.match(r"\s*\{\{\s*(?:[Ff]s player|[Ff]ootball squad player|[Ff]s2 player)\s*\|(.*)\}\}\s*$", line)
            if not m or re.search(r"loan|youth|primavera|former|notable|retired", head): continue
            started = True
            f = dict((a.split("=", 1)[0].strip(), a.split("=", 1)[1].strip()) for a in re.split(r"\|(?![^\[]*\]\])(?![^{]*\}\})", m.group(1)) if "=" in a)
            nm = f.get("name", "")
            wt = (re.search(r"\[\[([^|\]]+)", nm) or [None, ""])[1]
            squad.append({"no": f.get("no", ""), "pos": f.get("pos", "").upper()[:2], "nat": f.get("nat", ""), "name": link_text(nm), "wt": wt, "cap": "captain" in f.get("other", "").lower()})
        teams[c] = {"title": t, "coach": link_text(mg.group(1)) if mg else "", "squad": squad}
    except Exception as e:
        print("lið", c, e, file=sys.stderr)
print("Hópar:", {c: len(t["squad"]) for c, t in teams.items()}, file=sys.stderr)

out = {"title": title, "updated": upd, "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
       "names": names, "table": table, "results": results, "remaining": len(remaining), "scorers": scorers[:40], "teams": teams}
open(sys.argv[1] + "/itaw.js", "w").write("window.ITAW=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(f"ITAW: {len(table)} lið, {len(results)} úrslit, {len(scorers)} markaskorarar, uppfært {upd}", file=sys.stderr)
