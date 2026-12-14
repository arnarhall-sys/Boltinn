#!/usr/bin/env python3
"""Sækir RSS-strauma fótboltahlaðvarpa og skrifar data/pods.js (window.PODS=...).
Fyrst í listanum: Dr. Football (Hjörvar Hafliðason)."""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

PODS = [
    {"id": "drfootball", "name": "Dr. Football", "host": "Hjörvar Hafliðason",
     "rss": "https://rss2.flightcast.com/oc93y2au2em6nuna7rp6dmsl.xml",
     "links": {"Spotify": "https://open.spotify.com/show/0GfAPzXy3KIN089YC4MSHq",
               "Apple Podcasts": "https://podcasts.apple.com/podcast/id1403578726"}},
    {"id": "thungavigtin", "name": "Þungavigtin", "host": "Tal",
     "rss": "https://rss.buzzsprout.com/1861099.rss",
     "links": {"Apple Podcasts": "https://podcasts.apple.com/podcast/id1588387328"}},
    {"id": "fotboltinet", "name": "Fotbolti.net", "host": "Útvarpsþátturinn, Innkastið o.fl.",
     "rss": "https://fotbolti.net/podcast_fn.php",
     "links": {"fotbolti.net": "https://fotbolti.net", "Apple Podcasts": "https://podcasts.apple.com/podcast/id1094854161"}},
]
IT = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"

def txt(s, n=320):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = re.sub(r"&nbsp;|&#160;", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n] + ("…" if len(s) > n else "")

def dur(v):
    if not v: return 0
    if ":" in v:
        p = [int(x or 0) for x in v.split(":")]
        while len(p) < 3: p.insert(0, 0)
        return p[0]*3600 + p[1]*60 + p[2]
    try: return int(float(v))
    except: return 0

out = []
for P in PODS:
    try:
        req = urllib.request.Request(P["rss"], headers={"User-Agent": "Mozilla/5.0 Boltinn"})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=40).read())
        ch = root.find("channel")
        img = (ch.find(IT + "image").get("href") if ch.find(IT + "image") is not None else (ch.findtext("image/url") or ""))
        eps = []
        for it in ch.findall("item")[:80]:
            enc = it.find("enclosure")
            if enc is None or not enc.get("url"): continue
            try: d = parsedate_to_datetime(it.findtext("pubDate")).isoformat()
            except Exception: d = ""
            ie = it.find(IT + "image")
            eps.append({"id": (it.findtext("guid") or enc.get("url"))[-40:], "t": txt(it.findtext("title"), 200), "d": d,
                        "dur": dur(it.findtext(IT + "duration")), "url": enc.get("url"), "type": enc.get("type", ""),
                        "desc": txt(it.findtext("description") or it.findtext(IT + "summary")),
                        "img": ie.get("href") if ie is not None else ""})
        out.append({**{k: v for k, v in P.items() if k != "rss"}, "img": img, "desc": txt(ch.findtext("description"), 300), "eps": eps})
        print(P["name"], len(eps), "þættir", file=sys.stderr)
    except Exception as e:
        print("Villa", P["name"], e, file=sys.stderr)

if out:
    open(sys.argv[1] + "/pods.js", "w").write("window.PODS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
