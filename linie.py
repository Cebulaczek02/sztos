#!/usr/bin/env python3
"""Sztos: prawdziwe linie Superbetu dla meczów z analizą. Wywołuje je sb_tasiemki.py.

Do każdej analizy (pole an) wpisuje lm:/*L*/[[rynek,[[typ,kurs,szansa]]]]/*E*/. Od 28.12.2026 kupony dnia, kupony meczu i tasiemki biorą typy wyłącznie stąd,
więc na kuponie nie ma linii, której bukmacher nie wystawia. Po rozpoczęciu meczu lm już się nie zmienia (rozliczenia zostają takie same).
Szansa = kurs bez marży. Rynki są połączone w grupy (wynik, gole, rożne, kartki, celne), z grupy na kupon trafia najwyżej jeden typ z meczu,
bo typy z jednej grupy często zawierają się w sobie. Rożne, kartki i celne strzały: tylko kurs od 1,20, bo niższych linii aplikacja bukmachera często nie pokazuje.
"""
import json, re, unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
import importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


OD, MIN_K, MIN_ST = '2026-12-28', 1.10, 1.20
P = lambda x: str(x).replace('.', ',')
nrm = lambda x: re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFD', x.lower().replace('ł', 'l').replace('ø', 'o').replace('đ', 'd')).encode('ascii', 'ignore').decode()).strip()
TA = {'atletico madryt': 'atletico madrid', 'real madryt': 'real madrid', 'inter mediolan': 'inter', 'as roma': 'roma', 'ac milan': 'milan', 'bayern monachium': 'bayern', 'olympique marsylia': 'marseille'}


def ta_sama(x, y, nba):
    x, y = nrm(x), nrm(y)
    if nba:
        return x.split()[-1] == y.split()[-1]
    x, y = TA.get(x, x), TA.get(y, y)
    return x == y or set(x.split()) <= set(y.split()) or set(y.split()) <= set(x.split())


def pary(od, lab, shin=False):
    by, r = {}, []
    for o in od:
        by.setdefault(o.get('specialBetValue'), {})[o['name'].split()[0]] = o
    for k, v in by.items():
        if set(v) == {'powyżej', 'poniżej'} and re.fullmatch(r'[\d.]+', k or ''):
            q = [1 / o['price'] for o in v.values()]; q = modul('sb_tasiemki').bez_marzy([o['price'] for o in v.values()]) if shin else [x / sum(q) for x in q]
            r += [[lab(n == 'powyżej', P(k)), o['price'], x] for (n, o), x in zip(v.items(), q)]
    return r


def pilka(d, h, a, gracze):
    """Rynki meczu piłkarskiego: [[grupa, [[typ, kurs, szansa]]]]"""
    H, A = d['matchName'].split('·')[:2]
    od = [o for o in d['odds'] if o.get('status') == 'active' and ';' not in o['marketName']]
    g = lambda n: [o for o in od if o['marketName'] == n]
    W, m = [], g('Mecz')
    if len(m) == 3:
        p = dict(zip([o['name'] for o in m], modul('sb_tasiemki').bez_marzy([o['price'] for o in m])))
        W = [['Wygrana ' + (h if n == '1' else a), o['price'], p[n]] for o in m for n in [o['name']] if n in '12']
        N = {'1X': (h + ' nie przegra (1X)', '1X'), 'X2': (a + ' nie przegra (X2)', 'X2'), '12': ('Ktoś wygra (12)', '12')}
        W += [[N[o['name']][0], o['price'], sum(p.get(c, 0) for c in N[o['name']][1])] for o in g('Podwójna szansa') if o['name'] in N]
    ud = lambda u: 'Powyżej ' if u else 'Poniżej '
    Gl = pary(g('Liczba goli'), lambda u, k: ud(u) + k + ' gola', True)
    for t, x in ((H, h), (A, a)):
        Gl += [z for z in pary(g(t + ' - liczba goli'), lambda u, k: {'0,5': x + (' strzeli gola' if u else ' nie strzeli gola'), '1,5': x + (' strzeli 2+ gole' if u else ' strzeli najwyżej 1 gola')}.get(k)) if z[0]]
    b = g('Obie drużyny strzelą')
    if len(b) == 2:
        s = sum(1 / o['price'] for o in b); Gl += [['Obie drużyny strzelą' if o['name'].lower().startswith('tak') else 'Nie obie strzelą', o['price'], 1 / o['price'] / s] for o in b]
    st = lambda wz, co, kto='': pary(g(wz), lambda u, k: (kto + ': ' + ud(u).lower() if kto else ud(u)) + k + ' ' + co)
    R = st('Liczba rzutów rożnych', 'rzutów rożnych') + st(H + ' - liczba rzutów rożnych', 'rzutów rożnych', h) + st(A + ' - liczba rzutów rożnych', 'rzutów rożnych', a)
    K = st('Liczba kartek', 'kartek')
    C = st('Liczba celnych strzałów - ' + H, 'celnych strzałów', h) + st('Liczba celnych strzałów - ' + A, 'celnych strzałów', a)
    Z = []
    for o in g('Zawodnik - liczba celnych strzałów'):
        q = re.match(r'(.+) - powyżej ([01])\.5$', o['name'])
        n = q and next((x for x in gracze if set(nrm(x).split()) == set(nrm(q[1]).split())), None)
        if n:
            i = int(q[2]); wl = gracze[n][i]; ryn = .93 / o['price']
            if wl >= ryn - .02:  # bierzemy tylko, gdy nasze liczby nie są gorsze od kursu; szansa: średnia z obu
                Z.append([n + (': 1+ celny strzał' if i == 0 else ': 2+ celne strzały'), o['price'], (wl + ryn) / 2])
    f = lambda L, mk, lo=.3: sorted([[t, o, round(p, 3)] for t, o, p in L if o >= mk and lo <= p <= .92], key=lambda x: -x[2])
    return [[n, L] for n, L in (('Wynik', f(W, MIN_K)), ('Gole', f(Gl, MIN_K)), ('Rożne', f(R, MIN_ST)), ('Kartki', f(K, MIN_ST)), ('Celne', f(C, MIN_ST) + f(Z, MIN_ST, .45))) if L]


