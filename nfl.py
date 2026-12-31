#!/usr/bin/env python3
"""Sztos: zakładka „NFL i tenis” (od 28.12.2026, polecenie właściciela: wybrać sport najłatwiejszy do przewidywania i dodać).

  python3 -I nfl.py ../index.html   # po tenis.py: rozlicz, dodaj typy i kupon tygodnia, wpisz blok /*SPO*/ do aplikacji
  python3 -I nfl.py --test          # sprawdzian zasady na meczach od 2006 r.

Dlaczego NFL: 28.12.2026 na wyraźnych faworytach Superbet zostawiał tu ok. 96,7 zł ze 100 (tenis 96,4, NBA 96,1, piłka 95,9, siatkówka 95,2), a dane z 5534 meczów są za darmo (nflverse).
Zasada (właściciel, 28.12.2026: „stawiamy na nasze analizy, nie na faworytów”): drużynę wybiera nasza analiza, bez patrzenia, kto jest faworytem bukmachera.
Analiza: siła drużyny z wyników (Elo, przewaga boiska), forma rozgrywającego i odpoczynek; wagi dopasowane do wszystkich dawnych meczów.
Typ: analiza daje drużynie co najmniej 65%, albo co najmniej 55% i 6 pkt proc. więcej niż kurs bez marży. Bez ostatniej kolejki sezonu zasadniczego (18) i bez meczów, w których rozgrywający wybranej drużyny jest niepewny.
Test (--test) na meczach od 2012 r., wagi tylko z wcześniejszych sezonów: 1743 typy, weszło 67%, z 100 zł wracało 97,5 zł (±1,7); typy, przy których bukmacher stawiał na rywala: 204, weszło 47%, wracało 104 zł (±8, za mało, żeby mówić o zysku). Marża rynku 2,8%, u Superbetu ok. 5,5%, więc trzeba liczyć o 1-2 zł mniej.
Sama analiza jest zbyt pewna siebie (błąd 0,625, kursy 0,612), dlatego pokazywana szansa to 80% kursu i 20% analizy; na dawnych typach zgadzała się z wynikami.
Kupon tygodnia: 2-3 typy, kurs 1,90-3,00, najwyższa szansa razy kurs. Typy i kupon po zapisaniu się nie zmieniają. Nie wchodzą do wirtualnego balansu.
Rozgrywający: ostatni zdrowy z danych nflverse, a gdy wiadomości mówią co innego, wpis `qb` w ../sporty-notatki.json (nflverse potrafi pokazywać nie tego, co ESPN: sprawdzać przy każdej aktualizacji). Od 30.12.2026 nowy rozgrywający startuje od -2 pkt.
Typy są w ../nfl/typy.json (poza repozytorium), wyniki z ESPN.
"""
import csv, importlib.util, io, itertools, json, math, os, re, sys, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KUPONY = False  # od 29.12.2026 kupony dnia układa sporty.py; stare zostają w historii
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'nfl'); PLIK = os.path.join(D, 'typy.json')
PL, NY = ZoneInfo('Europe/Warsaw'), ZoneInfo('America/New_York')
MIN_P, MIN_R, MIN_A, MIN_K = .55, .06, .65, 1.15
wybor = lambda e, q, o: o >= MIN_K and (e >= MIN_A or e >= MIN_P and e - q >= MIN_R)
szansa = lambda e, q: .8 * q + .2 * e  # kursy są dokładniejsze od analizy, więc ważą więcej; na dawnych typach ta liczba zgadza się z wynikami
RX = re.compile(r'/\*SPO\*/const SPO=(.*?);/\*SPOEND\*/', re.S)
DR = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX', 'Kansas City Chiefs': 'KC', 'Los Angeles Rams': 'LA', 'Los Angeles Chargers': 'LAC', 'Las Vegas Raiders': 'LV', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
POZ = {'QB': 'rozgrywający', 'RB': 'biegacz', 'WR': 'skrzydłowy', 'TE': 'tight end', 'OT': 'linia ataku', 'G': 'linia ataku', 'C': 'linia ataku', 'DE': 'linia obrony', 'DT': 'linia obrony', 'LB': 'obrona', 'CB': 'obrona', 'S': 'obrona'}
WAGA = ['QB', 'WR', 'OT', 'RB', 'TE', 'CB', 'DE', 'LB', 'S', 'DT', 'G', 'C']
pl = lambda x, n=1: ('%.*f' % (n, x)).replace('.', ',')


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()


