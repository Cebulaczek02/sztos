#!/usr/bin/env python3
"""Sztos: tasiemki z bet builderów (od 30.12.2026, polecenie właściciela): mało meczów, a z każdego po kilka typów. Kurs 20 z 5 meczów, 50 z 6, 100 z 7.

  python3 -I buildery.py            # tylko pokaż, co by dziś wyszło (niczego nie zapisuje); zapisuje tasiemki.py --nowa

Bierze wyłącznie GOTOWE bet buildery z publicznej oferty Superbetu (kursy z polem oddComponents, w aplikacji bukmachera „SuperBets”), po 3-5 typów z meczu.
Dzięki temu łączny kurs jest prawdziwy, a nie z mnożenia, i da się go kliknąć jednym ruchem. Obron bramkarzy w gotowych zestawach nie ma (sprawdzone 30.12 na 338 meczach).
Tylko typy, które umiemy policzyć i rozliczyć: wynik, gole, rożne, kartki, celne strzały. Bez piłkarzy (skład nieznany) i bez połówek.

Szansa zestawu: typy z jednego meczu zależą od siebie, więc nie wolno ich mnożyć. Bierzemy NS rozegranych meczów o najbardziej podobnych kursach (../kursy/fd),
ważymy je tak, żeby każdy typ osobno wchodził tak często, jak mówi kurs Superbetu bez marży, i patrzymy, jak często wchodziły wszystkie naraz.
Szansa na kuponie jest średnią z tej liczby i z kursu zestawu bez zwykłej marży, najwyżej 0,97 / kurs: wybieramy z kilkuset zestawów, więc te, które wyglądają najlepiej, są zwykle przeszacowane.
Hamulec: zestaw odpada, gdy któryś typ na rożne, kartki, celne albo gole wchodził w tym sezonie tym drużynom wyraźnie rzadziej (rzadko).
Poprawka z rozliczonych zestawów: nauka.py, rodzaj „bet builder”.
"""
import csv, glob, importlib.util, json, math, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PL = ZoneInfo('Europe/Warsaw')
ILE = {20: 5, 50: 6, 100: 7}      # z ilu meczów składa się tasiemka o danym kursie
ZWYN = {20: 3, 50: 4, 100: 4}     # w tylu meczach (co najmniej) zestaw zawiera wynik, jak w przykładzie właściciela („Arsenal wygra, powyżej 1,5 gola, poniżej 14,5 rożnych...”)
NS, MARZA, MAXW = 600, .88, .97   # podobnych meczów; ile zwykle warte jest 1 zł w gotowym zestawie; górna granica szansa razy kurs
MIN_T, MAX_T, KMIN, KMAX = 3, 5, 1.5, 2.6
P = lambda x: str(x).replace('.', ',')


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def historia():
    """Rozegrane mecze: (szansa gospodarzy, gości, ponad 2,5 gola, {g: gole, c: rożne, k: kartki, s: celne})"""
    def f(r, *K):
        for x in K:
            try: v = float(r.get(x) or 0)
            except ValueError: continue
            if 1 < v < 40: return v
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, '..', 'kursy', 'fd', 'mmz4281_*_*.csv'))):
        for r in csv.DictReader(open(p, encoding='utf-8-sig', errors='replace')):
            o = [f(r, 'Avg' + x, 'B365' + x) for x in 'HDA']; g = [f(r, 'Avg' + x, 'B365' + x) for x in ('>2.5', '<2.5')]
            if not all(o) or not all(g): continue
            i = lambda *K: sum(int(float(r[x])) for x in K)
            try: q = {'g': (i('FTHG'), i('FTAG')), 'c': (i('HC'), i('AC')), 'k': (i('HY', 'HR'), i('AY', 'AR')), 's': (i('HST'), i('AST'))}
            except (KeyError, ValueError, TypeError): continue
            t = sum(1 / x for x in o); out.append((1 / o[0] / t, 1 / o[2] / t, g[1] / sum(g), q))
    return out


KOL = {'g': (('FTHG',), ('FTAG',)), 'c': (('HC',), ('AC',)), 'k': (('HY', 'HR'), ('AY', 'AR')), 's': (('HST',), ('AST',))}
LIGI = ('E0', 'E1', 'E2', 'E3', 'SC0', 'P1', 'SP1', 'I1', 'D1', 'F1')  # tylko ligi, w których ESPN podaje rożne, kartki i celne (sprawdzone), inaczej zestawu nie da się rozliczyć