def kosz(mk, H, A, h, a):
    G = {}
    for n, L in mk:
        G.setdefault('Punkty' if n == 'Punkty' else 'Zwycięzca', []).extend([t.replace(H, h).replace(A, a), o, p] for t, o, p in L if o >= MIN_K)
    return [[n, sorted(L, key=lambda x: -x[2])] for n, L in G.items() if L]


def wpisz(s, E, build, now):
    """E: [(wydarzenie ze szczegółami, wiersz z build() albo None)]. Zwraca aplikację z polami lm i listę opisów."""
    wy, st = modul('wyniki'), modul('strzelcy'); sez, rap = {}, []
    mecze = [(m[0], m[1], m[3], m[4], 'f', m[2]) for m in re.findall(r"\{d:'(\d{4}-\d\d-\d\d)',time:'(\d\d:\d\d)',l:'([^']+)',v:(?:'[^']*'|\"[^\"]*\"),h:'([^']+)',a:'([^']+)',an:\{", s)]
    mecze += [(d, t, h, a, 'b', 'NBA') for d, t, h, a, an in wy.matches(s) if an]
    for d, t, h, a, sp, l in mecze:
        if d < OD or datetime.strptime(d + t, '%Y-%m-%d%H:%M').replace(tzinfo=ZoneInfo('Europe/Warsaw')) <= now:
            continue
        hit = next(((e, r) for e, r in E if r and r[0] == sp and r[1] == d and ta_sama(r[4], h, sp == 'b') and ta_sama(r[5], a, sp == 'b') and (sp == 'f' or r[3].endswith('NBA'))), None)
        if not hit:
            rap.append('UWAGA: nie ma w ofercie Superbetu: %s %s – %s (nie wejdzie do kuponów)' % (d, h, a)); continue
        e, r = hit
        if sp == 'b':
            L = kosz(r[6], r[4], r[5], h, a)
        else:
            gr = {}
            if wy.LG.get(l) in ('eng.1', 'esp.1', 'ita.1', 'ger.1', 'fra.1'):
                if l not in sez:
                    sez[l] = st.sezon(wy.LG[l], now)
                T = {x[0] for q in sez[l] for x in q['T'].values()}
                zn = lambda x: wy.ALIAS.get(x) if wy.ALIAS.get(x) in T else next((y for y in T if ta_sama(x, y, False)), None)
                if zn(h) and zn(a):
                    gr = st.szanse(sez[l], zn(h), zn(a))
                else:
                    rap.append('UWAGA: nieznana drużyna w ESPN: %s – %s (dopisz do ALIAS w wyniki.py)' % (h, a))
                k = s.index("time:'%s',l:'%s'" % (t, l), s.index("h:'%s',a:'%s'" % (h, a)) - 200); inj = nrm(' '.join(re.findall(r'inj:(\[\[.*?\]\]),', s[k:k + 9000])[:1]))
                gr = {n: v for n, v in gr.items() if nrm(n).split()[-1] not in inj.split()}  # kontuzjowanych i niepewnych nie bierzemy
            L = pilka(e, h, a, gr)
            rap.append('%s – %s: %s; piłkarze: %s' % (h, a, ', '.join('%s %d' % (n, len(x)) for n, x in L), '; '.join('%s %.2f (%.0f%%, celny w %d z %d meczów)' % (x[0], x[1], x[2] * 100, gr[x[0].split(':')[0]][4], gr[x[0].split(':')[0]][2]) for n, z in L for x in z if x[0].split(':')[0] in gr) or 'brak'))
        js = 'lm:/*L*/' + json.dumps(L, ensure_ascii=False, separators=(',', ':')) + '/*E*/,'
        i = re.search((r"\{d:'%s',time:'%s'[^\n]*?h:'%s',a:'%s',an:\{" if sp == 'f' else r"b\('%s','%s',['\"]%s['\"],['\"]%s['\"][^\n]*?an:\{") % tuple(map(re.escape, (d, t, h, a))), s).end()
        j = s.index('ph:', i); czesc = re.sub(r'lm:/\*L\*/.*?/\*E\*/,', '', s[i:j], flags=re.S); s = s[:i] + czesc + js + s[j:]
    return s, rap
