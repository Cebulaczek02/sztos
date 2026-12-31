#!/usr/bin/env python3
"""Sztos: hokej NHL (próba, tylko na pełny kod, poza wirtualnym balansem).

  python3 -I nhl.py          # przy każdej aktualizacji, przed nfl.py (to nfl.py wpisuje blok /*SPO*/ do aplikacji)
  python3 -I nhl.py --test   # sprawdzian na dawnych meczach

Analiza: siła drużyn z wyników (Elo), bramkarze, własne lodowisko i mecz dzień po dniu, połączone z kursem bez marży. Wagi dopasowane do dawnych meczów.
Typ: zwycięzca z dogrywką i karnymi, gdy szansa z analizy razy kurs daje co najmniej 0,99. Wybieramy drużynę bez patrzenia, kto jest faworytem. Tylko mecze z najbliższych 30 godzin, bo wtedy wiadomo, kto stanie w bramce.
Test (28.12.2026, 6209 meczów z lat 2022-2026, wagi tylko z wcześniejszych sezonów, marża jak u Superbetu 5,6%): 2676 typów, weszło 58,1%, z 100 zł wracało 99,7 zł (±1,7).
Ten sam test bez naszej analizy, na samym kursie: 95 zł. Sama analiza bez kursu: 91-96 zł. Czyli najlepsze jest połączenie, ale to nadal wyjście na zero, a nie zysk.
Analiza jest trochę zbyt pewna siebie (59,8% zamiast 58,1%), dlatego pokazywana szansa to średnia z niej i z kursu.
Test używał kursów i bramkarzy tuż sprzed meczu, a my bierzemy kurs wcześniej, więc na żywo może być gorzej.
Dane: ../nhl/mecze.json (ESPN, uzupełniane samo), typy i kupony: ../nhl/typy.json. Zapisane typy się nie zmieniają.
"""
import gzip, importlib.util, itertools, json, math, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KUPONY = False  # od 29.12.2026 kupony dnia układa sporty.py; stare zostają w historii
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'nhl'); PL = ZoneInfo('Europe/Warsaw'); PROG = .99
lg = lambda p: math.log(p / (1 - p)); sg = lambda z: 1 / (1 + math.exp(-z)); dec = lambda x: 1 + x / 100 if x > 0 else 1 - 100 / x; czas = lambda d: datetime.fromisoformat(d.replace('Z', '+00:00'))


