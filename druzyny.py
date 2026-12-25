#!/usr/bin/env python3
"""Sztos: uczenie się, jak gra każda drużyna. Liczone od nowa z prawdziwych wyników (publiczne dane ESPN).

  python3 -I druzyny.py ../index.html 2026-12-26 2026-12-27   # ocena drużyn i przewidywanie meczów z aplikacji z tych dni
  python3 -I druzyny.py --test                                # sprawdzian: przewiduje rozegrane mecze, znając tylko wcześniejsze

Każda drużyna ma siłę ataku i obrony względem ligi, z poprawką na siłę rywali. Nowsze mecze ważą więcej.
NBA: do tego własny parkiet i mecz dzień po dniu. Piłka: liczy pilka.py (xG, strzały, rożne, kartki i kursy z dwóch sezonów).
Skrypt nie zna kontuzji, składów ani motywacji. To punkt wyjścia do analizy, a nie gotowy typ. Niczego nie zapisuje w aplikacji.
"""
import gzip, importlib.util, json, math, os, re, sys, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

PL = ZoneInfo('Europe/Warsaw')
_sp = importlib.util.spec_from_file_location('pilka', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pilka.py'))
pilka = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(pilka)
# Ustawienia wybrane sprawdzianem (--test): HL = po ilu dniach mecz waży połowę, K = ostrożność (ile „średnich” meczów dokładamy)
NBA = {'HL': 60, 'K': 12}
lg = lambda x: math.log(min(1 - 1e-6, max(1e-6, x)))


def pobierz(sciezka, mies):
    u = 'https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s&limit=600' % (sciezka, mies)
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read()
            return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b).get('events', [])
        except OSError:
            if i == 2:
                raise
            time.sleep(2)


def mecze(sciezka, miesiace):
    """[(czas, gospodarz, gość, pkt gosp., pkt gościa)] tylko zakończone; bez meczów towarzyskich i All-Star."""
    with ThreadPoolExecutor(6) as ex:
        ev = [e for l in ex.map(lambda m: pobierz(sciezka, m), miesiace) for e in l]
    out = {}
    for e in ev:
        c = e['competitions'][0]
        typ = (c.get('type') or {}).get('abbreviation')
        if not e['status']['type'].get('completed') or (e.get('season') or {}).get('type') == 1 or typ == 'ALLSTAR':
            continue
        t = {x['homeAway']: x for x in c['competitors']}
        a, b = float(t['home']['score']), float(t['away']['score'])
        if 'basketball' in sciezka:  # dogrywka zawyża punkty, więc przeliczamy na 48 minut
            n = max(4, len(t['home'].get('linescores') or []), e['status'].get('period') or 4)
            a, b = a * 48 / (48 + 5 * (n - 4)), b * 48 / (48 + 5 * (n - 4))
        out[e['id']] = (datetime.fromisoformat(e['date'].replace('Z', '+00:00')), t['home']['team']['displayName'], t['away']['team']['displayName'], a, b)
    return sorted(out.values())


def miesiace(ile, now):
    y, m, r = now.year, now.month, []
    for _ in range(ile):
        r.append('%d%02d' % (y, m)); m -= 1
        if not m:
            y, m = y - 1, 12
    return r


wczoraj = lambda G, team, t: any(team in g[1:3] and 0 < (t - g[0]).total_seconds() < 33 * 3600 for g in G[-40:])


def ucz_nba(G, now, HL, K):
    """pkt gosp. = śr + dom + atak gosp. - obrona gościa; to samo dla gościa. Kolejne przybliżenia z dociąganiem do średniej."""
    W = [.5 ** ((now - g[0]).total_seconds() / 86400 / HL) for g in G]
    s = sum(W); mu = sum(w * (g[3] + g[4]) / 2 for w, g in zip(W, G)) / s
    dom = sum(w * (g[3] - g[4]) for w, g in zip(W, G)) / s / 2
    T = {x for g in G for x in g[1:3]}; A = dict.fromkeys(T, 0.); D = dict.fromkeys(T, 0.)
    for _ in range(40):
        for X, Y, atak in ((A, D, 1), (D, A, 0)):
            n = dict.fromkeys(T, K); v = dict.fromkeys(T, 0.)
            for w, (_t, h, a, ph, pa) in zip(W, G):
                for att, dfn, p, d in ((h, a, ph, dom), (a, h, pa, -dom)):
                    if atak: v[att] += w * (p - mu - d + D[dfn]); n[att] += w
                    else: v[dfn] += w * (mu + d + A[att] - p); n[dfn] += w
            for t in T: X[t] = v[t] / n[t]
    return {'mu': mu, 'dom': dom, 'A': A, 'D': D}


def licz_nba(M, h, a, bh=False, ba=False):
    z = lambda t: (M['A'].get(t, 0), M['D'].get(t, 0))
    ph = M['mu'] + M['dom'] + z(h)[0] - z(a)[1] - (1 if bh else 0) + (.5 if ba else 0)
    pa = M['mu'] - M['dom'] + z(a)[0] - z(h)[1] - (1 if ba else 0) + (.5 if bh else 0)
    return ph, pa, .5 * (1 + math.erf((ph - pa) / 13.5 / math.sqrt(2)))


