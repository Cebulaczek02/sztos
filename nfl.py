#!/usr/bin/env python3
"""Sztos: zakładka „NFL i tenis” (od 28.12.2026, polecenie właściciela: wybrać sport najłatwiejszy do przewidywania i dodać).

  python3 -I nfl.py ../index.html   # po tenis.py: rozlicz, dodaj typy i kupon tygodnia, wpisz blok /*SPO*/ do aplikacji
  python3 -I nfl.py --test          # sprawdzian zasady na meczach od 2006 r.

Dlaczego NFL: 28.12.2026 na wyraźnych faworytach Superbet zostawiał tu ok. 96,7 zł ze 100 (tenis 96,4, NBA 96,1, piłka 95,9, siatkówka 95,2), a dane z 5534 meczów są za darmo (nflverse).
Zasada: wygrana faworyta z szansą od 70% (kurs bez marży, Shin), gdy ranking Elo daje mu co najmniej 60%, kurs od 1,15. W ostatniej kolejce sezonu zasadniczego (18) typów nie ma, bo drużyny pewne swego oszczędzają zawodników.
Na 5534 meczach faworyci z szansą od 70% oddawali 98 zł ze 100 (±1) przy marży rynku 2,8%; u Superbetu marża to ok. 5,5%, więc trzeba liczyć ok. 97 zł. Kursy są dokładniejsze od Elo (błąd 0,609 i 0,630).
Kupon tygodnia: 2-3 typy, kurs 1,90-2,40, najwyższa łączna szansa. Typy i kupon po zapisaniu się nie zmieniają. Nie wchodzą do wirtualnego balansu.
Typy są w ../nfl/typy.json (poza repozytorium), wyniki z ESPN.
"""
import csv, importlib.util, io, itertools, json, math, os, re, sys, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'nfl'); PLIK = os.path.join(D, 'typy.json')
PL, NY = ZoneInfo('Europe/Warsaw'), ZoneInfo('America/New_York')
MIN_P, MIN_E, MIN_K = .70, .60, 1.15
RX = re.compile(r'/\*SPO\*/const SPO=(.*?);/\*SPOEND\*/', re.S)
DR = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX', 'Kansas City Chiefs': 'KC', 'Los Angeles Rams': 'LA', 'Los Angeles Chargers': 'LAC', 'Las Vegas Raiders': 'LV', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
POZ = {'QB': 'rozgrywający', 'RB': 'biegacz', 'WR': 'skrzydłowy', 'TE': 'tight end', 'OT': 'linia ataku', 'G': 'linia ataku', 'C': 'linia ataku', 'DE': 'linia obrony', 'DT': 'linia obrony', 'LB': 'obrona', 'CB': 'obrona', 'S': 'obrona'}
WAGA = ['QB', 'WR', 'OT', 'RB', 'TE', 'CB', 'DE', 'LB', 'S', 'DT', 'G', 'C']
pl = lambda x, n=1: ('%.*f' % (n, x)).replace('.', ',')


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()


def mecze(): return sorted(csv.DictReader(io.StringIO(get('https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv').decode())), key=lambda r: (r['gameday'], r['gametime']))


def elo(R, przed=None):
    """Elo z przewagą boiska 48 pkt i wagą różnicy punktów; po sezonie wraca o 1/3 do średniej"""
    E, sez = {}, None
    for r in R:
        if r['season'] != sez: E = {k: 1505 + (v - 1505) * .67 for k, v in E.items()}; sez = r['season']
        h, a = r['home_team'], r['away_team']; d = E.get(h, 1505) - E.get(a, 1505) + (48 if r['location'] == 'Home' else 0); p = 1 / (1 + 10 ** (-d / 400))
        if przed is not None: przed[r['game_id']] = p
        if not r['result']: continue
        m = float(r['result']); w = 1 if m > 0 else 0 if m < 0 else .5; k = 20 * math.log(abs(m) + 1) * 2.2 / ((d if w else -d) * .001 + 2.2) * (w - p); E[h] = E.get(h, 1505) + k; E[a] = E.get(a, 1505) - k
    return E


def test():
    R = mecze(); P = {}; elo(R, P); sb = modul('sb_tasiemki'); dec = lambda x: 1 + float(x) / 100 if float(x) > 0 else 1 - 100 / float(x); Q = {}
    for r in R:
        if not (r['home_moneyline'] and r['away_moneyline'] and r['result']) or (r['game_type'] == 'REG' and r['week'] == ('18' if r['season'] >= '2021' else '17')): continue
        o = [dec(r['home_moneyline']), dec(r['away_moneyline'])]; q = sb.bez_marzy(o); i = 0 if o[0] < o[1] else 1; m = float(r['result']) * (1 - 2 * i); e = P[r['game_id']]; e = e if i == 0 else 1 - e
        if q[i] >= MIN_P and e >= MIN_E and o[i] >= MIN_K:
            for k in ('2006-2016' if r['season'] < '2017' else '2017-', 'razem'): Q.setdefault(k, []).append((q[i], o[i], m))
    for k, q in sorted(Q.items()):
        z = [o * (m > 0) + (m == 0) for p, o, m in q]; n = len(z); s = sum(z) / n; print('%-10s typów %d, zakładane %.1f%%, weszło %.1f%%, z 100 zł wraca %.1f (±%.1f)' % (k, n, 100 * sum(x[0] for x in q) / n, 100 * sum(x[2] > 0 for x in q) / n, 100 * s, 100 * (sum((v - s) ** 2 for v in z) / n / n) ** .5))


