#!/usr/bin/env python3
"""Sztos: tryb OFF przełącznika (tylko pełny kod). Analizy i kupony w całości własną metodą, z osobną historią i osobnym wirtualnym balansem (start 919,36 zł (tyle co Ja 28.12, na życzenie użytkownika; wcześniej 1000 zł)).

  python3 -I wlasne.py ../index.html   # przy każdej aktualizacji, po sb_tasiemki.py, saldo.py; przed kursy.py

Tryb ON to dotychczasowe analizy i kupony (blok /*BET*/), tego skryptu nie dotyczą. Tu wszystko trafia do bloku /*WLA*/ wewnątrz części /*ADM*/:
A = analizy (zamrożone, gdy mecz się zacznie), B = kupony dnia (zamrożone w chwili ułożenia, jak w saldo.py).

Metoda (od 28.12.2026, wieczór: użytkownik dał wolną rękę, „decydujesz ty”): najdokładniejsza znana szansa, a potem ostry wybór:
- wygrana i gole: szansa z kursów bez marży, bo w testach była dokładniejsza niż własna (7826 meczów); własna ocena jest hamulcem: gdy daje dużo więcej niż kurs (ponad 10%), typ odpada;
- rożne, celne i kartki drużyn: średnia naszej prognozy i kursu; odpada, gdy własna jest ponad 25% wyższa. Bez typów na zawodników;
- NBA: szansa z kursów Superbetu przesunięta o różnicę między linią DraftKings (ESPN) a linią Superbetu; hamulcem jest własna ocena z kontuzjami (braki.py);
- piłka (od 28.12): średnia szansa wielu bukmacherów (football-data) albo, gdy jej jeszcze nie ma, średnia Superbetu i DraftKings. Na 29 514 meczach taka szansa dobrze mówiła, ile wart jest kurs jednego bukmachera (wart 97-100 zł: wracało 98; ponad 100: 103, ale mało przypadków);
- więcej lig (LIGI2, blok WLA.X): tylko mecze, w których jest typ z szansą razy kurs od 1, najwyżej MAXX najlepszych na dzień. Wagi prognoz sprawdzone w 13 nowych ligach: wszędzie lepsze od średniej ligi. Wyniki tych meczów pobiera ten skrypt (WLA.F, po numerze meczu ESPN);
- sprawdzanie procentów (WLA.P, WLA.K): z każdego meczu zapisuje najlepszy typ każdego rodzaju z szansą sprzed poprawki. Gdy rodzaj ma 30 rozliczonych typów i wchodzi rzadziej, niż zakładałem, jego szanse maleją, ostrożnie przy małej próbie. Nigdy nie rosną;
- kontuzje w meczach z kuponów (../kursy/kontuzje-off.json, wpisywane po `--proba` i kontuzje.py): opis w analizie i odrzucone typy;
- czerwone kartki i zmiany przez kontuzję (WLA.Z) pokazują, dlaczego typ nie wszedł. Nie zmieniają statystyk: takie mecze liczą się normalnie;
- kupon dnia powstaje tylko wtedy, gdy szansa razy kurs daje co najmniej 1 (OFFMIN w aplikacji). Inaczej w tym dniu nie ma kuponu;
- kurs 2 (od 29.12, 22:30, polecenie użytkownika): łączny kurs co najmniej 2,10 (do 2,30, a gdy się nie da, do 2,50), jeden typ albo dwa z różnych meczów, szansa co najmniej 45%, tylko typy z szansą razy kurs od 1 (dayTwo w aplikacji). Gdy nic nie pasuje, kuponu nie ma;
- od 29.12, wieczór: rożne, celne, kartki i suma goli (także „obie strzelą”) odpadają, gdy ta linia weszła w tym sezonie w mniej niż połowie co najmniej 7 meczów (gospodarz u siebie, gość na wyjeździe). Zasada z listy 100 punktów, jeszcze niesprawdzona na historii. Od 22:45 przy typie na jedną drużynę liczy się też, na co pozwalał rywal;
- od 30.12, 23:30 (wniosek z celnych Arsenalu i Newcastle: daliśmy 61% i 51%, a podobne mecze 55% i 40%): prognoza rożnych i celnych to w 60% własna, a w 40% to, co było w podobnych meczach (`podobne`, test w opisie). Zastąpiło to zasadę z 29.12 (typ odpada, gdy szansa jest o ponad 5 pkt wyższa niż w podobnych meczach), która przy kartkach szkodziła;
- od 31.12, 16:30 (przegląd typów z 30.12): prognoza celnych i rożnych przestała zaniżać faworytów (WAGI w pilka.py), a przy celnych nasze zdanie waży 1/3, nie 1/2 (WCEL). Na 122 prawdziwych liniach z 10 meczów (29-30.12) Superbet mylił się tu mniej niż my
  (0,695 do 0,706 po poprawce); przy rożnych (255 linii) i kartkach (61) lepsi byliśmy my. Mała próba: wrócić do tego po ok. 100 rozliczonych typach na celne;
- od 31.12: ręczna zamiana kuponu też musi pilnować zasady „jeden mecz w jednym kuponie dnia”. Skrypt wypisuje UWAGA, gdy mecz się powtarza (30.12 wymieniony kurs 10 miał Villa – Liverpool, który był już w kursie 2);
- od 29.12, 23:55: w NBA szansa na wygraną idzie wprost z kursu DraftKings na zwycięzcę, a linie liczą się razem z ceną (wcześniej wygrana Hornets wychodziła na 53,5% zamiast ok. 52%);
- od 29.12, wieczór: w NBA odpada strona, której nasza ocena z kontuzjami daje ponad 12 pkt proc. mniej niż kursy;
- kupony krótkie (kurs 2 do 2 typów, 5 do 4, 10 do 5), z meczu najwyżej jeden typ, a mecz najwyżej w jednym kuponie dnia (dayOff i dayLegs w aplikacji). Skład wyjściowy nic istotnego nie dodaje (2015 meczów: celne ok. 3%, rożne 0).
"""
import contextlib, csv, glob, importlib.util, io, json, math, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import NormalDist
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PL = ZoneInfo('Europe/Warsaw'); RX = re.compile(r'/\*WLA\*/const WLA=(.*?);/\*WLAEND\*/', re.S); SR, SS = 14.1, 17.4
LIGI2 = {'E1': ('Championship', 'Anglia', 'eng.2'), 'E2': ('League One', 'Anglia', 'eng.3'), 'E3': ('League Two', 'Anglia', 'eng.4'), 'SC0': ('Premiership', 'Szkocja', 'sco.1'), 'P1': ('Primeira Liga', 'Portugalia', 'por.1'), 'SP2': ('LaLiga 2', 'Hiszpania', 'esp.2'), 'F2': ('Ligue 2', 'Francja', 'fra.2'),
         'I2': ('Serie B', 'Włochy', 'ita.2'), 'D2': ('2. Bundesliga', 'Niemcy', 'ger.2'), 'N1': ('Eredivisie', 'Holandia', 'ned.1'), 'B1': ('Pro League', 'Belgia', 'bel.1'), 'T1': ('Super Lig', 'Turcja', 'tur.1'), 'G1': ('Super League', 'Grecja', 'gre.1'),
         'E0': ('Premier League', 'Anglia', 'eng.1'), 'SP1': ('LaLiga', 'Hiszpania', 'esp.1'), 'I1': ('Serie A', 'Włochy', 'ita.1'), 'D1': ('Bundesliga', 'Niemcy', 'ger.1'), 'F1': ('Ligue 1', 'Francja', 'fra.1')}