def mecze(): return sorted(csv.DictReader(io.StringIO(get('https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv').decode())), key=lambda r: (r['gameday'], r['gametime']))


def wagi(T):
    """Najmniejsze kwadraty: różnica punktów z trzech liczb (siła, rozgrywający, odpoczynek)"""
    M = [[sum(x[i] * x[j] for x, _ in T) for j in range(3)] + [sum(x[i] * m for x, m in T)] for i in range(3)]
    for i in range(3):
        for k in range(3):
            if k != i: f = M[k][i] / M[i][i]; M[k] = [u - f * v for u, v in zip(M[k], M[i])]
    return [M[i][3] / M[i][i] for i in range(3)]


class Analiza:
    def __init__(s): s.E, s.Q, s.sez, s.T, s.ost, s.im = {}, {}, None, [], {}, {}
    def cechy(s, r, qh=None, qa=None):
        f = lambda q: (lambda z: (z[0] - 16) / (z[1] + 8))(s.Q.get(q, [0, 0]))  # nowy rozgrywający startuje od -2 pkt: debiutanci grali średnio o 2,6 pkt gorzej, niż liczyła analiza (219 meczów od 2006)
        return [(s.E.get(r['home_team'], 1505) - s.E.get(r['away_team'], 1505) + (48 if r['location'] == 'Home' else 0)) / 25, f(qh or r['home_qb_id']) - f(qa or r['away_qb_id']), (int(r['home_rest'] or 7) - int(r['away_rest'] or 7)) / 7]
    def ucz(s, r):
        if r['season'] != s.sez: s.E = {k: 1505 + (v - 1505) * .67 for k, v in s.E.items()}; s.sez = r['season']; s.ost = {}
        if not r['result']: return
        h, a = r['home_team'], r['away_team']; x = s.cechy(r); m = float(r['result']); b = x[0] * 25; p = 1 / (1 + 10 ** (-b / 400)); w = 1 if m > 0 else 0 if m < 0 else .5
        if r['season'] >= '2006': s.T.append((x, m))
        k = 20 * math.log(abs(m) + 1) * 2.2 / ((b if w else -b) * .001 + 2.2) * (w - p); s.E[h] = s.E.get(h, 1505) + k; s.E[a] = s.E.get(a, 1505) - k
        for q, z, t, n in ((r['home_qb_id'], 1, h, r['home_qb_name']), (r['away_qb_id'], -1, a, r['away_qb_name'])):
            v = s.Q.setdefault(q, [0, 0]); v[0] = v[0] * .97 + z * (m - x[0]) / 2; v[1] = v[1] * .97 + 1; s.ost.setdefault(t, []).append((q, n)); s.im[n] = q
    def szansa(s, x, W): return .5 * (1 + math.erf(sum(u * v for u, v in zip(W, x)) / 13 / 2 ** .5))


def rozgr(A, t, n, INJ, NOT):
    """Kto zacznie na rozegraniu: potwierdzony w wiadomościach (`qb` w ../sporty-notatki.json), a bez wpisu ostatni zdrowy"""
    q = NOT.get(n, {}).get('qb')
    if q:
        if q not in A.im: print('  bez historii w lidze, liczony jak debiutant:', q)
        return A.im.get(q, '?'), q
    zl = {z['athlete']['displayName'] for z in INJ.get(n, []) if z['status'] in ('Out', 'Injured Reserve')}
    return next((x for x in reversed(A.ost.get(t, [])) if x[1] not in zl), ('?', '?'))