def wyniki(B, now):
    ot = [b for b in B if b['r'] is None and datetime.fromisoformat(b['start']) < now - timedelta(hours=2)]
    for d in sorted({datetime.fromisoformat(b['start']).astimezone(NY).strftime('%Y%m%d') for b in ot}):
        for e in json.loads(get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=' + d))['events']:
            t = {x['homeAway']: (x['team']['displayName'], int(x.get('score') or 0)) for x in e['competitions'][0]['competitors']}
            for b in ot:
                if e['status']['type']['completed'] and (b['h'], b['a']) == (t['home'][0], t['away'][0]):
                    x, y = t['home'][1], t['away'][1]; b['wynik'] = '%d:%d' % (x, y); b['r'] = -1 if x == y else int((x > y) == (b['typ'] == b['h'])); print('ROZLICZONY', b['h'], '–', b['a'], b['wynik'], {1: 'wszedł', 0: 'nie wszedł', -1: 'zwrot'}[b['r']])


def forma(R, sez, t):
    G = [(float(r['home_score']), float(r['away_score'])) if r['home_team'] == t else (float(r['away_score']), float(r['home_score'])) for r in R if r['season'] == sez and r['result'] and t in (r['home_team'], r['away_team'])]
    w = lambda q: (sum(x > y for x, y in q), sum(x < y for x, y in q), sum(x == y for x, y in q)); n = max(1, len(G)); return w(G), w(G[-5:]), sum(x for x, _ in G) / n, sum(y for _, y in G) / n


def braki(INJ, t, now):
    out, zap = [], []
    for i in INJ.get(t, []):
        p = (i['athlete'].get('position') or {}).get('abbreviation'); ty = (i.get('details') or {}).get('type') or ''
        if p not in POZ or i['status'] == 'Active' or 'Decision' in ty: continue
        (zap if i['status'] in ('Questionable', 'Doubtful') else out).append((WAGA.index(p), '%s (%s)' % (i['athlete']['displayName'], POZ[p])))
    return [x for _, x in sorted(out)][:4], [x for _, x in sorted(zap)][:3]


def opis(R, INJ, r, f, u, p, e, now):
    A = {v: k for k, v in DR.items()}; s = r['season']; T = []
    for t in (f, u):
        (w, l, d), (w5, l5, d5), z, c = forma(R, s, t); rem = lambda n: ' i %d %s' % (n, 'remis' if n == 1 else 'remisy') if n else ''
        T.append('%s: %d wygr., %d przegr.%s, z ostatnich 5 meczów wygrane %d. Średnio zdobywa %s pkt, traci %s.' % (A[t], w, l, rem(d), w5, pl(z), pl(c)))
    h = [x for x in R if x['season'] == s and x['result'] and {x['home_team'], x['away_team']} == {f, u}]
    if h: x = h[-1]; T.append('W tym sezonie grali już ze sobą: %s – %s %s:%s.' % (A[x['home_team']], A[x['away_team']], x['home_score'], x['away_score']))
    B = []
    for t in (f, u):
        o, q = braki(INJ, A[t], now); B.append('%s: %s%s.' % (A[t], 'kontuzjowani ' + ', '.join(o) if o else 'brak ważnych nieobecnych', '; niepewni ' + ', '.join(q) if q else ''))
    T.append('Nasz ranking z wyników daje faworytowi %d%%, a kursy bez marży %d%%.' % (round(e * 100), round(p * 100)))
    return T, B


def main():
    if '--test' in sys.argv: return test()
    now = datetime.now(PL); os.makedirs(D, exist_ok=True); S = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else {'typy': [], 'kupony': []}
    wyniki(S['typy'], now); R = mecze(); E = elo(R); m = modul('sb_tasiemki'); st = m.get('struct')['data']; T = {t['id']: t['localNames'].get('pl-PL') or '' for t in st['tournaments']}
    INJ = {t['displayName']: t['injuries'] for t in json.loads(get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries'))['injuries']}
    u = now.astimezone(ZoneInfo('UTC')); L = m.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime('%Y-%m-%d+%H:%M:%S'), (u + timedelta(days=7)).strftime('%Y-%m-%d+%H:%M:%S')))['data']
    N = {b['id']: b for b in S['typy']}
    for e in sorted(L, key=lambda e: e['matchDate']):
        g = [x.strip() for x in e['matchName'].split('·')]
        if e['sportId'] != 12 or not T.get(str(e['tournamentId']), '').endswith('NFL') or len(g) != 2: continue
        if any(x not in DR for x in g): print('UWAGA: nieznana drużyna', g); continue
        t = m.pl_time(e['matchDate']).replace(tzinfo=PL); h, a = DR[g[0]], DR[g[1]]
        r = next((r for r in R if (r['home_team'], r['away_team']) == (h, a) and abs(datetime.fromisoformat(r['gameday']) - t.replace(tzinfo=None)) < timedelta(days=2)), None)
        if not r: print('UWAGA: nie ma w terminarzu', g); continue
        od = {x['name']: x['price'] for x in m.get('events/%s' % e['eventId'])['data'][0]['odds'] if x['marketName'] == 'Zwycięzca (z dogrywką)' and x.get('status') == 'active'}
        if set(od) != {'1', '2'}: continue
        o = [od['1'], od['2']]; q = m.bez_marzy(o); i = 0 if o[0] < o[1] else 1; el = 1 / (1 + 10 ** (-(E.get(h, 1505) - E.get(a, 1505) + (48 if r['location'] == 'Home' else 0)) / 400)); el = el if i == 0 else 1 - el
        qb = any(z['status'] in ('Questionable', 'Doubtful') and (z['athlete'].get('position') or {}).get('abbreviation') == 'QB' for z in INJ.get(g[i], []))
        ok = q[i] >= MIN_P and el >= MIN_E and o[i] >= MIN_K and not (r['game_type'] == 'REG' and r['week'] == '18') and not qb
        print('%s %s %s – %s: %s kurs %.2f, szansa %.0f%%, Elo %.0f%%%s' % ('TYP  ' if ok else 'pomijam', t.strftime('%d.%m %H:%M'), *g, g[i], o[i], 100 * q[i], 100 * el, ' (niepewny rozgrywający)' if qb else ''))
        tx, br = opis(R, INJ, r, DR[g[i]], DR[g[1 - i]], q[i], el, now)
        if e['eventId'] in N:
            if t > now: N[e['eventId']].update(tx=tx, br=br, inj=now.strftime('%d.%m, %H:%M'))  # kurs i typ zostają, odświeżamy tylko opis i kontuzje
        elif ok: S['typy'].append({'id': e['eventId'], 'start': t.isoformat(), 'h': g[0], 'a': g[1], 'typ': g[i], 'o': o[i], 'p': round(q[i], 3), 'elo': round(el, 3), 'kol': r['week'] if r['game_type'] == 'REG' else r['game_type'], 'tx': tx, 'br': br, 'inj': now.strftime('%d.%m, %H:%M'), 'kiedy': now.strftime('%d.%m, %H:%M'), 'r': None})
    W = [b for b in S['typy'] if b['r'] is None and datetime.fromisoformat(b['start']) > now]; uz = {i for k in S['kupony'] for i in k['ids']}
    best = None
    for n in (2, 3):
        for c in itertools.combinations([b for b in W if b['id'] not in uz], n):
            o, p = math.prod(b['o'] for b in c), math.prod(b['p'] for b in c)
            if 1.9 <= o <= 2.4 and (not best or p > best[1]): best = (o, p, c)
    if best and not any(datetime.fromisoformat(b['start']) > now for k in S['kupony'] for b in S['typy'] if b['id'] in k['ids']):
        S['kupony'].append({'ids': [b['id'] for b in best[2]], 'o': round(best[0], 2), 'p': round(best[1], 3), 'kiedy': now.strftime('%d.%m, %H:%M')}); print('KUPON kurs %.2f szansa %.0f%%: %s' % (best[0], best[1] * 100, ', '.join(b['typ'] for b in best[2])))
    json.dump(S, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        f = os.path.join(HERE, '..', 'tenis', 'typy.json'); TE = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []
        w = json.dumps({'kiedy': now.strftime('%d.%m, %H:%M'), 'nfl': S['typy'], 'kup': S['kupony'], 'ten': TE}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        s = open(sys.argv[1], encoding='utf-8').read(); x = RX.search(s); open(sys.argv[1], 'w', encoding='utf-8').write(s[:x.start()] + '/*SPO*/const SPO=' + w + ';/*SPOEND*/' + s[x.end():])
    Z = [b for b in S['typy'] if b['r'] in (0, 1)]; print('NFL: typów %d, rozliczone %d, weszło %d%s' % (len(S['typy']), len(Z), sum(b['r'] for b in Z), ', z 100 zł wraca %.0f zł' % (100 * sum(b['r'] * b['o'] for b in Z) / len(Z)) if Z else ''))


if __name__ == '__main__': main()