MAXX, GODZIN, ESPN = 12, 54, 'https://site.api.espn.com/apis/site/v2/sports/soccer/'
phi = lambda x: .5 * (1 + math.erf(x / math.sqrt(2))); num = lambda x: float(x.replace(',', '.')); pl = lambda x, k=1: ('%.*f' % (k, x)).replace('.', ',')


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def cdn(k, L, f):
    """Szansa na najwyżej k zdarzeń przy średniej L i rozrzucie f (jak w aplikacji)"""
    r = L / (f - 1) if f > 1 else 0; t = f ** -r if f > 1 else math.exp(-L); s = 0
    for i in range(int(k) + 1): s += t; t *= (r + i) / (i + 1) * (1 - 1 / f) if f > 1 else L / (i + 1)
    return s


def szansa_f(t, h, a, W):
    """Własna szansa typu piłkarskiego; None, gdy go nie liczymy (zawodnicy)"""
    S = W['S']; I = range(10); su = lambda c: sum(S[i][j] for i in I for j in I if c(i, j)); w = W['w']
    if t == 'Wygrana ' + h: return w[0]
    if t == 'Wygrana ' + a: return w[2]
    if t == 'Remis': return w[1]
    if t == h + ' nie przegra (1X)': return w[0] + w[1]
    if t == a + ' nie przegra (X2)': return w[1] + w[2]
    if t == 'Ktoś wygra (12)': return w[0] + w[2]
    if t == 'Obie drużyny strzelą': return su(lambda i, j: i and j)
    if t in ('Nie obie strzelą', 'Nie obie drużyny strzelą'): return su(lambda i, j: not (i and j))
    m = re.match(r'(Powyżej|Poniżej) ([\d,]+) gola$', t)
    if m: x = num(m[2]); return su(lambda i, j: (i + j > x) == (m[1] == 'Powyżej'))
    for n, q in ((h, 0), (a, 1)):
        g = lambda c: su(lambda i, j: c((i, j)[q]))
        for k, c in ((' strzeli gola', lambda z: z > 0), (' strzeli 2+ gole', lambda z: z > 1), (' nie strzeli gola', lambda z: z == 0), (' strzeli najwyżej 1 gola', lambda z: z < 2)):
            if t == n + k: return g(c)
    m = re.match(r'(?:(.+): )?(powyżej|poniżej) ([\d,]+) (rzutów rożnych|kartek|celnych strzałów)$', t, re.I)
    if m:
        n = {'r': 'Rzuty rożne', 'k': 'Kartki', 'c': 'Strzały celne'}[m[4][0]]; v = W['st'][n]; d = .1 if n == 'Kartki' else 0  # model liczy żółte, zakład też czerwone
        L = v[0 if m[1] == h else 1] + d if m[1] else sum(v) + 2 * d; c = cdn(num(m[3]) - .5, L, 1 if n == 'Kartki' else 1.12 if n[0] == 'S' else 1.4 if m[1] else 1.17)
        return c if m[2].lower() == 'poniżej' else 1 - c


def szansa_b(t, h, a, rz, su):
    """rz: przewidywana przewaga gospodarzy, su: suma punktów"""
    m = re.match(r'(Powyżej|Poniżej) ([\d,]+) pkt w meczu$', t)
    if m: p = phi((su - num(m[2])) / SS); return p if m[1] == 'Powyżej' else 1 - p
    for n, q in ((h, rz), (a, -rz)):
        if t in ('Wygrana ' + n, 'Wygrana %s (z dogrywką)' % n): return phi(q / SR)
        m = re.match(re.escape(n) + r' wygra różnicą ponad ([\d,]+) pkt$', t)
        if m: return phi((q - num(m[1])) / SR)
        m = re.match(re.escape(n) + r' przegra najwyżej ([\d,]+) pkt albo wygra$', t)
        if m: return phi((q + num(m[1]) + .5) / SR)


def rynki(m, f, g=None):
    """[[rodzaj, [[typ, kurs, szansa], ...]], ...] z prawdziwych linii Superbetu; f: własna szansa, g: poprawka szansy z kursu"""
    out = []
    for n, O in m['lm']:
        L = []
        for t, o, p in O:
            q = f(t)
            if q is None or o < 1.05: continue
            st = re.search(r'rożnych|kartek|celnych', t)
            if q > p * (1.25 if st else 1.1): continue
            z = p + (q - p) * (WCEL if st[0] == 'celnych' else .5) if st else p + (g(t) if g else 0)
            if .2 <= z <= .96: L.append([t, o, round(z, 3)])
        if L: out.append([n, sorted(L, key=lambda x: -x[2])])
    return out


gx = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read() or b'{"events": []}')  # ESPN bywa, że zwraca pustą odpowiedź
dzies = lambda x: None if x in (None, 'OFF', '') else 2. if x == 'EVEN' else 1 + (float(x) / 100 if float(x) > 0 else 100 / -float(x))


def espn_f(kod, d):
    """Mecze piłkarskie ESPN z danego dnia: [(id, gosp., gość, start UTC, wiersz kursów DraftKings albo None)]"""
    out = []
    for e in gx('%s%s/scoreboard?dates=%s' % (ESPN, kod, d.replace('-', '')))['events']:
        c = e['competitions'][0]; T = {x['homeAway']: x['team']['displayName'] for x in c['competitors']}; r = None
        for o in c.get('odds') or []:
            try:
                m = [dzies(o['moneyline'][z]['close']['odds']) for z in ('home', 'draw', 'away')]; r = dict(zip(('AvgH', 'AvgD', 'AvgA'), m)) if None not in m else None; t = o.get('total') or {}
                if r and t['over']['close']['line'] == 'o2.5': r.update({'Avg>2.5': dzies(t['over']['close']['odds']), 'Avg<2.5': dzies(t['under']['close']['odds'])})
            except (KeyError, TypeError, ValueError): pass
        out.append((e['id'], T['home'], T['away'], e['date'][:16], r))
    return out