def test():
    R = mecze(); A = Analiza(); sb = modul('sb_tasiemki'); dec = lambda x: 1 + float(x) / 100 if float(x) > 0 else 1 - 100 / float(x); Q, W, sez = {}, None, None
    for r in R:
        if r['season'] != sez: sez = r['season']; W = wagi(A.T) if sez >= '2012' else None
        if W and r['home_moneyline'] and r['away_moneyline'] and r['result'] and not (r['game_type'] == 'REG' and r['week'] == ('18' if sez >= '2021' else '17')):
            if A.sez != sez: A.E = {k: 1505 + (v - 1505) * .67 for k, v in A.E.items()}; A.sez = sez
            o = [dec(r['home_moneyline']), dec(r['away_moneyline'])]; q = sb.bez_marzy(o); e = A.szansa(A.cechy(r), W)
            for i, e, m in ((0, e, float(r['result'])), (1, 1 - e, -float(r['result']))):
                if wybor(e, q[i], o[i]):
                    for k in ('2012-2018' if sez < '2019' else '2019-', 'razem', 'razem, bukmacher widzi odwrotnie' if q[i] < .5 else 'razem, zgodnie z bukmacherem'): Q.setdefault(k, []).append((q[i], e, o[i], m, szansa(e, q[i])))
        A.ucz(r)
    for k, q in sorted(Q.items()):
        z = [x[2] * (x[3] > 0) + (x[3] == 0) for x in q]; n = len(z); v = sum(z) / n; f = lambda i: 100 * sum(x[i] for x in q) / n; print('%-34s typów %d, kursy dawały %.1f%%, analiza %.1f%%, szansa %.1f%%, weszło %.1f%%, z 100 zł wraca %.1f (±%.1f)' % (k, n, f(0), f(1), f(4), 100 * sum(x[3] > 0 for x in q) / n, 100 * v, 100 * (sum((y - v) ** 2 for y in z) / n / n) ** .5))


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
    T.append('%s to nasz wybór: analiza (wyniki, boisko, forma rozgrywającego, odpoczynek) daje jej %d%%, a bukmacher %d%%.' % (A[f], round(e * 100), round(p * 100)))
    return T, B


def wszystkie():
    """Mecze i kupony dnia z sporty.py: bez pól potrzebnych tylko do liczenia; rynki tylko te najciekawsze"""
    f = os.path.join(HERE, '..', 'sporty.json')
    if not os.path.exists(f): return {'m': [], 'k': [], 'l': {}}
    S = json.load(open(f, encoding='utf-8')); lo = json.load(open(os.path.join(HERE, '..', 'sporty-loga.json'), encoding='utf-8')); M = []
    for m in S['m']:
        K = [x for x in m['mk'] if x[2] >= .5]
        M.append({k: v for k, v in dict(m, mk=sorted(K, key=lambda x: -x[1] * x[2])[:8]).items() if k not in ('D', 'W', 'nie')})
    n = {x for m in M for x in (m['h'], m['a'])}; return {'m': M, 'k': S['k'], 'l': {k: v for k, v in lo.items() if k in n}, 'kiedy': S['kiedy']}


