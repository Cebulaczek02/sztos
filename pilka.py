#!/usr/bin/env python3
"""Sztos: liczby do analiz piłkarskich (5 lig). Uruchamia go druzyny.py; sam: python3 -I pilka.py --test

Dane: football-data.co.uk (wyniki, xG, strzały, rożne, kartki, faule i średnie kursy bukmacherów, dwa sezony). Aktualizowane ok. 2 razy w tygodniu.
Co z czego, bo tak wypadło w sprawdzianie na rozegranych meczach (26.12.2026):
- szanse 1/X/2 i gole: średnie kursy bez marży. Na 1505 meczach były lepsze od każdego modelu, a dokładanie modelu tylko je psuło;
- rożne, celne strzały, kartki, faule: ocena drużyn połączona z siłą z kursów. Na 1651 meczach wyraźnie lepsze od średniej ligi;
- xG i gole dają ocenę ataku i obrony do opisu w analizie.
"""
import csv, io, json, math, os, re, sys, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

LIGI = {'E0': 'Premier League', 'SP1': 'La Liga', 'I1': 'Serie A', 'D1': 'Bundesliga', 'F1': 'Ligue 1'}
URL = 'https://football-data.co.uk/'
HL, K = 240, 8
# (kolumny gosp./gość, waga oceny drużyn, wpływ siły z kursów, poprawka średniej, rozrzut na drużynę)
STAT = {'Rzuty rożne': ('HC', 'AC', .5, .4, 1.0), 'Strzały celne': ('HST', 'AST', .5, .4, 1.03), 'Faule': ('HF', 'AF', 1, 0, .98), 'Kartki': ('HY', 'AY', .5, -.1, .99)}
P = lambda k, l: math.exp(-l) * l ** k / math.factorial(k)
lg = lambda x: math.log(max(1e-9, x))