def test_nba(G, od, HL, K):
    e = [0.] * 8; n = 0; M = d0 = None
    for i, g in enumerate(G):
        if g[0] < od: continue
        if g[0].date() != d0:
            d0 = g[0].date(); H = [x for x in G[:i] if x[0].date() < d0]; M = ucz_nba(H, g[0], HL, K)
            sr = {t: [x[3:5] if x[1] == t else (x[4], x[3]) for x in H if t in x[1:3]] for t in {y for x in H for y in x[1:3]}}
            sr = {t: [sum(z[k] for z in v) / len(v) for k in (0, 1)] for t, v in sr.items()}
        ph, pa, p = licz_nba(M, g[1], g[2], wczoraj(H, g[1], g[0]), wczoraj(H, g[2], g[0]))
        bh, ba = (sr[g[1]][0] + sr[g[2]][1]) / 2 + M['dom'], (sr[g[2]][0] + sr[g[1]][1]) / 2 - M['dom']
        w = g[3] > g[4]; n += 1
        e[0] += abs((ph - pa) - (g[3] - g[4])); e[1] += abs((bh - ba) - (g[3] - g[4])); e[2] += abs(ph + pa - g[3] - g[4]); e[3] += abs(bh + ba - g[3] - g[4])
        e[4] -= lg(p if w else 1 - p); e[5] += (p > .5) == w; e[6] += ((ph - pa) - (g[3] - g[4])) ** 2; e[7] += (ph + pa - g[3] - g[4]) ** 2
    return n, [x / n for x in e[:6]] + [math.sqrt(x / n) for x in e[6:]]


nrm = lambda x: re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFD', x.lower()).encode('ascii', 'ignore').decode()).strip()
INNE = {}


def nazwa(x, T):
    """Nazwa z aplikacji -> nazwa w danych; None, gdy nie ma pewności."""
    n = INNE.get(nrm(x), nrm(x)); N = {nrm(t): t for t in T}
    if n in N: return N[n]
    k = [t for m, t in N.items() if set(n.split()) <= set(m.split()) or set(m.split()) <= set(n.split())]
    return k[0] if len(k) == 1 else None


def forma(G, t, ile=5):
    return ', '.join(('%s %d:%d %s' % (('d' if g[1] == t else 'w',) + ((g[3], g[4]) if g[1] == t else (g[4], g[3])) + (g[2] if g[1] == t else g[1],))) for g in [g for g in G if t in g[1:3]][-ile:])


def main():
    now = datetime.now(PL); u = now - timedelta(days=35)
    if '--test' in sys.argv:
        G = mecze('basketball/nba', miesiace(6, now)); n, e = test_nba(G, u, **NBA)
        print('NBA, ostatnie 35 dni, %d meczów: zwycięzca trafiony %.0f%%, błąd różnicy %.1f pkt, błąd sumy %.1f pkt (same średnie: %.1f i %.1f); rozrzut %.1f / %.1f' % (n, e[5] * 100, e[0], e[2], e[1], e[3], e[6], e[7]))
        pilka.test(now)
        return
    s = open(sys.argv[1], encoding='utf-8').read(); od, do = sys.argv[2], sys.argv[3]
    sp = importlib.util.spec_from_file_location('tas', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py')); tas = importlib.util.module_from_spec(sp); sp.loader.exec_module(tas)
    L = tas.run_js(s, now, ";print('@@'+JSON.stringify([...M,...BK].filter(m=>m.d>='%s'&&m.d<='%s').map(m=>[m.sp||'f',m.d,m.time,m.l,m.h,m.a,m.an?(m.sp==='b'?[m.ph,100-m.ph]:[m.ph,m.pd,m.pa]):null])))" % (od, do))
    print('Ocena drużyn z prawdziwych wyników do', now.strftime('%d.%m, %H:%M'), '(bez kontuzji i składów; wartości ujemne w ataku/obronie = gorzej od średniej)')
    if any(x[0] == 'b' for x in L):
        G = mecze('basketball/nba', miesiace(6, now)); M = ucz_nba(G, now, **NBA); T = list(M['A'])
        for _, d, t, l, h, a, an in [x for x in L if x[0] == 'b']:
            H, Y = nazwa(h, T), nazwa(a, T)
            if not H or not Y: print('  brak danych:', h, '–', a); continue
            k = datetime.strptime(d + t, '%Y-%m-%d%H:%M').replace(tzinfo=PL); bh, ba = wczoraj(G, H, k), wczoraj(G, Y, k); ph, pa, p = licz_nba(M, H, Y, bh, ba)
            print('  %s %s %s – %s: %.0f:%.0f, szansa gosp. %.0f%%%s%s' % (d[5:], t, h, a, ph, pa, p * 100, ' (w aplikacji %d%%)' % an[0] if an else '', ''.join(' [%s gra dzień po dniu]' % n for n, b in ((h, bh), (a, ba)) if b)))
            for n, z in ((h, H), (a, Y)): print('      %s: atak %+.1f, obrona %+.1f; ostatnie: %s' % (n, M['A'][z], M['D'][z], forma(G, z)))
    F = [x for x in L if x[0] == 'f']
    if F:
        pilka.raport(F, now)


if __name__ == '__main__':
    main()