def razem(pi, A, B):
    """Średnia szans dwóch bukmacherów zapisana jak kursy bez marży"""
    if not A or not B: return A or B
    out = {}
    for K in (('AvgH', 'AvgD', 'AvgA'), ('Avg>2.5', 'Avg<2.5')):
        x, y = ([pi.f(r, k) for k in K] for r in (A, B))
        if None in x and None in y: continue
        q = [pi.bez_marzy(z) for z in (x, y) if None not in z]; out.update({k: len(q) / sum(z[i] for z in q) for i, k in enumerate(K)})
    return out


def oferta(sb, now):
    """Mecze piłkarskie z LIGI2 w najbliższych godzinach ze szczegółami: [(liga, dzień, godzina, gosp., gość, szczegóły)]"""
    st = sb.get('struct')['data']; C = {c['id']: c['localNames']['pl-PL'] for c in st['categories']}; T = {t['id']: t['localNames']['pl-PL'] for t in st['tournaments']}; u = now.astimezone(timezone.utc); f = '%Y-%m-%d+%H:%M:%S'; W = []
    for e in sb.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime(f), (u + timedelta(hours=GODZIN)).strftime(f)))['data']:
        kraj, tur = C.get(str(e['categoryId']), ''), T.get(str(e['tournamentId']), ''); tur = tur[len(kraj):].strip(' -') if tur.startswith(kraj) else tur
        k = next((k for k, v in LIGI2.items() if v[1] == kraj and v[0] == tur), None) if e['sportId'] == 5 else None
        if k and '·' in e['matchName']: W.append((k, e))
    with ThreadPoolExecutor(8) as ex: D = list(ex.map(lambda x: (sb.get('events/%s' % x[1]['eventId']) or {}).get('data', [None])[0], W))
    out = []
    for (k, e), d in zip(W, D):
        if d: t = sb.pl_time(e['matchDate']); out.append((k, t.strftime('%Y-%m-%d'), t.strftime('%H:%M'), *e['matchName'].split('·')[:2], d))
    return out


def kat(sp, t):
    if sp == 'b': return 'Koszykówka: suma punktów' if 'pkt w meczu' in t else 'Koszykówka: wynik'
    return next((n for z, n in (('rożn', 'Rzuty rożne'), ('celn', 'Celne strzały'), ('kart', 'Kartki')) if z in t), 'Gole' if re.search('gol|strzel', t) else 'Wynik meczu')


def sprawdz(W, S):
    """S: [[klucz, wszedł?], ...] z aplikacji -> poprawki szans W['K'] = {rodzaj: [typów, zakładane, weszło, mnożnik]}"""
    G = {}
    for k, h in S: W['P'][k][3] = h; G.setdefault(k.split('|')[3], []).append((W['P'][k][2], h))
    W['K'] = {}
    for n, L in sorted(G.items()):
        sp, sh = sum(p for p, _ in L), sum(h for _, h in L); var = sum(p * (1 - p) for p, _ in L) / sp ** 2
        c = 1 + min(0, (sh - sp) / sp * .0036 / (.0036 + var)) if len(L) >= 30 else 1; W['K'][n] = [len(L), round(sp, 1), sh, round(max(.85, c), 3)]
        print('  Sprawdzanie: %s, typów %d, powinno wejść %.1f, weszło %d, poprawka szans x%.3f' % (n, *W['K'][n]))


def trafnosc(kod, H, A, h, a, t, C={}):
    """Jak często linia rożnych, celnych albo kartek weszła w tym sezonie: [(trafione, mecze) gospodarza u siebie, (trafione, mecze) gościa na wyjeździe]; przy typie na jedną drużynę: jej mecze i to, na co pozwalał rywal"""
    m = re.match(r'(?:(.+): )?(powyżej|poniżej) ([\d,]+) (rzutów rożnych|kartek|celnych strzałów|gola)$', t, re.I)
    obie = {'Obie drużyny strzelą': 1, 'Nie obie strzelą': 0, 'Nie obie drużyny strzelą': 0}.get(t)
    if not m and obie is None: return []
    if kod not in C:
        try: C[kod] = list(csv.DictReader(open(os.path.join(HERE, '..', 'kursy', 'fd', 'mmz4281_2627_%s.csv' % kod), encoding='utf-8-sig', errors='replace')))
        except OSError: C[kod] = []
    if obie is not None:
        S = lambda n, kol: [min(int(r['FTHG']), int(r['FTAG'])) > 0 for r in C[kod] if r.get(kol) == n and (r.get('FTHG') or '').isdigit() and (r.get('FTAG') or '').isdigit()]
        return [(sum(v == bool(obie) for v in V), len(V)) for V in (S(H, 'HomeTeam'), S(A, 'AwayTeam'))]
    K = {'r': (('HC',), ('AC',)), 'c': (('HST',), ('AST',)), 'k': (('HY', 'HR'), ('AY', 'AR')), 'g': (('FTHG',), ('FTAG',))}[m[4][0].lower()]; x = num(m[3]); out = []
    for n, kol, me in ((H, 'HomeTeam', h), (A, 'AwayTeam', a)):
        V = []
        for r in C[kod]:
            if r.get(kol) != n: continue
            try: q = [sum(float(r[c]) for c in L) for L in K]
            except (KeyError, ValueError, TypeError): continue
            V.append(((q[0] if (kol[0] == 'H') == (m[1] == me) else q[1]) if m[1] else sum(q)) > x)
        out.append((sum(v == (m[2].lower() == 'powyżej') for v in V), len(V)))
    return out


WSP = .4  # waga podobnych meczów w prognozie rożnych i celnych
WCEL = 1 / 3  # waga własnej szansy na celne strzały obok kursu Superbetu (rożne i kartki: 1/2)