def csvy(sciezka):
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(URL + sciezka, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read()
            return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig', 'replace'))))
        except OSError:
            if i == 2: raise
            time.sleep(2)


def f(r, k):
    try: return float(r[k])
    except (KeyError, ValueError, TypeError): return None


def para(r, a, b):
    x = (f(r, a), f(r, b)); return None if None in x else x


def dane(now):
    """{liga: rozegrane mecze}, nadchodzące mecze z kursami"""
    y = now.year % 100 - (now.month < 7); S = ['%02d%02d' % (y - 1, y), '%02d%02d' % (y, y + 1)]
    with ThreadPoolExecutor(5) as ex:
        R = list(ex.map(lambda x: csvy('mmz4281/%s/%s.csv' % x), [(s, l) for l in LIGI for s in S])); N = csvy('fixtures.csv')
    out = {}
    for i, l in enumerate(LIGI):
        out[l] = sorted((dict(r, t=datetime.strptime(r['Date'], '%d/%m/%Y')) for r in R[2 * i] + R[2 * i + 1] if r.get('FTHG')), key=lambda r: r['t'])
    return out, [r for r in N if r.get('Div') in LIGI]


def ucz(R, now):
    """Siła zdobywania i oddawania (gole, rożne...) względem średniej ligi. R: [(data, gosp., gość, (x, y))]"""
    R = [(.5 ** ((now - t).days / HL), h, a, y) for t, h, a, y in R if y]
    s = sum(r[0] for r in R); mh, ma = (sum(r[0] * r[3][i] for r in R) / s for i in (0, 1))
    T = {x for r in R for x in r[1:3]}; A = dict.fromkeys(T, 1.); B = dict.fromkeys(T, 1.); pr = K * (mh + ma) / 2
    for _ in range(15):
        for X, Y, at in ((A, B, 1), (B, A, 0)):
            n = dict.fromkeys(T, pr); v = dict.fromkeys(T, pr)
            for w, h, a, y in R:
                for p, q, g, m in ((h, a, y[0], mh), (a, h, y[1], ma)):
                    t, o = (p, q) if at else (q, p); v[t] += w * g; n[t] += w * m * Y[o]
            for t in T: X[t] = v[t] / n[t]
    return mh, ma, A, B


def macierz(lh, la):
    S = [[P(i, lh) * P(j, la) for j in range(10)] for i in range(10)]; r = -.05
    S[0][0] *= 1 - lh * la * r; S[0][1] *= 1 + lh * r; S[1][0] *= 1 + la * r; S[1][1] *= 1 - r
    z = sum(map(sum, S)); return [[x / z for x in w] for w in S]


def x12(S):
    I = range(10); return [sum(S[i][j] for i in I for j in I if c(i, j)) for c in (lambda i, j: i > j, lambda i, j: i == j, lambda i, j: i < j)], 1 - sum(S[i][j] for i in range(3) for j in range(3) if i + j < 3)


def bez_marzy(o):
    """Metoda Shina: na 25 984 meczach z 13 sezonów dokładniejsza od zwykłego podziału marży, który zaniżał szanse faworytów (28.12.2026)"""
    q = [1 / x for x in o]; s = sum(q); lo, hi = 0., .3; g = lambda z: [((z * z + 4 * (1 - z) * x * x / s) ** .5 - z) / (2 * (1 - z)) for x in q]
    for _ in range(40):
        z = (lo + hi) / 2
        if sum(g(z)) > 1: lo = z
        else: hi = z
    q = g(z); s = sum(q); return [x / s for x in q]


def z_kursow(r):
    """Średnie kursy -> szanse bez marży, szansa na ponad 2,5 gola i oczekiwane gole obu drużyn"""
    o = [f(r, 'Avg' + k) for k in 'HDA']
    if None in o: return None
    m = bez_marzy(o); u = para(r, 'Avg>2.5', 'Avg<2.5'); u = bez_marzy(u)[0] if u else .53
    T, D = 2.7, 0.; g = lambda: (max(.15, (T + D) / 2), max(.15, (T - D) / 2))
    for _ in range(40):
        w, z = x12(macierz(*g())); a, b = z - u, w[0] - w[2] - m[0] + m[2]
        if abs(a) + abs(b) < 1e-4: break
        T = min(5.5, max(1.2, T - a / .22)); D = min(T - .3, max(.3 - T, D - b / .36))
    return m, u, g(), o


def sygnal(r):  # atak i obrona: 70% xG, 30% gole; gdy nie ma xG, same gole
    g, x = para(r, 'FTHG', 'FTAG'), para(r, 'HxG', 'AxG'); return tuple(.7 * b + .3 * a for a, b in zip(g, x)) if x else g


def staty(Z, h, a, lam):
    out = {}
    for n, (_x, _y, u, e, s) in STAT.items():
        mh, ma, A, B = Z[n]; b = (mh, ma); p = (mh * A.get(h, 1) * B.get(a, 1), ma * A.get(a, 1) * B.get(h, 1)); q = lam or (1, 1)
        out[n] = [s * p[i] ** u * b[i] ** (1 - u) * (q[i] / q[1 - i]) ** (e / 2) for i in (0, 1)]
    return out


nrm = lambda x: re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFD', x.lower().replace('ł', 'l').replace('ø', 'o')).encode('ascii', 'ignore').decode()).strip()
INNE = {'manchester city': 'Man City', 'manchester united': 'Man United', 'nottingham forest': "Nott'm Forest", 'newcastle united': 'Newcastle', 'wolverhampton wanderers': 'Wolves', 'wolverhampton': 'Wolves',
        'atletico madryt': 'Ath Madrid', 'atletico madrid': 'Ath Madrid', 'atletico': 'Ath Madrid', 'athletic bilbao': 'Ath Bilbao', 'athletic club': 'Ath Bilbao', 'real madryt': 'Real Madrid', 'real sociedad': 'Sociedad', 'real betis': 'Betis',
        'rayo vallecano': 'Vallecano', 'espanyol': 'Espanol', 'celta vigo': 'Celta', 'deportivo la coruna': 'La Coruna', 'inter mediolan': 'Inter', 'ac milan': 'Milan', 'as roma': 'Roma', 'hellas werona': 'Verona', 'hellas verona': 'Verona',
        'bayern monachium': 'Bayern Munich', 'bayern': 'Bayern Munich', 'borussia dortmund': 'Dortmund', 'bayer leverkusen': 'Leverkusen', 'rb lipsk': 'RB Leipzig', 'borussia monchengladbach': "M'gladbach", 'eintracht frankfurt': 'Ein Frankfurt',
        'fc koln': 'FC Koln', 'kolonia': 'FC Koln', 'mainz 05': 'Mainz', 'union berlin': 'Union Berlin', 'fc st pauli': 'St Pauli', 'hamburger sv': 'Hamburg', 'schalke 04': 'Schalke 04',
        'paris saintgermain': 'Paris SG', 'psg': 'Paris SG', 'olympique marsylia': 'Marseille', 'olympique lyon': 'Lyon', 'marsylia': 'Marseille', 'saintetienne': 'St Etienne', 'nicea': 'Nice'}


def nazwa(x, T):
    n = nrm(x)
    if INNE.get(n) in T: return INNE[n]
    N = {nrm(t): t for t in T}
    if n in N: return N[n]
    k = [t for m, t in N.items() if set(m.split()) <= set(n.split()) or set(n.split()) <= set(m.split())]
    return k[0] if len(k) == 1 else None


def forma(G, t, ile=6):
    out = []
    for r in [r for r in G if t in (r['HomeTeam'], r['AwayTeam'])][-ile:]:
        d = r['HomeTeam'] == t; g, x = para(r, 'FTHG', 'FTAG'), para(r, 'HxG', 'AxG'); g, x = (g, x) if d else (g[::-1], x and x[::-1])
        out.append('%s %d:%d%s %s' % ('d' if d else 'w', g[0], g[1], ' (xG %.1f:%.1f)' % x if x else '', r['AwayTeam' if d else 'HomeTeam']))
    return ', '.join(out)


def przedzial(m, fi):
    """Zakres, w którym wartość mieści się w ok. 80% meczów (fi = ile razy większy rozrzut niż w rozkładzie Poissona)"""
    n = m / (fi - 1) if fi > 1 else 0; c, k, lo = 0., 0, None
    while True:
        c += math.exp(math.lgamma(k + n) - math.lgamma(n) - math.lgamma(k + 1) - n * math.log(fi) + k * math.log(1 - 1 / fi)) if n else P(k, m)
        if lo is None and c >= .1: lo = k
        if c >= .9: return [lo, k]
        k += 1


def bilans(R, t):
    """[mecze, punkty na mecz, gole strzelone, stracone, xG, xG rywali] z podanych meczów"""
    g = [(para(r, 'FTHG', 'FTAG'), para(r, 'HxG', 'AxG'), r['HomeTeam'] == t) for r in R]
    if not g: return None
    o = lambda x, d: x if d else x[::-1]; G = [o(a, d) for a, _, d in g]; X = [o(b, d) for _, b, d in g if b]; sr = lambda A, i: round(sum(x[i] for x in A) / len(A), 2)
    return [len(G), round(sum(3 if a > b else a == b for a, b in G) / len(G), 2), sr(G, 0), sr(G, 1)] + ([sr(X, 0), sr(X, 1)] if X else [None, None])


def liczby(g, H, Y, S, st, r, kiedy):
    """Dokładne liczby do karty w analizie (pole lic w an)"""
    I = range(10); suma = lambda c: round(100 * sum(S[i][j] for i in I for j in I if c(i, j)))
    sez = [x for x in g if x['t'] > kiedy - timedelta(days=200) and x['t'] >= datetime(kiedy.year - (kiedy.month < 7), 7, 1)]
    ma = lambda t: [x for x in sez if t in (x['HomeTeam'], x['AwayTeam'])]
    o = {'w': [['%d:%d' % (i, j), round(100 * p, 1)] for p, i, j in sorted(((S[i][j], i, j) for i in I for j in I), reverse=True)[:6]],
         'g': [suma(lambda i, j: i + j > 1), suma(lambda i, j: i + j > 2), suma(lambda i, j: i + j > 3), suma(lambda i, j: i and j), suma(lambda i, j: not j), suma(lambda i, j: not i)],
         'd': [bilans([x for x in sez if x['HomeTeam'] == H], H), bilans([x for x in sez if x['AwayTeam'] == Y], Y)],
         'f': [bilans(ma(H)[-6:], H), bilans(ma(Y)[-6:], Y)],
         'z': [[n, *(przedzial(v, fi) for v in st[n])] for n, fi in (('Rzuty rożne', 1.4), ('Strzały celne', 1.12), ('Kartki', 1.0))],
         'o': [(kiedy.date() - ma(t)[-1]['t'].date()).days if ma(t) else None for t in (H, Y)], 'dane': max(x['t'] for x in g).strftime('%d.%m')}
    s = r and r.get('Referee')
    if s:
        q = [sum(para(x, 'HY', 'AY')) for x in g if x.get('Referee') == s and para(x, 'HY', 'AY')]; w = [sum(para(x, 'HY', 'AY')) for x in g if para(x, 'HY', 'AY')]
        if len(q) >= 8: o['s'] = [s, len(q), round(sum(q) / len(q), 1), round(sum(w) / len(w), 1)]
    return o


def superbet(d, H, Y, T):
    """Kursy Superbetu z ostatniego sb_tasiemki.py, gdy football-data nie ma jeszcze średnich"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lamaki-kursy.json')
    for x in json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []:
        if x[0] == d and nazwa(x[3], T) == H and nazwa(x[4], T) == Y:
            m, g = ({o[0]: o[2] for o in x[5].get(k, [])} for k in ('Mecz', 'Liczba goli'))
            if len(m) == 3: return {'AvgH': m['1'], 'AvgD': m['X'], 'AvgA': m['2'], 'Avg>2.5': g.get('powyżej 2.5'), 'Avg<2.5': g.get('poniżej 2.5'), 'sb': 1}


def raport(L, now, wynik=None):
    """L: [sport, dzień, godzina, liga, gosp., gość, [ph,pd,pa] albo None]"""
    G, N = dane(now); teraz = now.replace(tzinfo=None); Z = {}
    print('Piłka: statystyki do meczów z', max(r['t'] for g in G.values() for r in g).strftime('%d.%m.%Y'), '(football-data.co.uk). Nie zna kontuzji ani składów.')
    for _s, d, t, l, h, a, an in L:
        k = next((c for c, n in LIGI.items() if n == l or l.endswith(' - ' + n)), None); T = {x for r in G[k] for x in (r['HomeTeam'], r['AwayTeam'])} if k else ()
        H, Y = nazwa(h, T), nazwa(a, T)
        if not H or not Y: print('  brak danych (inne rozgrywki albo nieznana nazwa: dopisz ją do INNE w pilka.py):', l, h, '–', a); continue
        if k not in Z:
            z = lambda f_: ucz([(r['t'], r['HomeTeam'], r['AwayTeam'], f_(r)) for r in G[k]], teraz)
            Z[k] = dict({n: z(lambda r, v=v: para(r, v[0], v[1])) for n, v in STAT.items()}, gra=z(sygnal))
        r = next((r for r in N if r['HomeTeam'] == H and r['AwayTeam'] == Y), None)
        if not r or not z_kursow(r): r = superbet(d, H, Y, T) or r
        q = z_kursow(r) if r else None
        gra = Z[k]['gra']; own = (gra[0] * gra[2][H] * gra[3][Y], gra[1] * gra[2][Y] * gra[3][H]); lam = q[2] if q else own; S = macierz(*lam); w, o25 = x12(S)
        if q: w, o25 = q[0], q[1]
        st = staty(Z[k], H, Y, lam); fav = w.index(max(w)) if max(w) >= .5 else None  # przy wyraźnym faworycie wynik ma być zgodny z jego wygraną
        wyn = max((S[i][j], i, j) for i in range(6) for j in range(6) if fav is None or (i > j) - (i < j) == 1 - fav)[1:]
        print('  %s %s %s – %s: ph:%.0f,pd:%.0f,pa:%.0f, przewidywany wynik %d:%d%s' % (d[5:], t, h, a, w[0] * 100, w[1] * 100, w[2] * 100, *wyn, ' | w aplikacji %s' % '/'.join(map(str, an)) if an else ''))
        print('      źródło szans: %s; powyżej 2,5 gola %.0f%%; same wyniki i xG dałyby %.0f/%.0f/%.0f%s' % (('kursy Superbetu' if r.get('sb') else 'średnie kursy') + ' %.2f / %.2f / %.2f' % tuple(q[3]) if q else 'MODEL (brak kursów: szanse mniej pewne)', o25 * 100, *[x * 100 for x in x12(macierz(*own))[0]], '; sędzia ' + r['Referee'] if r and r.get('Referee') else ''))
        print('      st:[["Gole", %.2f, %.2f], %s]' % (*lam, ', '.join('["%s", %.1f, %.1f]' % (n, *v) for n, v in st.items())))
        if wynik is not None: wynik['|'.join((d, h, a))] = liczby(G[k], H, Y, S, st, r, datetime.strptime(d, '%Y-%m-%d'))
        for n, x in ((h, H), (a, Y)): print('      %s: tworzy x%.2f średniej ligi, pozwala rywalom na x%.2f; rożne x%.2f; ostatnie: %s' % (n, gra[2][x], gra[3][x], Z[k]['Rzuty rożne'][2][x], forma(G[k], x)))


def test(now, dni=100):
    G, _ = dane(now); n = 0; e = [0.] * 3; s = {k: [0., 0.] for k in STAT}
    for g in G.values():
        d0 = None
        for i, r in enumerate(g):
            if r['t'] < now.replace(tzinfo=None) - timedelta(days=dni): continue
            q = z_kursow(r)
            if not q: continue
            if r['t'] != d0:
                d0 = r['t']; H = [x for x in g[:i] if x['t'] < d0]; z = lambda f_: ucz([(x['t'], x['HomeTeam'], x['AwayTeam'], f_(x)) for x in H], d0); M = z(sygnal); Z = {k: z(lambda x, v=v: para(x, v[0], v[1])) for k, v in STAT.items()}
            h, a = r['HomeTeam'], r['AwayTeam']; w = x12(macierz(M[0] * M[2].get(h, .85) * M[3].get(a, 1.15), M[1] * M[2].get(a, .85) * M[3].get(h, 1.15)))[0]; y = para(r, 'FTHG', 'FTAG'); k = 0 if y[0] > y[1] else 1 if y[0] == y[1] else 2
            n += 1; e[0] -= lg(q[0][k]); e[1] -= lg(w[k]); e[2] += q[0][k] == max(q[0])
            for m, v in staty(Z, h, a, q[2]).items():
                p = para(r, *STAT[m][:2])
                if p:
                    for j in (0, 1): s[m][0] += abs(p[j] - v[j]) / 2; s[m][1] += abs(p[j] - Z[m][j]) / 2
    print('Piłka, ostatnie %d dni, %d meczów. Błąd szans (mniej = lepiej): kursy %.4f, własny model %.4f; faworyt kursów wygrał w %.0f%%' % (dni, n, e[0] / n, e[1] / n, e[2] / n * 100))
    print('  średni błąd na drużynę (nasz / średnia ligi):', ', '.join('%s %.2f / %.2f' % (k, v[0] / n, v[1] / n) for k, v in s.items()))


if __name__ == '__main__':
    if '--test' in sys.argv: test(datetime.now())
    else: sys.exit(__doc__)