def get(x):
    for k in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(x, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'}), timeout=30).read()
            return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
        except (OSError, ValueError):
            if k == 3: raise
            time.sleep(1 + k)


def wiersz(e):
    c = e['competitions'][0]; t = {x['homeAway']: x for x in c['competitors']}
    go = lambda x: next(((p.get('athlete') or {}).get('displayName') for p in x.get('probables', []) if p['name'] == 'probableStartingGoalie'), None)
    return [e['id'], e['date'], e['season']['year'], t['home']['team']['displayName'], t['away']['team']['displayName'], int(t['home'].get('score') or 0), int(t['away'].get('score') or 0), e['status'].get('period'), bool(c.get('neutralSite')), go(t['home']), go(t['away'])]


def kursy_espn(r):
    o = get('https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/%s/competitions/%s/odds' % (r[0], r[0]))
    return r + [[[i['provider']['name'], (i.get('homeTeamOdds') or {}).get('moneyLine'), (i.get('awayTeamOdds') or {}).get('moneyLine'), i.get('overUnder')] for i in o.get('items', []) if 'ive' not in i['provider']['name']]]


class Analiza:
    def __init__(s): s.E, s.G, s.L, s.sez, s.W = {}, {}, {}, None, []
    def cechy(s, r):
        f = lambda q: (lambda z: z[0] / (z[1] + 25))(s.G.get(q, [0, 0])) if q else 0
        b2b = lambda t: 1 if t in s.L and (czas(r[1]) - s.L[t]).total_seconds() < 30 * 3600 else 0
        return [0 if r[8] else 1, s.E.get(r[3], 0) - s.E.get(r[4], 0), f(r[9]) - f(r[10]), b2b(r[4]) - b2b(r[3])]
    def ucz(s, r):
        if r[2] != s.sez: s.E = {k: v * .6 for k, v in s.E.items()}; s.sez = r[2]; s.L = {}
        x = s.cechy(r); m = r[5] - r[6]; P = sorted(p for p in ((dec(o[1]), dec(o[2])) for o in r[11] if o[1] and o[2]) if 1.01 < 1 / p[0] + 1 / p[1] < 1.09)
        if P: o = P[len(P) // 2]; s.W.append((r[2], x + [lg((1 / o[0]) / (1 / o[0] + 1 / o[1]))], m > 0))
        e = max(-3, min(3, m if r[7] and r[7] <= 3 else .4 if m > 0 else -.4)) - x[1] - .2; h, a = r[3], r[4]
        s.E[h] = s.E.get(h, 0) + .03 * e; s.E[a] = s.E.get(a, 0) - .03 * e; s.L[h] = s.L[a] = czas(r[1])
        for q, k in ((r[9], 1), (r[10], -1)):
            if q: z = s.G.setdefault(q, [0, 0]); z[0] = z[0] * .985 + k * e / 2; z[1] = z[1] * .985 + 1


def wagi(T):
    n = len(T[0][1]); w = [0] * n
    for _ in range(12):
        H = [[1e-3 * (i == j) for j in range(n)] for i in range(n)]; g = [0] * n
        for _, x, y in T:
            p = sg(sum(a * b for a, b in zip(w, x)))
            for i in range(n):
                g[i] += (y - p) * x[i]
                for j in range(n): H[i][j] += p * (1 - p) * x[i] * x[j]
        M = [H[i] + [g[i]] for i in range(n)]
        for i in range(n):
            for k in range(n):
                if k != i: f = M[k][i] / M[i][i]; M[k] = [u - f * v for u, v in zip(M[k], M[i])]
        w = [w[i] + M[i][n] / M[i][i] for i in range(n)]
    return w


def test(R):
    A = Analiza(); [A.ucz(r) for r in R]; B = []
    for y in sorted({x[0] for x in A.W})[1:]:
        w = wagi([x for x in A.W if x[0] < y])
        for _, x, v in (x for x in A.W if x[0] == y):
            p, q = sg(sum(a * b for a, b in zip(w, x))), sg(x[-1]); B += [(P, Q, 1 / Q / 1.056, W) for P, Q, W in ((p, q, v), (1 - p, 1 - q, not v)) if P / Q / 1.056 >= PROG]
    n = len(B); v = [o * w for _, _, o, w in B]; s = sum(v) / n
    print('typów %d, analiza %.1f%%, kursy %.1f%%, weszło %.1f%%, z 100 zł wraca %.1f (±%.1f)' % (n, *(100 * sum(b[i] for b in B) / n for i in (0, 1, 3)), 100 * s, 100 * (sum((x - s) ** 2 for x in v) / n / n) ** .5))


def main():
    f, ft = os.path.join(D, 'mecze.json'), os.path.join(D, 'typy.json'); R = sorted(json.load(open(f, encoding='utf-8')), key=lambda r: r[1])
    if '--test' in sys.argv: return test(R)
    now = datetime.now(PL); sp = importlib.util.spec_from_file_location('sb', os.path.join(HERE, 'sb_tasiemki.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    S = json.load(open(ft, encoding='utf-8')) if os.path.exists(ft) else {'typy': [], 'kupony': []}
    mies = sorted({(datetime.fromisoformat(R[-1][1][:10]) - timedelta(days=2)).strftime('%Y%m'), now.strftime('%Y%m'), (now + timedelta(days=2)).strftime('%Y%m')})
    EV = {e['id']: e for k in mies for e in get('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?limit=900&dates=' + k)['events']}; ma = {r[0] for r in R}
    N = [wiersz(e) for e in EV.values() if e['id'] not in ma and e['status']['type'].get('completed') and e['season']['type'] in (2, 3)]
    with ThreadPoolExecutor(8) as ex: R = sorted(R + list(ex.map(kursy_espn, N)), key=lambda r: r[1])
    json.dump(R, open(f, 'w', encoding='utf-8'))
    for b in S['typy']:
        e = EV.get(b['espn'])
        if b['r'] is None and e and e['status']['type'].get('completed'):
            r = wiersz(e); b['r'] = int((r[5] > r[6]) == (b['typ'] == b['h'])); b['wynik'] = '%d:%d%s' % (r[5], r[6], ' po dogrywce' if r[7] == 4 else ' po karnych' if (r[7] or 0) > 4 else '')
    A = Analiza(); [A.ucz(r) for r in R]; W = wagi(A.W); DR = {r[3] for r in R if r[2] == R[-1][2]}
    znajdz = lambda x: next(iter([d for d in DR if d == x] or [d for d in DR if x.lower() in d.lower() or d.lower() in x.lower()] or [None]))
    u = now.astimezone(ZoneInfo('UTC')); fm = '%Y-%m-%d+%H:%M:%S'; T = {t['id']: t['localNames'].get('pl-PL') or '' for t in m.get('struct')['data']['tournaments']}; ID = {b['id'] for b in S['typy']}
    for e in sorted(m.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime(fm), (u + timedelta(hours=30)).strftime(fm)))['data'], key=lambda e: e['matchDate']):
        g = [znajdz(x.strip()) for x in e['matchName'].split('·')]
        if e['sportId'] != 3 or not T.get(str(e['tournamentId']), '').endswith('NHL') or e['eventId'] in ID: continue
        t = m.pl_time(e['matchDate']).replace(tzinfo=PL); z = next((x for x in EV.values() if None not in g and wiersz(x)[3:5] == g and abs(czas(x['date']) - t) < timedelta(hours=4)), None)
        if not z: print('UWAGA: nie ma w terminarzu', e['matchName']); continue
        od = {x['name']: x['price'] for x in m.get('events/%s' % e['eventId'])['data'][0]['odds'] if x['marketName'] == 'Zwycięzca (z dogrywką i rzutami karnymi)' and x.get('status') == 'active'}
        if set(od) != {'1', '2'}: continue
        r = wiersz(z); o = [od['1'], od['2']]; q = (1 / o[0]) / (1 / o[0] + 1 / o[1]); x = A.cechy(r); p = sg(sum(a * b for a, b in zip(W, x + [lg(q)]))); P = [(p, q), (1 - p, 1 - q)]; i = max((0, 1), key=lambda k: P[k][0] * o[k]); ok = P[i][0] * o[i] >= PROG
        print('%s %s %s – %s: %s, analiza %.0f%%, bukmacher %.0f%%, kurs %.2f, wartość %.3f' % ('TYP  ' if ok else 'pomijam', t.strftime('%d.%m %H:%M'), *g, g[i], 100 * P[i][0], 100 * P[i][1], o[i], P[i][0] * o[i]))
        if not ok: continue
        tx = []
        for k in (i, 1 - i):
            G = [y for y in R if g[k] in y[3:5] and y[2] == r[2]]; w = lambda y: (y[5] > y[6]) == (y[3] == g[k]); gz = [(y[5], y[6]) if y[3] == g[k] else (y[6], y[5]) for y in G]; n = max(1, len(G))
            tx.append('%s: %d wygr., %d przegr., z ostatnich 10 meczów wygrane %d. Średnio strzela %s gola, traci %s.' % (g[k], sum(map(w, G)), len(G) - sum(map(w, G)), sum(map(w, G[-10:])), *(('%.1f' % (sum(a[j] for a in gz) / n)).replace('.', ',') for j in (0, 1))))
        if r[9] and r[10]: tx.append('Bramkarze według zapowiedzi: %s (%s) i %s (%s).' % (r[9], g[0], r[10], g[1]))
        if x[3]: tx.append('%s grają dzień po dniu, a rywale odpoczywali.' % g[1 if x[3] > 0 else 0])
        tx.append('%s to nasz wybór: analiza daje im %d%%, a bukmacher %d%%.' % (g[i], round(100 * P[i][0]), round(100 * P[i][1])) + (' Częściej przegrają, niż wygrają, ale kurs %s jest wyższy, niż powinien być według analizy.' % ('%.2f' % o[i]).replace('.', ',') if P[i][0] < .5 else ''))
        S['typy'].append({'id': e['eventId'], 'espn': r[0], 'start': t.isoformat(), 'h': g[0], 'a': g[1], 'typ': g[i], 'o': o[i], 'p': round((P[i][0] + P[i][1]) / 2, 3), 'q': round(P[i][1], 3), 'elo': round(P[i][0], 3), 'tx': tx, 'br': [], 'kiedy': now.strftime('%d.%m, %H:%M'), 'r': None})
    uz = {i for k in S['kupony'] for i in k['ids']}; C = [b for b in S['typy'] if b['r'] is None and datetime.fromisoformat(b['start']) > now and b['id'] not in uz]; best = None
    for n in (2, 3):
        for c in itertools.combinations(C, n):
            o, p, v = math.prod(b['o'] for b in c), math.prod(b['p'] for b in c), math.prod(b['elo'] * b['o'] for b in c)
            if 1.9 <= o <= 4 and (not best or v > best[2]): best = (o, p, v, c)
    if KUPONY and best and not any(datetime.fromisoformat(b['start']) > now for k in S['kupony'] for b in S['typy'] if b['id'] in k['ids']):
        S['kupony'].append({'ids': [b['id'] for b in best[3]], 'o': round(best[0], 2), 'p': round(best[1], 3), 'kiedy': now.strftime('%d.%m, %H:%M')}); print('KUPON NHL kurs %.2f szansa %.0f%%: %s' % (best[0], 100 * best[1], ', '.join(b['typ'] for b in best[3])))
    json.dump(S, open(ft, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); od = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''; Z = [b for b in S['typy'] if b['r'] in (0, 1) and b['start'][:10] >= od]   # od 2.01.2027 statystyki od zera
    print('NHL: typów %d, rozliczone %d, weszło %d%s' % (len(S['typy']), len(Z), sum(b['r'] for b in Z), ', z 100 zł wraca %.0f zł' % (100 * sum(b['r'] * b['o'] for b in Z) / len(Z)) if Z else ''))


if __name__ == '__main__': main()