def typ(rynek, nazwa, x, h, a):
    """Składnik zestawu -> (nasz opis typu, funkcja na wyniku z historii) albo None, gdy go nie liczymy"""
    n = nazwa.lower().strip(); T = {h: 0, a: 1}
    if rynek == 'Mecz': return {'1': ('Wygrana ' + h, lambda q: q['g'][0] > q['g'][1]), '2': ('Wygrana ' + a, lambda q: q['g'][0] < q['g'][1])}.get(n)
    if rynek == 'Podwójna szansa': return {'1x': (h + ' nie przegra (1X)', lambda q: q['g'][0] >= q['g'][1]), 'x2': (a + ' nie przegra (X2)', lambda q: q['g'][0] <= q['g'][1]), '12': ('Ktoś wygra (12)', lambda q: q['g'][0] != q['g'][1])}.get(n)
    if rynek == 'Obie drużyny strzelą': return ('Obie drużyny strzelą', lambda q: min(q['g']) > 0) if n.startswith('tak') else ('Nie obie strzelą', lambda q: min(q['g']) == 0)
    if not re.fullmatch(r'\d+\.5', x or ''): return None
    v = float(x); up = n.startswith('powyżej'); sl = 'powyżej ' if up else 'poniżej '; k = int(v - .5)
    if rynek == 'Liczba goli': return (sl.capitalize() + P(x) + ' gola', lambda q: (sum(q['g']) > v) == up)
    m = re.fullmatch(r'(.+?)\s+- liczba goli', rynek)
    if m and m[1] in T:
        i = T[m[1]]; t = {(0, True): ' strzeli gola', (0, False): ' nie strzeli gola', (1, True): ' strzeli 2+ gole', (1, False): ' strzeli najwyżej 1 gola'}.get((k, up))
        return t and (m[1] + t, lambda q: (q['g'][i] > v) == up)
    for co, z in (('rzutów rożnych', 'c'), ('kartek', 'k'), ('celnych strzałów', 's')):
        if rynek == 'Liczba ' + co: return (sl.capitalize() + P(x) + ' ' + co, lambda q: (sum(q[z]) > v) == up)
        if rynek == 'Każda z drużyn powyżej X ' + co and up: return ('Każda drużyna: powyżej ' + P(x) + ' ' + co, lambda q: min(q[z]) > v)
        for n_, i in T.items():
            if rynek in (n_ + ' - liczba ' + co, 'Liczba ' + co + ' - ' + n_): return (n_ + ': ' + sl + P(x) + ' ' + co, lambda q: (q[z][i] > v) == up)
    return None


def bm(o):
    """Kursy -> szanse bez marży (sposób potęgowy). Na 73 meczach z sześciu lig był najbliżej podobnych meczów przy skrajnych liniach (średnio 1,2 pkt proc. różnicy, Shin 1,5, zwykły podział 2,3)"""
    q = [1 / x for x in o]; lo, hi = .5, 3.
    for _ in range(40):
        k = (lo + hi) / 2
        if sum(x ** k for x in q) > 1: lo = k
        else: hi = k
    return [x ** k for x in q]


def pojedyncze(d):
    """Szanse pojedynczych typów z kursów Superbetu bez marży: {(rynek, nazwa, linia): szansa}"""
    G, out = {}, {}
    for o in d['odds']:
        if o.get('status') == 'active' and ';' not in o['marketName'] and '&' not in o['marketName']: G.setdefault((o['marketName'], o.get('specialBetValue')), []).append((o['name'], o['price']))
    for (r, x), L in G.items():
        if r == 'Podwójna szansa': continue
        if len(L) == 1:  # tylko „tak”: zakładamy zwykłą marżę 6%
            q = 1 / L[0][1]; out[r, L[0][0].lower(), x] = bm([L[0][1], 1 / max(.02, 1.06 - q)])[0]
        elif len(L) in (2, 3): out.update({(r, n.lower(), x): p for (n, _), p in zip(L, bm([o for _, o in L]))})
    for n, z in (('1x', '1x'), ('x2', 'x2'), ('12', '12')):
        if all(('Mecz', c, None) in out for c in '1x2'): out['Podwójna szansa', n, None] = sum(out['Mecz', c, None] for c in z)
    return out


def lacznie(M, F, p):
    """Szansa, że wejdą wszystkie typy naraz. M: wyniki podobnych meczów, F: funkcje typów, p: szansa każdego typu osobno"""
    n = len(F); W = {}
    for q in M: w = tuple(f(q) for f in F); W[w] = W.get(w, 0) + 1
    for _ in range(25):
        for i in range(n):
            s = sum(v for w, v in W.items() if w[i]); t = sum(W.values()) - s
            if not s or not t: continue
            W = {w: v * (p[i] / s if w[i] else (1 - p[i]) / t) for w, v in W.items()}
    return W.get((True,) * n, 0) / sum(W.values())