def podobne(kod, ph, pa, po, n=1500, C={}):
    """Ile rożnych i celnych było w n rozegranych meczach o najbliższych kursach (dwa sezony, liga z tej samej grupy: pięć największych albo pozostałe): regresja liniowa, więc duży faworyt nie jest mylony ze średnim.
    Test z 30.12.2026 (1383 mecze od października, każdy liczony tylko z wcześniejszych): połączenie 60% własna prognoza, 40% podobne mecze było lepsze od samej własnej (rożne 1,6, celne 1,7 odchylenia)
    i zgodne z wynikami także wtedy, gdy sama własna była dużo wyższa (ponad 12 pkt: własna 60, połączenie 54,3, weszło 53,4). Przy kartkach podobne mecze psuły prognozę, więc ich tam nie ma."""
    TOP = ('E0', 'D1', 'I1', 'SP1', 'F1'); bm = modul('pilka').bez_marzy
    if not C:
        def f(r, *K):
            for x in K:
                try: v = float(r.get(x) or 0)
                except ValueError: continue
                if 1 < v < 40: return v
        for x_ in glob.glob(os.path.join(HERE, '..', 'kursy', 'fd', 'mmz4281_*_*.csv')):
            c = x_.rsplit('_', 1)[1][:-4]
            for r in csv.DictReader(open(x_, encoding='utf-8-sig', errors='replace')):
                o = [f(r, 'Avg' + x, 'B365' + x) for x in 'HDA']; g = [f(r, 'Avg' + x, 'B365' + x) for x in ('>2.5', '<2.5')]
                try: y = [float(r[k]) for k in ('HC', 'AC', 'HST', 'AST')]
                except (KeyError, ValueError, TypeError): continue
                if all(o) and all(g): q = bm(o); C.setdefault(c in TOP, []).append((q[0], q[2], bm(g)[0], y))
    H = C.get(kod in TOP, [])
    if len(H) < n: return None
    c = (ph, pa, po); D = sorted((sum((x[j] - c[j]) ** 2 for j in range(3)), i) for i, x in enumerate(H))[:n]; h = max(D[-1][0] ** .5, 1e-6); A = [[0.] * 8 for _ in range(4)]
    for d, i in D:
        x = (1, *(H[i][j] - c[j] for j in range(3))); w = max(.05, 1 - (d ** .5 / h) ** 2)
        for u in range(4):
            for v in range(4): A[u][v] += w * x[u] * x[v]
            for v in range(4): A[u][4 + v] += w * x[u] * H[i][3][v]
    for u in range(1, 4): A[u][u] += .01
    for i in range(4):
        q = max(range(i, 4), key=lambda r: abs(A[r][i])); A[i], A[q] = A[q], A[i]
        for r in range(4):
            if r != i: z = A[r][i] / A[i][i]; A[r] = [u - z * v for u, v in zip(A[r], A[i])]
    return [max(.3, A[0][4 + v] / A[0][0]) for v in range(4)]


def popraw(W, KO, q, sp, mk, zle2=()):
    """Zapisuje najlepsze typy do sprawdzania, odrzuca typy przez kontuzje i poprawia szanse rodzajów, które wchodzą za rzadko"""
    N = {}
    for _, O in mk:
        for t, o, p in O:
            n = kat(sp, t)
            if p >= .4 and o * p >= .97 and (n not in N or o * p > N[n][1] * N[n][2]): N[n] = [t, o, p, None]
    zle = KO.get(q, {}).get('odrzuc', []); out = [[n, [[t, o, round(p * W['K'].get(kat(sp, t), [0, 0, 0, 1])[3], 3)] for t, o, p in O if t not in zle and t not in zle2]] for n, O in mk]
    return [x for x in out if x[1]], N


def tekst_k(k, x):
    """zr = źródło, gdy inne niż Sports Mole; brak = strony ('h', 'a'), o których źródło nic nie podaje"""
    _, h, a = k.split('|'); z = []
    for s, n in (('h', h), ('a', a)):
        b, q = x.get(s), x.get(s + 'q'); z.append('%s: %s' % (n, '; '.join(filter(None, [b and ('nie zagrają ' if len(b) > 1 else 'nie zagra ') + ', '.join(b), q and 'niepewny występ: ' + ', '.join(q)])) or ('źródło nic nie podaje' if s in x.get('brak', []) else 'brak zgłoszonych braków')))
    return 'Kontuzje i zawieszenia (%s, %s). %s.%s' % (x.get('zr', 'Sports Mole'), x['kiedy'], '. '.join(z), ' ' + x['uw'] if x.get('uw') else '')


def zdarzenia(s):
    """Czerwone kartki [strona, minuta] i zmiany przez kontuzję [strona, kto zszedł, minuta] z relacji ESPN"""
    N = {z['team']['displayName']: 'ha'[z['homeAway'] == 'away'] for z in s['header']['competitions'][0]['competitors']}; R, I = [], []
    for e in s.get('keyEvents', []):
        if 'red card' in e['type']['text'].lower() and e.get('team', {}).get('displayName') in N: R.append([N[e['team']['displayName']], e['clock'].get('displayValue', '').rstrip("'")])
    for c in s.get('commentary', []):
        m = re.match(r'Substitution, (.+?)\. .+ replaces (.+?) because of an injury', c.get('text', ''))
        if m and m[1] in N: I.append([N[m[1]], m[2], c.get('time', {}).get('displayValue', '').rstrip("'")])
    return {'r': R, 'i': I}