def main():
    if '--test' in sys.argv: return test()
    now = datetime.now(PL); os.makedirs(D, exist_ok=True); S = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else {'typy': [], 'kupony': []}
    wyniki(S['typy'], now); R = mecze(); AN = Analiza(); [AN.ucz(r) for r in R]; W0 = wagi(AN.T); m = modul('sb_tasiemki'); st = m.get('struct')['data']; T = {t['id']: t['localNames'].get('pl-PL') or '' for t in st['tournaments']}
    INJ = {t['displayName']: t['injuries'] for t in json.loads(get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries'))['injuries']}
    u = now.astimezone(ZoneInfo('UTC')); L = m.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime('%Y-%m-%d+%H:%M:%S'), (u + timedelta(days=7)).strftime('%Y-%m-%d+%H:%M:%S')))['data']
    N = {b['id']: b for b in S['typy']}; f = os.path.join(HERE, '..', 'sporty-notatki.json'); NOT = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
    for e in sorted(L, key=lambda e: e['matchDate']):
        g = [x.strip() for x in e['matchName'].split('·')]
        if e['sportId'] != 12 or not T.get(str(e['tournamentId']), '').endswith('NFL') or len(g) != 2: continue
        if any(x not in DR for x in g): print('UWAGA: nieznana drużyna', g); continue
        t = m.pl_time(e['matchDate']).replace(tzinfo=PL); h, a = DR[g[0]], DR[g[1]]
        r = next((r for r in R if (r['home_team'], r['away_team']) == (h, a) and abs(datetime.fromisoformat(r['gameday']) - t.replace(tzinfo=None)) < timedelta(days=2)), None)
        if not r: print('UWAGA: nie ma w terminarzu', g); continue
        od = {x['name']: x['price'] for x in m.get('events/%s' % e['eventId'])['data'][0]['odds'] if x['marketName'] == 'Zwycięzca (z dogrywką)' and x.get('status') == 'active'}
        if set(od) != {'1', '2'}: continue
        qh, qa = rozgr(AN, h, g[0], INJ, NOT), rozgr(AN, a, g[1], INJ, NOT); o = [od['1'], od['2']]; q = m.bez_marzy(o); e1 = AN.szansa(AN.cechy(r, qh[0], qa[0]), W0); i = 0 if e1 >= .5 else 1; el = max(e1, 1 - e1)
        qb = not NOT.get(g[i], {}).get('qb') and any(z['status'] in ('Questionable', 'Doubtful') and z['athlete']['displayName'] == (qh, qa)[i][1] for z in INJ.get(g[i], []))
        ok = wybor(el, q[i], o[i]) and not (r['game_type'] == 'REG' and r['week'] == '18') and not qb
        print('%s %s %s (%s) – %s (%s): analiza wskazuje %s %.0f%%, bukmacher daje %.0f%%, kurs %.2f%s' % ('TYP  ' if ok else 'pomijam', t.strftime('%d.%m %H:%M'), g[0], qh[1], g[1], qa[1], g[i], 100 * el, 100 * q[i], o[i], ' (niepewny rozgrywający)' if qb else ''))
        tx, br = opis(R, INJ, r, DR[g[i]], DR[g[1 - i]], q[i], el, now)
        if e['eventId'] in N:
            if t > now: N[e['eventId']].update(tx=tx, br=br, inj=now.strftime('%d.%m, %H:%M'))  # kurs i typ zostają, odświeżamy tylko opis i kontuzje
        elif ok: S['typy'].append({'id': e['eventId'], 'start': t.isoformat(), 'h': g[0], 'a': g[1], 'typ': g[i], 'o': o[i], 'p': round(szansa(el, q[i]), 3), 'q': round(q[i], 3), 'elo': round(el, 3), 'kol': r['week'] if r['game_type'] == 'REG' else r['game_type'], 'tx': tx, 'br': br, 'inj': now.strftime('%d.%m, %H:%M'), 'kiedy': now.strftime('%d.%m, %H:%M'), 'r': None})
    W = [b for b in S['typy'] if b['r'] is None and datetime.fromisoformat(b['start']) > now]; uz = {i for k in S['kupony'] for i in k['ids']}
    best = None
    for n in (2, 3):
        for c in itertools.combinations([b for b in W if b['id'] not in uz], n):
            o, p = math.prod(b['o'] for b in c), math.prod(b['p'] for b in c)
            if 1.9 <= o <= 3 and (not best or o * p > best[0] * best[1]): best = (o, p, c)
    if KUPONY and best and not any(datetime.fromisoformat(b['start']) > now for k in S['kupony'] for b in S['typy'] if b['id'] in k['ids']):
        S['kupony'].append({'ids': [b['id'] for b in best[2]], 'o': round(best[0], 2), 'p': round(best[1], 3), 'kiedy': now.strftime('%d.%m, %H:%M')}); print('KUPON kurs %.2f szansa %.0f%%: %s' % (best[0], best[1] * 100, ', '.join(b['typ'] for b in best[2])))
    json.dump(S, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        f = os.path.join(HERE, '..', 'tenis', 'typy.json'); TE = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []
        f = os.path.join(HERE, '..', 'nhl', 'typy.json'); H = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {'typy': [], 'kupony': []}
        w = json.dumps({'kiedy': now.strftime('%d.%m, %H:%M'), 'nfl': S['typy'], 'kup': S['kupony'], 'ten': TE, 'nhl': H['typy'], 'kuph': H['kupony'], 'x': wszystkie()}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        s = open(sys.argv[1], encoding='utf-8').read(); x = RX.search(s); open(sys.argv[1], 'w', encoding='utf-8').write(s[:x.start()] + '/*SPO*/const SPO=' + w + ';/*SPOEND*/' + s[x.end():])
    od = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''; Z = [b for b in S['typy'] if b['r'] in (0, 1) and b['start'][:10] >= od]; print('NFL: typów %d, rozliczone %d, weszło %d%s' % (len(S['typy']), len(Z), sum(b['r'] for b in Z), ', z 100 zł wraca %.0f zł' % (100 * sum(b['r'] * b['o'] for b in Z) / len(Z)) if Z else ''))


if __name__ == '__main__': main()
