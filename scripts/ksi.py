#!/usr/bin/env python3
"""Boltinn – sækir íslensku mótin úr vefþjónustu KSÍ (cms.ksi.is/webapi/v1) og skrifar data/isl.js"""
import json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

API = 'https://cms.ksi.is/webapi/v1'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'data'
calls = 0

def get(path):
    global calls
    for attempt in range(3):
        try:
            calls += 1
            req = urllib.request.Request(API + path, headers={'User-Agent': 'Mozilla/5.0 Boltinn', 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            err = e; time.sleep(2)
    print('villa', path, err, file=sys.stderr); return None

def paged(path, size=1000):
    out, page = [], 0
    while True:
        j = get(f'{path}{"&" if "?" in path else "?"}page={page}&pageSize={size}')
        pl = (j or {}).get('paginatedList') or {}
        data = pl.get('data') or []
        out += data
        page += 1
        if not data or page >= (pl.get('totalPages') or 0) or page > 60: break
    return out

COMPS = {
  'isl.1':    r'Besta deild karla',
  'isl.w1':   r'Besta deild kvenna',
  'isl.2':    r'Lengjudeild karla',
  'isl.w2':   r'Lengjudeild kvenna',
  'isl.cup':  r'Mjólkurbikar karla',
  'isl.wcup': r'Mjólkurbikar kvenna',
  'isl.lcup': r'Lengjubikar karla.*A deild',
}

now = datetime.now(timezone.utc).replace(tzinfo=None)
matches = paged('/matches')
print('leikir alls', len(matches), file=sys.stderr)

def score(r):
    if not r: return None
    for k in ('totalGoals', 'goalsAfterRegularTime', 'currentGoals'):
        if r.get(k) is not None: return r[k]
    return None

def norm_match(m, lg):
    d = m.get('date') or ''
    try: dt = datetime.fromisoformat(d[:19])
    except Exception: dt = None
    status = (m.get('matchStatus') or '').upper()
    live = m.get('liveStatus')
    played = status in ('SPILAÐUR', 'LOKIÐ') or (live == 4 and dt and dt < now) or (dt is not None and dt < now - timedelta(hours=3) and not re.search(r'FREST|AFLÝ|AFLY|ÓSPIL|FELL', status))
    inplay = (not played) and dt and dt <= now < dt + timedelta(hours=2, minutes=30) and live not in (None, 0, 4)
    hs, as_ = score(m.get('homeTeamResult')), score(m.get('awayTeamResult'))
    if (hs is None or as_ is None) or (played and not m.get('homeTeamResult')):
        mm = re.search(r'(\d+)\s*:\s*(\d+)\s*$', (m.get('description') or '').strip())
        if mm: hs, as_ = int(mm.group(1)), int(mm.group(2))
    hr, ar = m.get('homeTeamResult') or {}, m.get('awayTeamResult') or {}
    H, A = m.get('homeTeam') or {}, m.get('awayTeam') or {}
    logo = lambda t: ((t.get('club') or {}).get('logo') or t.get('logo') or '')
    return {
        'id': m.get('id'), 'date': d[:19], 'round': m.get('round'), 'lg': lg,
        'comp': (m.get('competition') or {}).get('name'),
        'home': H.get('name'), 'away': A.get('name'), 'hid': H.get('teamId'), 'aid': A.get('teamId'),
        'hlogo': logo(H), 'alogo': logo(A),
        'hs': hs if (played or inplay) else None, 'as': as_ if (played or inplay) else None,
        'ht': f"{hr.get('goalsAfterHalfTime')}-{ar.get('goalsAfterHalfTime')}" if played and hr.get('goalsAfterHalfTime') is not None else None,
        'live': bool(inplay), 'minute': m.get('currentMinute') if inplay else None,
        'venue': m.get('facility'), 'att': m.get('attendance') or None, 'status': m.get('matchStatus'),
        'hred': m.get('homeTeamRedCards'), 'ared': m.get('awayTeamRedCards'),
    }

def table(ms, teams_only=None):
    t = {}
    for m in ms:
        for side in ('h', 'a'):
            tid, name = (m['hid'], m['home']) if side == 'h' else (m['aid'], m['away'])
            if tid is None: continue
            t.setdefault(tid, {'id': tid, 'team': name, 'logo': m['hlogo'] if side == 'h' else m['alogo'], 'p': 0, 'w': 0, 'd': 0, 'l': 0, 'gf': 0, 'ga': 0, 'pts': 0, 'form': []})
        if m['hs'] is None or m['live']: continue
        for tid, gf, ga in ((m['hid'], m['hs'], m['as']), (m['aid'], m['as'], m['hs'])):
            r = t[tid]; r['p'] += 1; r['gf'] += gf; r['ga'] += ga
            res = 'w' if gf > ga else 'd' if gf == ga else 'l'
            r[res] += 1; r['pts'] += 3 if res == 'w' else 1 if res == 'd' else 0
            r['form'].append((m['date'], res.upper().replace('W', 'S').replace('D', 'J').replace('L', 'T')))
    rows = [r for r in t.values() if teams_only is None or r['id'] in teams_only]
    for r in rows:
        r['gd'] = r['gf'] - r['ga']; r['form'] = [x[1] for x in sorted(r['form'])[-5:]]
    rows.sort(key=lambda r: (-r['pts'], -r['gd'], -r['gf'], r['team'] or ''))
    for i, r in enumerate(rows): r['pos'] = i + 1
    return rows

out = {'updated': datetime.now().strftime('%d.%m.%Y %H:%M'), 'source': 'KSÍ', 'comps': {}, 'matches': [], 'events': {}, 'players': {}, 'sample': {}}
for lg, rx in COMPS.items():
    cand = [m for m in matches if re.search(rx, (m.get('competition') or {}).get('name') or '', re.I)]
    if not cand: continue
    seasons = sorted({(m.get('competition') or {}).get('season') or '' for m in cand})
    season = seasons[-1]
    cand = [m for m in cand if ((m.get('competition') or {}).get('season') or '') == season]
    ms = sorted((norm_match(m, lg) for m in cand), key=lambda x: x['date'])
    out['matches'] += ms
    names = sorted({m['comp'] for m in ms})
    comp = {'season': season, 'matches': ms, 'tables': [], 'scorers': [], 'names': names}
    short = lambda n: re.sub(r'^Íslandsmót KSÍ - |^Bikarkeppni KSÍ - ', '', n).strip()
    if 'mjólkurbikar' not in rx.lower():
        base = [m for m in ms if not re.search(r'umspil|úrslit', m['comp'], re.I)]
        splits = [n for n in names if re.search(r'efri|neðri', n, re.I)]
        groups = [n for n in names if re.search(r'riðill', n, re.I)]
        if splits:
            for n in sorted(splits, key=lambda x: 0 if re.search('efri', x, re.I) else 1):
                ids = {m['hid'] for m in ms if m['comp'] == n} | {m['aid'] for m in ms if m['comp'] == n}
                comp['tables'].append({'name': short(n), 'rows': table(base, ids)})
        elif groups:
            for n in groups: comp['tables'].append({'name': short(n), 'rows': table([m for m in ms if m['comp'] == n])})
        else:
            comp['tables'].append({'name': short(names[0]), 'rows': table(base)})
    for m in ms: m['comp'] = short(m['comp'])
    out['comps'][lg] = comp

# Leikskýrslur (byrjunarlið, atburðir) fyrir leiki síðustu 10 daga og næstu 2 daga
lo, hi = (now - timedelta(days=10)).isoformat(), (now + timedelta(days=2)).isoformat()
near = sorted((m for m in out['matches'] if m['id'] and lo <= m['date'] <= hi), key=lambda m: m['date'], reverse=True)[:80]
for m in near:
    d = get(f"/matches/{m['id']}")
    if not d: continue
    lu = d.get('lineups') or {}
    pl = []
    for side, tid in (('home', m['hid']), ('away', m['aid'])):
        for p in ((lu.get(side) or {}).get('players') or []):
            pl.append({'name': p.get('name'), 'club': tid, 'shirt': p.get('shirtNumber'), 'starting': bool(p.get('starting')), 'captain': bool(p.get('captain')), 'pos': p.get('position')})
    if pl: out['players'][m['id']] = pl
    evs = d.get('matchEvents') or []
    if evs and 'event' not in out['sample']: out['sample']['event'] = evs[0]
    ev = []
    for e in evs:
        nm = e.get('personName') or e.get('playerName') or e.get('name') or ((e.get('person') or e.get('player') or {}).get('name'))
        typ = e.get('eventTypeDescription') or e.get('eventType') or e.get('type') or e.get('description') or ''
        tid = e.get('teamId') or ((e.get('team') or {}).get('teamId')) or ((e.get('team') or {}).get('id'))
        if tid is None and 'isHomeTeam' in e: tid = m['hid'] if e['isHomeTeam'] else m['aid']
        if tid is None and e.get('homeAway'): tid = m['hid'] if str(e['homeAway']).lower().startswith('h') else m['aid']
        ev.append({'name': nm, 'club': tid, 'min': e.get('minute') or e.get('matchMinute') or e.get('time'), 'type': str(typ)})
    if ev: out['events'][m['id']] = ev

out['calls'] = calls
from collections import Counter
cn = Counter(((m.get('competition') or {}).get('name') or '') for m in matches)
out['statuses'] = Counter(f"{m.get('matchStatus')}|{m.get('liveStatus')}" for m in matches if 'Besta deild karla 2026' in ((m.get('competition') or {}).get('name') or ''))
out['compnames'] = sorted([[n, c] for n, c in cn.items() if re.search(r'best|lengj|mjólk|bikar|deild|úrval', n, re.I) and not re.search(r'flokk|U-?1|yngri', n, re.I)])[:200]
dates = sorted((m.get('date') or '') for m in matches)
out['range'] = [dates[0] if dates else None, dates[-1] if dates else None, len(matches)]
js = json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
open(f'{OUT}/isl.js', 'w', encoding='utf-8').write(f'window.ISL_DATA={js};\n')
print('köll', calls, 'keppnir', list(out['comps']), file=sys.stderr)