def grupa(t):
    return next((g for z, g in (('rożn', 'rożne'), ('kart', 'kartki'), ('celn', 'celne')) if z in t), 'gole' if re.search('gol|strzel', t) else 'wynik')


def zestawy(d, h, a, HI, SZ=()):
    """Gotowe bet buildery meczu: [(kurs, szansa, [typy], [szansa każdego typu], szansa z podobnych meczów)]. SZ: tegoroczne wyniki gospodarzy u siebie i gości na wyjeździe, dwie listy"""
    H, A = d['matchName'].split('·')[:2]; S = pojedyncze(d); g = lambda *k: S.get(k)
    c = (g('Mecz', '1', None), g('Mecz', '2', None), g('Liczba goli', 'powyżej 2.5', '2.5'))
    if None in c: return []
    M = [x[3] for x in sorted(HI, key=lambda x: sum((x[i] - c[i]) ** 2 for i in range(3)))[:NS]]; out = []; pam = {}
    def rzadko(t, f, p):
        """Typ na gole, rożne, kartki albo celne, który w tym sezonie wchodził tym drużynom wyraźnie rzadziej"""
        if grupa(t) == 'wynik': return False
        V = [[f(q) for q in x] for x in SZ]; n = sum(map(len, V)); w = sum(map(sum, V))
        return any(len(v) >= 7 and sum(v) < len(v) / 2 for v in V) or n >= 12 and w < n * p - 1.5 * (n * p * (1 - p)) ** .5
    for o in d['odds']:
        K = o.get('oddComponents')
        if not K or o.get('status') != 'active' or not MIN_T <= len(K) <= MAX_T or not KMIN <= o['price'] <= KMAX: continue
        T = []
        for y in K:
            x = (y.get('specifiers') or {}).get('total'); k = y['marketLineName'].replace('  ', ' '), y['oddName'].lower(), x
            if k not in pam:
                t, p = typ(k[0], k[1], x, H, A), S.get(k)
                if t and p: p += min(.02, max(-.05, (sum(map(t[1], M)) / len(M) - p) / 2)); t = None if rzadko(t[0], t[1], p) else (t[0].replace(H, h).replace(A, a), t[1], p)
                pam[k] = t if p else None
            T.append(pam[k])
        if None in T or any(p >= .985 for _, _, p in T) or len({grupa(t) for t, _, _ in T}) < 2: continue  # typ, który i tak zawsze wchodzi, tylko udaje dodatkowy
        z = lacznie(M, [f for _, f, _ in T], [p for _, _, p in T]); k = o['price']; out.append((k, min(MAXW / k, (z + MARZA / k) / 2), [t for t, _, _ in T], [round(p, 3) for _, _, p in T], z))
    return out


def mecze(now, godzin=72):
    """Mecze z ofertą i gotowymi zestawami: {klucz: (liga, kod ESPN, id ESPN, dzień, godzina, gosp., gość, zestawy)}"""
    w, sb, pi = modul('wlasne'), modul('sb_tasiemki'), modul('pilka'); w.GODZIN = godzin; HI = historia(); SEZ, NZ, ES, out = {}, {}, {}, {}
    for c, d, t, h, a, det in w.oferta(sb, now + timedelta(minutes=45)):
        if c not in LIGI: continue
        if c not in SEZ:
            R = list(csv.DictReader(open(os.path.join(HERE, '..', 'kursy', 'fd', 'mmz4281_2627_%s.csv' % c), encoding='utf-8-sig', errors='replace'))); NZ[c] = {r['HomeTeam'] for r in R if r.get('HomeTeam')}; SEZ[c] = []
            for r in R:
                try: SEZ[c].append((r['HomeTeam'], r['AwayTeam'], {k: tuple(sum(int(float(r[x])) for x in K) for K in Q) for k, Q in KOL.items()}))
                except (KeyError, ValueError, TypeError): pass
        H, A = pi.nazwa(h, NZ[c]), pi.nazwa(a, NZ[c])
        if not H or not A: print('  nieznana drużyna:', h, '–', a); continue
        Z = zestawy(det, h, a, HI, ([q for x, _, q in SEZ[c] if x == H], [q for _, x, q in SEZ[c] if x == A]))
        if not Z: continue
        if (c, d) not in ES: ES[c, d] = w.espn_f(w.LIGI2[c][2], d)
        e = next((e for e in ES[c, d] if pi.nazwa(e[1], NZ[c]) == H and pi.nazwa(e[2], NZ[c]) == A), None)
        if not e: print('  nie ma w ESPN, więc nie do rozliczenia:', h, '–', a); continue
        l = w.LIGI2[c]; out['|'.join((d, h, a))] = (l[1] + ' - ' + l[0], l[2], e[0], d, t, h, a, Z)
    return out