def wyniki_x(W, now):
    """Wyniki dodatkowych meczów po numerze ESPN"""
    for k, x in W['X'].items():
        if k in W['F'] or datetime.strptime(x['d'] + x['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL) > now - timedelta(minutes=100): continue
        try: s = gx('%s%s/summary?event=%s' % (ESPN, *x['e']))
        except OSError: print('  ESPN nie odpowiada:', k); continue
        c = s['header']['competitions'][0]; n = c['status']['type']['name']
        t0 = datetime.strptime(x['d'] + x['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL)
        if n in ('STATUS_POSTPONED', 'STATUS_CANCELED', 'STATUS_ABANDONED') or abs(datetime.fromisoformat(c['date'].replace('Z', '+00:00')) - t0) > timedelta(hours=48):
            # bukmacher czeka 48 godzin od planowanej godziny, potem typ liczy się z kursem 1,00
            if now > t0 + timedelta(hours=48): W['F'][k] = {'s': [0, 0], 'off': 1}; print('  PRZEŁOŻONY', k, '-> zwrot, kurs 1,00')
            else: print('  PRZEŁOŻONY', k, '-> czeka do', (t0 + timedelta(hours=48)).strftime('%d.%m, %H:%M'))
            continue
        if not n.startswith(('STATUS_FULL_TIME', 'STATUS_FINAL')): print('  TRWA:', k, n); continue
        S = {z['homeAway']: z for z in c['competitors']}; B = {t['team']['id']: {z['name']: float(z['displayValue'] or 0) for z in t.get('statistics', []) if re.fullmatch(r'[\d.]+', z['displayValue'] or '')} for t in s['boxscore']['teams']}; H, A = (B.get(S[z]['team']['id'], {}) for z in ('home', 'away'))
        f = {'s': [int(S['home']['score']), int(S['away']['score'])]}
        if H.get('wonCorners', 0) + A.get('wonCorners', 0) > 0:  # bez statystyk ESPN: rożne, kartki i celne zostają nierozliczone
            f.update({'c': [int(z.get('wonCorners', 0)) for z in (H, A)], 'k': [int(z.get('yellowCards', 0) + z.get('redCards', 0)) for z in (H, A)], 'so': [int(z.get('shotsOnTarget', 0)) for z in (H, A)]})
        W['F'][k] = f; W['Z'][k] = zdarzenia(s); print('  KONIEC', k, f, W['Z'][k])
        if k in W['A']: [W['A'][k].pop(z, None) for z in ('lic', 'st', 'text')]


def zdarzenia_f(W, now):
    """To samo dla meczów z lig głównych, które są w kuponach OFF"""
    for k, (kod, i, t) in W['E'].items():
        if k in W['Z'] or datetime.strptime(k[:10] + t, '%Y-%m-%d%H:%M').replace(tzinfo=PL) > now - timedelta(minutes=100): continue
        try: s = gx('%s%s/summary?event=%s' % (ESPN, kod, i))
        except OSError: continue
        if s['header']['competitions'][0]['status']['type']['name'].startswith(('STATUS_FULL_TIME', 'STATUS_FINAL')): W['Z'][k] = zdarzenia(s)


def wybor(mk):
    L = [x for _, O in mk for x in O if x[2] >= .5]; b = max(L, key=lambda x: x[1] * x[2]) if L else None; pr = lambda x: '%.0f%%' % (100 * x)
    if b and b[1] * b[2] >= 1: return 'Mój wybór: „%s”, szansa %s przy kursie %s. Ze 100 zł wraca średnio ok. %.0f zł%s.' % (b[0], pr(b[2]), pl(b[1], 2), 100 * b[1] * b[2], ', więc według moich liczb kurs jest wyższy, niż powinien' if b[1] * b[2] >= 1.015 else ', czyli kurs jest mniej więcej uczciwy')
    return 'W tym meczu nie widzę typu, który by się opłacał: kursy są niższe, niż powinny być przy tych szansach.' + (' Najbliżej jest „%s”, szansa %s przy kursie %s.' % (b[0], pr(b[2]), pl(b[1], 2)) if b else '')


def z_kuponu(W, q, lm, T):
    """Mecz piłkarski z ułożonego kuponu dnia: pierwsze zdanie mówi o typie z kuponu i o tym, co stało się z jego kursem (31.12.2026).
    Bez tego analiza pisała „nie widzę typu, który by się opłacał”, choć typ był w kuponie, tylko kurs zdążył spaść"""
    for b, l in [(b, l) for b in W['B'] for l in b['L'] if '|'.join((l[1], l[4], l[5])) == q and not b.get('pr')]:
        o = next((x[1] for _, O in lm for x in O if x[0] == l[6]), None); z = 'W kuponie dnia jest stąd „%s” po kursie %s, szansa ok. %.0f%%.' % (l[6], pl(l[7], 2), 100 * l[8])
        if o and abs(o - l[7]) >= .02: z += ' Teraz kurs na ten typ to %s, %s.' % (pl(o, 2), 'więc wzięliśmy go po lepszej cenie' if o < l[7] else 'więc bukmacher ocenia go gorzej niż wtedy, gdy go wybierałem')
        return [z] + T[1:]
    return T


def tekst_f(m, W, mk):
    st = W['st']; return [wybor(mk), 'Moje prognozy na ten mecz: ok. %s rzutów rożnych, %s celnych strzałów i %s żółtych kartek.' % tuple(pl(sum(st[k])) for k in ('Rzuty rożne', 'Strzały celne', 'Kartki'))] + m['text']


def tekst_b(m, rz, su, R, dk, sb, mk):
    h, a = m['h'], m['a']; T = [wybor(mk), 'Moja ocena bez kursów: różnica ok. %s pkt dla %s i ok. %s pkt w meczu%s.' % (pl(abs(rz)), h if rz > 0 else a, pl(su, 0), ', z kontuzjami' if R else '; raportu kontuzji jeszcze nie ma')]
    if dk: T.append('Porównanie bukmacherów: DraftKings daje %s przewagę %s pkt i sumę %s, Superbet ok. %s i %s. Większa różnica między nimi to szansa na dobry kurs.' % (h if dk[3] > 0 else a, pl(abs(dk[3])), pl(dk[4]), pl(sb[0] if dk[3] > 0 else -sb[0]), pl(sb[1])))
    return T + m['text']


def w_kuponie(W, q, mk, T):
    """Mecz z ułożonego kuponu dnia: kupon meczu nie może mu przeczyć (odpadają typy „powyżej” od jego linii w górę przy „poniżej” i odwrotnie),
    a gdy kupon powstał na prośbę mimo zbyt niskiego kursu (pr:1), pierwsze zdanie analizy mówi to wprost (30.12.2026)"""
    rx = re.compile(r'(?:(.+): )?(powyżej|poniżej) ([\d,]+) (.+)$', re.I)
    for b, l in [(b, l) for b in W['B'] for l in b['L'] if '|'.join((l[1], l[4], l[5])) == q]:
        a = rx.match(l[6]); zle = lambda t: (lambda c: a and c and (a[1], a[4]) == (c[1], c[4]) and a[2].lower() != c[2].lower() and (num(c[3]) >= num(a[3])) == (c[2].lower() == 'powyżej'))(rx.match(t))
        mk = [[n, L] for n, L in ([n, [x for x in O if not zle(x[0])]] for n, O in mk) if L]
        if b.get('pr'): T = ['W kuponie dnia jest stąd „%s”: szansa ok. %.0f%% przy kursie %s (%s)%s. Ze 100 zł wraca średnio ok. %.0f zł, czyli na długą metę taki typ nie zarabia. Lepszego typu z kursem od 2,10 w meczach z jasnymi składami nie znalazłem.' % (l[6], 100 * l[8], pl(l[7], 2), b['kiedy'], ', więc siada trochę rzadziej niż co drugi raz' if .4 <= l[8] < .49 else '', 100 * l[7] * l[8])] + T[1:]
    return mk, T


def linia_sb(m):
    """Różnica i suma punktów, jakie wynikają z szans Superbetu (tylko środek tabeli, od 29.12: skrajne kursy przesuwały linię o ponad punkt)"""
    O = [(t, p) for _, L in m['lm'] for t, o, p in L if .4 < p < .6] or [(t, p) for _, L in m['lm'] for t, o, p in L if .2 < p < .8]; best = lambda V, f: min(V, key=lambda v: sum((szansa_b(t, m['h'], m['a'], *f(v)) - p) ** 2 for t, p in O if (szansa_b(t, m['h'], m['a'], 0, 0) is not None) and ('pkt w meczu' in t) == (f(v)[1] > 0)))
    return best([x / 4 for x in range(-100, 101)], lambda v: (v, 0)), best([x / 2 for x in range(340, 540)], lambda v: (0, v))


def poprawka_b(m, dk, lsb):
    """O ile przesunąć szansę Superbetu: przy zwycięzcy wprost do szansy z kursu DraftKings na zwycięzcę, przy handicapach i sumach o różnicę linii"""
    if not dk: return None
    P0 = {t: p for _, L in m['lm'] for t, _, p in L}

    def g(t):
        if dk[2] and t.startswith('Wygrana '): return (dk[2] if t.startswith('Wygrana ' + m['h']) else 1 - dk[2]) - P0[t]
        return szansa_b(t, m['h'], m['a'], *dk[:2]) - szansa_b(t, m['h'], m['a'], *lsb)
    return g


def draftkings(dni):
    """(różnica, suma, szansa gospodarzy z kursu na zwycięzcę, linia różnicy, linia sumy). Od 29.12, 23:55 z ceną linii: „-1,5 za 1,94 i 1,88” to nie to samo co równe kursy."""
    out = {}; bm = modul('pilka').bez_marzy; inw = NormalDist().inv_cdf

    def para(o, w, x, y):
        try: q = [dzies(str(o[w][z]['close']['odds']).replace('EVEN', '100')) for z in (x, y)]; return bm(q)[0] if None not in q else None
        except (KeyError, TypeError, ValueError): return None
    for d in dni:
        for e in json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=' + d, timeout=25))['events']:
            c = e['competitions'][0]; o = next((x for x in c.get('odds') or [] if x and x.get('spread') is not None and x.get('overUnder')), None); T = {x['homeAway']: x['team']['displayName'] for x in c['competitors']}
            if o: ps, pt = para(o, 'pointSpread', 'home', 'away'), para(o, 'total', 'over', 'under'); out[T['home'], T['away'], e['date'][:13]] = (-o['spread'] + (SR * inw(ps) if ps else 0), o['overUnder'] + (SS * inw(pt) if pt else 0), para(o, 'moneyline', 'home', 'away'), -o['spread'], o['overUnder'])
    return out


MECZE = """;print('@@'+JSON.stringify([...M,...BK].filter(m=>m.an&&m.lm&&kick(m)>NOWT()).map(m=>({sp:m.sp||'f',d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,lm:m.lm,lic:m.lic,text:m.text}))))"""
KUPONY = """;{const N=NOWT(),S=bal(),has=new Set(BETS.map(b=>b.id)),out=[],days={};let free=S.B-S.play;for(const m of [...M,...BK])if(m.an&&m.mk){const k=(m.sp||'f')+'|'+m.d;(days[k]=days[k]||[]).push(m)}
for(const [q,A] of Object.entries(days).sort((a,b)=>a[0].slice(2)<b[0].slice(2)?-1:1)){const [sp,d]=q.split('|');if(!A.every(m=>kick(m)>N)||sp==='f'&&Math.min(...A.map(kick))-N>ZAMH*36e5)continue;for(const k of TD){const id='d|'+q+'|'+k;if(has.has(id))continue;const L=dayLegs(A,k);if(!L.length||L.reduce((a,l)=>a*l.o,1)<k*(k===2?.92:.9))continue;const st=S.stake(L,k);if(st>free)continue;free-=st;
out.push({id,typ:'d',sp,d,k,st,mp:L.minP||0,L:L.map(l=>[l.x.sp||'f',l.x.d,l.x.time,l.x.l||'',l.x.h,l.x.a,l.t,l.o,Math.round(l.p*1000)/1000,1])})}}
print('@@'+JSON.stringify({out,B:S.B,play:S.play,won:S.won,n:S.done.length}))}"""
SPR = ";print('@@'+JSON.stringify(Object.entries(WLA.P||{}).filter(([k])=>k.slice(0,10)>=odZ()).map(([k,x])=>{const [d,h,a]=k.split('|'),m=[...M,...BK].find(m=>m.d===d&&m.h===h&&m.a===a);return [k,m?legHit({t:x[0],o:x[1],x:m}):null]}).filter(x=>x[1]===true||x[1]===false)))"
off = lambda s: s.replace("const TRYB=", "const TRYB=false&&", 1)


def main():
    p = sys.argv[1]; s = open(p, encoding='utf-8').read(); now = datetime.now(PL); tas = modul('tasiemki'); W = json.loads(RX.search(s)[1]); kiedy = now.strftime('%d.%m, %H:%M'); cicho = io.StringIO()
    X = tas.run_js(s, now, MECZE); F = [m for m in X if m['sp'] == 'f']; N = [m for m in X if m['sp'] == 'b']; k = lambda m: '|'.join((m['d'], m['h'], m['a']))
    [W.setdefault(z, {}) for z in 'XFZEPK']; wyniki_x(W, now); zdarzenia_f(W, now); PROBA = '--proba' in sys.argv; KP = os.path.join(HERE, '..', 'kursy')
    zap = lambda: RX.sub(lambda _: '/*WLA*/const WLA=%s;/*WLAEND*/' % json.dumps(W, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('*/', '* /'), s, count=1)
    sprawdz(W, tas.run_js(off(zap()), now, SPR)); W['K0'] = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''   # od tego dnia statystyki od zera
    try: KO = json.load(open(os.path.join(KP, 'kontuzje-off.json'), encoding='utf-8'))
    except OSError: KO = {}
    zapis = lambda q, N: ([W['P'].pop(z) for z in [z for z in W['P'] if z.startswith(q + '|')]], W['P'].update({q + '|' + n: v for n, v in N.items()}))
    pi, sb, ln = modul('pilka'), modul('sb_tasiemki'), modul('linie'); OF = oferta(sb, now); glowne = {n: c for c, n in pi.LIGI.items()}
    # wszystkie mecze piłkarskie: te z aplikacji (F) i dodatkowe z innych lig; nazwa ligi do obliczeń = kod
    L = []
    for m in F: L.append((glowne.get(m['l']), m, None))
    for c, d, t, h, a, det in OF:
        if c in glowne.values() and any(q == c and m['d'] == d and (ln.ta_sama(h, m['h'], False) or ln.ta_sama(a, m['a'], False)) for q, m, _ in L): continue
        L.append((c, {'d': d, 'time': t, 'l': LIGI2[c][0] if LIGI2[c][1] != 'Szkocja' else 'Szkocka Premiership', 'h': h, 'a': a, 'text': [], 'lm': ln.pilka(det, h, a, {})}, det))
    L = [x for x in L if x[0]]; pi.LIGI = {c: c for c in {x[0] for x in L}}; R = {}; ID = {}; SBK = {}
    if L:
        G, NAD = pi.dane(now); T = {c: {x for r in g[-400:] for x in (r['HomeTeam'], r['AwayTeam'])} for c, g in G.items()}
        with ThreadPoolExecutor(6) as ex: ES = dict(zip(*(lambda K: (K, ex.map(lambda z: espn_f(LIGI2[z[0]][2], z[1]), K)))(sorted({(c, m['d']) for c, m, _ in L}))))
        det = {(c, d, pi.nazwa(h, T[c]), pi.nazwa(a, T[c])): x for c, d, t, h, a, x in OF}
        for c, m, _ in L:
            n = c, m['d'], pi.nazwa(m['h'].strip(), T[c]), pi.nazwa(m['a'], T[c]); m['n'] = n
            e = next((e for e in ES[n[:2]] if pi.nazwa(e[1], T[c]) == n[2] and pi.nazwa(e[2], T[c]) == n[3]), None); o = {}
            for x in (det.get(n) or {}).get('odds', []):
                if x.get('status') == 'active' and x['marketName'] in ('Mecz', 'Liczba goli'): o[x['marketName'] + x['name']] = x['price']
            q = {'AvgH': o.get('Mecz1'), 'AvgD': o.get('MeczX'), 'AvgA': o.get('Mecz2'), 'Avg>2.5': o.get('Liczba golipowyżej 2.5'), 'Avg<2.5': o.get('Liczba goliponiżej 2.5')}; q = q if o.get('Mecz1') and o.get('MeczX') and o.get('Mecz2') else None
            SBK[n] = pi.z_kursow(q) if q else None; r = razem(pi, q, e and e[4]); R[n[1:]] = dict(r, sb=1) if r else None; ID[n] = e and e[0]; m['dk'] = bool(e and e[4])
            z0 = next((z for z in NAD if z['HomeTeam'] == n[2] and z['AwayTeam'] == n[3] and pi.z_kursow(z)), None)
            if z0 is not None and q and m['dk'] and pi.z_kursow(r):
                # średnia z football-data bywa sprzed kilku godzin albo dni; gdy świeże kursy Superbetu i DraftKings razem są już gdzie indziej (o ponad 1,5 pkt proc.), liczą się świeże (1.01.2027: Milan po kontuzji Rabiota wyglądał na okazję tylko przez starą średnią)
                x_, y_ = pi.z_kursow(z0), pi.z_kursow(r); roz = [round(100 * (v - u), 1) for u, v in zip((*x_[0], x_[1]), (*y_[0], y_[1]))]
                if max(map(abs, roz)) > 1.5: NAD.remove(z0); print('  stara średnia kursów, biorę świeże: %s – %s (zmiana 1/X/2/ponad 2,5 gola: %s)' % (m['h'], m['a'], roz))
        pi.superbet = lambda d, H, Y, T: R.get((d, H, Y)); pi.dane = lambda now, z=(G, NAD): z; P = {}
        with contextlib.redirect_stdout(cicho): pi.raport([['f', m['d'], m['time'], c, m['h'], m['a'], None] for c, m, _ in L], now, P)
        kand = []
        for c, m, nowy in L:
            x = P.get(k(m), {}); w = x.get('_w'); n = m['n']; h, a = m['h'].strip(), m['a']
            if not w: print('  bez własnej oceny (brak danych):', m['l'], h, '–', a); continue
            g = None
            if SBK[n]:
                A_, B_ = ({'S': pi.macierz(*z), 'w': pi.x12(pi.macierz(*z))[0], 'st': None} for z in (w['k'][0], SBK[n][2])); g = lambda t, A_=A_, B_=B_: szansa_f(t, h, a, A_) - szansa_f(t, h, a, B_)
            S_ = pi.macierz(*w['k'][0]); V = podobne(c, w['k'][1][0], w['k'][1][2], 1 - sum(S_[i][j] for i in range(3) for j in range(3 - i)))
            if V: w['st'] = dict(w['st'], **{n_: [round((1 - WSP) * x_ + WSP * y_, 2) for x_, y_ in zip(w['st'][n_], q_)] for n_, q_ in (('Rzuty rożne', V[:2]), ('Strzały celne', V[2:]))})
            RY = rynki(m, lambda t: szansa_f(t, h, a, w), g); slabe = {t for _, O in RY for t, _, _ in O if any(n_ >= 7 and w_ < n_ / 2 for w_, n_ in trafnosc(c, n[2], n[3], h, a, t))}
            mk, NP = popraw(W, KO, k(m), 'f', RY, slabe); mk, txt = w_kuponie(W, k(m), mk, tekst_f(m, w, mk)); txt = z_kuponu(W, k(m), m['lm'], txt)
            if k(m) in KO: txt.insert(1, tekst_k(k(m), KO[k(m)]))
            wiele = any(z['HomeTeam'] == w['on'][0] and z['AwayTeam'] == w['on'][1] and pi.z_kursow(z) for z in NAD)
            if wiele or m['dk']: txt.insert(2, 'Szanse na wynik i gole to %s.' % ('średnia z kursów wielu bukmacherów' if wiele else 'średnia z kursów Superbetu i DraftKings'))
            if nowy is None:
                W['A'][k(m)] = {'mk': mk, 'text': txt}; zapis(k(m), NP)
                if ID[n]: W['E'][k(m)] = [LIGI2[c][2], ID[n], m['time']]
                continue
            najl = max((o * p for _, O in mk for _, o, p in O if p >= .4), default=0)
            if not ID[n]: print('  nie ma w ESPN, więc nie do rozliczenia:', m['l'], h, '–', a); continue
            m['np'] = NP; kand.append((najl, c, m, mk, txt, x, w))
        wB = {'|'.join((l[1], l[4], l[5])) for b in W['B'] for l in b['L']}
        for q in [q for q, x in W['X'].items() if q not in W['F'] and q not in wB and datetime.strptime(x['d'] + x['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL) > now]: del W['X'][q]; W['A'].pop(q, None); zapis(q, {})
        ile = {}
        for najl, c, m, mk, txt, x, w in sorted(kand, key=lambda z: -z[0]):
            q = k(m)
            if q not in wB and (najl < 1 or ile.get(m['d'], 0) >= MAXX): continue
            ile[m['d']] = ile.get(m['d'], 0) + 1; p_ = [round(100 * z) for z in w['k'][1]]; p_[1] = 100 - p_[0] - p_[2]; W['X'][q] = {'d': m['d'], 'time': m['time'], 'l': m['l'], 'h': m['h'], 'a': m['a'], 'e': [LIGI2[c][2], ID[m['n']]]}
            zapis(q, m['np']); fav = max(p_); S_ = pi.macierz(*w['k'][0]); fw = p_.index(fav) if fav >= 50 else None; wy = max((S_[i][j], i, j) for i in range(6) for j in range(6) if fw is None or (i > j) - (i < j) == 1 - fw)[1:]
            W['A'][q] = {'ph': p_[0], 'pd': p_[1], 'pa': p_[2], 's': list(wy), 'st': x['_st'], 'psrc': 'kursy bukmacherów bez marży', 'lic': {z: v for z, v in x.items() if z[0] != '_'}, 'mk': [[z, sorted(sorted([o for o in O if o[2] >= .4], key=lambda o: -o[1] * o[2])[:9], key=lambda o: -o[2])] for z, O in mk if any(o[2] >= .4 for o in O)], 'text': txt}
            if q in KO: W['A'][q]['ko'] = 1
        print('  Inne ligi: w ofercie %d, z opłacalnym typem %d, pokazane %s' % (len(kand), sum(z[0] >= 1 for z in kand), ile))
    if N:
        dr = modul('druzyny'); G = dr.mecze('basketball/nba', dr.miesiace(6, now)); Q = dr.ucz_nba(G, now, **dr.NBA); T = list(Q['A'])
        try:
            with contextlib.redirect_stdout(cicho): B = modul('braki').main(zapis=False)
        except Exception as e: B = {}; print('  kontuzje niedostępne:', type(e).__name__)
        try: DK = draftkings(sorted({(datetime.strptime(m['d'], '%Y-%m-%d') - timedelta(days=z)).strftime('%Y%m%d') for m in N for z in (0, 1)}))
        except Exception as e: DK = {}; print('  DraftKings niedostępny:', type(e).__name__)
        for m in N:
            H, Y = dr.nazwa(m['h'], T), dr.nazwa(m['a'], T)
            if not H or not Y: continue
            c = datetime.strptime(m['d'] + m['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL); bh, ba = dr.wczoraj(G, H, c), dr.wczoraj(G, Y, c); a, b, _ = dr.licz_nba(Q, H, Y, bh, ba); R = B.get((H, Y))
            if R: a -= R[0][0] + R[0][1] / 2; b -= R[1][0] + R[1][1] / 2
            rz, su = a - b, a + b; lsb = linia_sb(m); dk = DK.get((H, Y, c.astimezone(timezone.utc).strftime('%Y-%m-%dT%H'))); q = round(100 * phi(rz / SR)); l = dict(m['lic'] or {}); l['wl'] = [q, 100 - q]
            if not dk: print('  bez linii DraftKings:', m['h'], '–', m['a'])
            mk = rynki(m, lambda t: szansa_b(t, m['h'], m['a'], rz, su), poprawka_b(m, dk, lsb)); slabe = {t for _, O in mk for t, _, p_ in O if 'pkt w meczu' not in t and (szansa_b(t, m['h'], m['a'], rz, su) or p_) < p_ - .12}; mk, NP = popraw(W, KO, k(m), 'b', mk, slabe); zapis(k(m), NP)
            mk, txt = w_kuponie(W, k(m), mk, tekst_b(m, rz, su, R, dk, lsb, mk)); W['A'][k(m)] = {'lic': l, 'mk': mk, 'text': txt, 'wlk': 1 if R else 0}; print('  %s – %s: DraftKings %s, Superbet %s, własna %.1f/%.0f' % (m['h'], m['a'], dk and tuple(round(v, 3) for v in dk if v is not None), lsb, rz, su))
    s = zap(); r = tas.run_js(off(s), now, KUPONY)
    for b in r['out']:
        b['kiedy'] = kiedy; W['B'].append(b); o = q = 1
        for l in b['L']: o *= l[7]; q *= l[8]
        print('OFF', b['id'], 'stawka', b['st'], 'kurs %.2f szansa %.0f%%' % (o, 100 * q), [(l[4], l[6], l[7], l[8]) for l in b['L']])
    if PROBA:
        Q = {}
        for b in W['B']:
            for l in b['L']:
                if l[0] == 'f' and datetime.strptime(l[1] + l[2], '%Y-%m-%d%H:%M').replace(tzinfo=PL) > now: L_ = Q.setdefault('|'.join((l[1], l[4], l[5])), []); L_ += [l[6]] * (l[6] not in L_)
        json.dump(Q, open(os.path.join(KP, 'kandydaci.json'), 'w', encoding='utf-8'), ensure_ascii=False); print('PRÓBA: nic nie zapisane w aplikacji. Teraz: python3 -I kontuzje.py'); return
    open(p, 'w', encoding='utf-8').write(zap()); pow_ = {}
    for b in W['B']:
        for l in b['L']: pow_.setdefault((b['d'], b['sp'], l[4] + ' – ' + l[5]), set()).add(b['k'])
    for (d, _, m), K in sorted(pow_.items()):
        if len(K) > 1 and d >= now.strftime('%Y-%m-%d'): print('UWAGA: %s (%s) jest w kuponach %s, a mecz może być tylko w jednym kuponie dnia' % (m, d, ', '.join(map(str, sorted(K)))))
    print('Tryb OFF: analiz %d, balans %.2f zł, w grze %.2f zł, rozliczone %d, weszło %d' % (len(W['A']), r['B'], r['play'] + sum(b['st'] for b in r['out']), r['n'], r['won']))
    modul('wspolne').main(p)  # dni, w których tryb Ja ma te same kupony co Claude (WSPD)


if __name__ == '__main__': main()