def wybierz(K, ile, kurs, zwyn=0):
    """Dokładnie `ile` meczów o łącznym kursie od 0,95 do 1,12 docelowego, w tym co najmniej `zwyn` z typem na wynik; największa szansa razy kurs. K: {klucz: [zestawy]}"""
    lo, hi = math.log(kurs * .95), math.log(kurs * 1.12); D = {(0, 0, 0): (0., 0., ())}; wyn = lambda z: any(grupa(t) == 'wynik' for t in z[2])
    for m, L in K.items():
        N = dict(D)
        for (c, r, _), (v, s, W) in D.items():
            if c == ile: continue
            for z in L:
                s2 = s + math.log(z[0]); v2 = v + math.log(z[0] * z[1]); q = (c + 1, min(zwyn, r + wyn(z)), round(s2 * 60))
                if s2 <= hi and (q not in N or v2 > N[q][0]): N[q] = (v2, s2, W + ((m, z),))
        D = N
    B = [x for (c, r, _), x in D.items() if c == ile and r == zwyn and x[1] >= lo]
    return max(B)[2] if B else ()


def uloz(now, html=''):
    """Nowe tasiemki {20: [...], 50: [...], 100: [...]} w zapisie aplikacji, mecze się nie powtarzają. Typ to „A + B + C”, kurs i szansa dotyczą całego zestawu, jedenaste pole to szanse pojedynczych typów"""
    N = re.search(r'/\*NAU\*/const NAU=(\[.*?\]);', html, re.S); N = json.loads(N[1]) if N else []
    nau = lambda d: next((x['r'] for x in reversed(N) if x['od'] <= d), {}).get('f|bet builder', 1)
    M = mecze(now); K = {k: sorted(((z[0], z[1] * nau(x[3])) + z[2:] for z in x[7]), key=lambda z: -z[0] * z[1]) for k, x in M.items()}; T, E = {}, {}
    for kurs, ile in ILE.items():
        W = wybierz(K, ile, kurs, ZWYN[kurs]) or wybierz(K, ile, kurs); T[str(kurs)] = []
        for m, (k, p, t, q, _) in W:
            x = M[m]; del K[m]; E[m] = [x[1], x[2]]; T[str(kurs)].append(['f', x[3], x[4], x[0], x[5], x[6], ' + '.join(t), k, round(p, 3), 1, q])
        T[str(kurs)].sort(key=lambda l: (l[1], l[2], l[4]))
    return {'id': now.strftime('%Y-%m-%dT%H:%M'), 'kiedy': now.strftime('%d.%m, %H:%M'), 'kursy': now.strftime('%d.%m, %H:%M'), 'n': len(M), 'bb': 1, 'e': E, 't': T}


def wynik(kod, i):
    """Wynik meczu z ESPN po numerze: {s, c, k, so}; None, gdy mecz trwa; bez c, k i so, gdy ESPN nie ma statystyk"""
    s = modul('wlasne').gx('https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s' % (kod, i)); c = s['header']['competitions'][0]
    if not c['status']['type']['name'].startswith(('STATUS_FULL_TIME', 'STATUS_FINAL')): return None
    S = {z['homeAway']: z for z in c['competitors']}; B = {t['team']['id']: {z['name']: float(z['displayValue']) for z in t.get('statistics', []) if re.fullmatch(r'[\d.]+', z.get('displayValue') or '')} for t in s.get('boxscore', {}).get('teams', [])}
    H, A = (B.get(S[z]['team']['id'], {}) for z in ('home', 'away')); f = {'s': [int(S[z]['score']) for z in ('home', 'away')]}; g = lambda *n: [int(sum(z.get(x, 0) for x in n)) for z in (H, A)]
    if sum(g('wonCorners')): f.update({'c': g('wonCorners'), 'k': g('yellowCards', 'redCards'), 'so': g('shotsOnTarget')})
    return f


if __name__ == '__main__':
    T = uloz(datetime.now(PL)); print('Mecze z gotowymi bet builderami:', T['n'])
    for k, L in T['t'].items():
        o = math.prod(l[7] for l in L); p = math.prod(l[8] for l in L); print('Kurs %s: %d meczów, łączny kurs %.2f, siada ok. 1 na %.0f, ze 100 zł wraca średnio %.0f zł' % (k, len(L), o, 1 / p, 100 * o * p) if L else 'Kurs %s: nie da się ułożyć' % k)
        for l in L: print('   %s %s %-22s %s – %s: %s | %.2f | %.0f%% %s' % (l[1][8:] + '.' + l[1][5:7], l[2], l[3], l[4], l[5], l[6], l[7], 100 * l[8], l[10]))
