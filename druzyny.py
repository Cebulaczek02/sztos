#!/usr/bin/env python3
"""Sztos: uczenie się, jak gra każda drużyna. Liczone od nowa z prawdziwych wyników (publiczne dane ESPN).

  python3 -I druzyny.py ../index.html 2026-12-26 2026-12-27   # ocena drużyn i przewidywanie meczów z aplikacji z tych dni
  python3 -I druzyny.py --test                                # sprawdzian: przewiduje rozegrane mecze, znając tylko wcześniejsze

Każda drużyna ma siłę ataku i obrony względem ligi, z poprawką na siłę rywali. Nowsze mecze ważą więcej.
NBA: do tego własny parkiet i mecz dzień po dniu. Piłka: liczy pilka.py (xG, strzały, rożne, kartki i kursy z dwóch sezonów).
Tabelę, stawkę meczu, następny mecz i przewidywany skład dodaje tabela.py (karta „O co grają”), ale szans nie zmieniają. Kontuzji skrypt nie zna. To punkt wyjścia do analizy, a nie gotowy typ. Z dopiskiem --wpisz zapisuje w analizach kartę „Dokładne liczby”.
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


def bilans(G, t, kiedy, gdzie=None, ile=None):
    """[mecze, wygrane, pkt zdobyte, pkt stracone]"""
    R = [g for g in G if g[0] < kiedy and t in g[1:3] and (gdzie is None or g[gdzie] == t)][-(ile or 999):]
    if not R: return None
    X = [(g[3], g[4]) if g[1] == t else (g[4], g[3]) for g in R]
    return [len(X), sum(a > b for a, b in X)] + [round(sum(x[i] for x in X) / len(X), 1) for i in (0, 1)]


def z_linii(mk, h, a):
    """Linia i suma punktów z oferty Superbetu: miejsce, w którym szansa wynosi 50%"""
    num = lambda x: float(x.replace(',', '.')); R, S = [], []
    for f in mk:
        for o in f['opts']:
            m = re.match(r'(.+) wygra różnicą ponad ([\d,]+) pkt$', o['t'])
            if m: x = num(m[2]); R.append((x, o['p']) if m[1] == h else (-x, 1 - o['p']))
            m = re.match(r'(.+) przegra najwyżej ([\d,]+) pkt albo wygra$', o['t'])
            if m: x = num(m[2]) + .5; R.append((-x, o['p']) if m[1] == h else (x, 1 - o['p']))
            m = re.match(r'(Powyżej|Poniżej) ([\d,]+) pkt w meczu$', o['t'])
            if m: S.append((num(m[2]), o['p'] if m[1] == 'Powyżej' else 1 - o['p']))
    def pol(L):  # prosta przez punkty blisko 50% (szansa na „więcej niż x” maleje z x)
        L = sorted(L, key=lambda z: abs(z[1] - .5))[:6]
        if len(L) < 3 or abs(L[0][1] - .5) > .12: return None
        mx, my = (sum(z[i] for z in L) / len(L) for i in (0, 1)); v = sum((z[0] - mx) ** 2 for z in L); b = sum((z[0] - mx) * (z[1] - my) for z in L) / v if v else 0
        return round(mx + (.5 - my) / b, 1) if b < 0 else None
    return pol(R), pol(S)


def klucze_nba(L, h, a, bh, ba, srednia):
    """Co rozstrzyga ten mecz: 2-3 rzeczy, którymi różni się od przeciętnego meczu NBA"""
    K = []; n = lambda x: ('%.1f' % x).replace('.', ','); T = (h, a); l, su = L['l'], L['su']
    if l is not None and abs(l) >= 9: K.append((abs(l) / 5, 'Wyraźny faworyt: %s, linia %s pkt. Przy dużej przewadze podstawowi gracze schodzą wcześniej, więc końcówka może zmienić różnicę i sumę punktów.' % (T[l < 0], n(abs(l)))))
    elif l is not None and abs(l) <= 3: K.append((1.6 - abs(l) / 4, 'Wyrównany mecz: linia tylko %s pkt. Zwycięzcę może wyłonić ostatnia minuta.' % n(abs(l))))
    if su is not None and abs(su - srednia) >= 4: K.append((abs(su - srednia) / 6, 'Bukmacher czeka na %s mecz niż zwykle: %s pkt, a średnia ligi to %s.' % ('bardziej punktowy' if su > srednia else 'mniej punktowy', n(su), n(srednia))))
    if bh != ba: K.append((1.7, '%s gra dzień po dniu, a rywal jest po odpoczynku. Kurs zwykle już to uwzględnia.' % T[ba]))
    for j, t in enumerate(T):
        f, r = L['f'][j], L['r'][j]
        if f and f[0] >= 8:
            q = f[2] - f[3] - r[0] - r[1]
            if abs(q) >= 5: K.append((abs(q) / 5, '%s: ostatnie %d meczów %s niż cały sezon, średnio %s pkt na mecz przy sile z sezonu %s.' % (t, f[0], 'wyraźnie lepsze' if q > 0 else 'wyraźnie gorsze', ('%+.1f' % (f[2] - f[3])).replace('.', ',').replace('-', '−'), ('%+.1f' % (r[0] + r[1])).replace('.', ',').replace('-', '−'))))
        q = r[0] - L['r'][1 - j][1]
        if q >= 4: K.append((q / 6, '%s: mocny atak trafia na słabą obronę. Razem to ok. %s pkt więcej od przeciętnej drużyny.' % (t, n(q))))
        elif q <= -4: K.append((-q / 6, '%s: atak będzie miał trudno z tą obroną. Razem to ok. %s pkt mniej od przeciętnej drużyny.' % (t, n(-q))))
    return [x for _, x in sorted(K, key=lambda z: -z[0])[:3]]


def wpisz(sciezka, W):
    """Wstawia dokładne liczby jako pole lic na początku an (karta „Dokładne liczby” w analizie)"""
    s = open(sciezka, encoding='utf-8').read(); n = 0
    for k, v in W.items():
        d, h, a = k.split('|'); q = lambda x: '[\'"]' + re.escape(x) + '[\'"]'
        for rx in (r"\{d:'" + d + r"',time:'[\d:]+',(?:(?!\{d:'|an:\{).)*?h:" + q(h) + ',a:' + q(a) + r'(?:(?!\{d:\'|an:\{).)*?an:\{', r"b\('" + d + r"','[\d:]+'," + q(h) + ',' + q(a) + r"(?:(?!\bb\('|an:\{).)*?an:\{"):
            m = list(re.finditer(rx, s, re.S))
            if len(m) != 1: continue
            e = m[0].end(); st = v.pop('_st', None); v.pop('_w', None)
            if st:  # statystyki z tych samych liczb co karta (tylko do końca tego meczu)
                k2 = s.find("{d:'", e); q2 = re.compile(r'\bst:\[\[.*?\]\]', re.S).search(s, e, k2 if k2 > 0 else len(s))
                if q2:
                    g0 = re.match(r'st:\[(\[[^\]]*\])', q2[0])[1]; st[0] = json.loads(g0) if '"' in g0 else st[0]  # gole zostają zgodne z ph/pd/pa
                    s = s[:q2.start()] + 'st:' + json.dumps(st, ensure_ascii=False) + s[q2.end():]
            s = s[:e] + 'lic:' + json.dumps(v, ensure_ascii=False, separators=(',', ':')) + ',' + re.sub(r'^lic:\{.*?\},(?=\s*[a-z]+:)', '', s[e:], count=1, flags=re.S); n += 1; break
    open(sciezka, 'w', encoding='utf-8').write(s); print('Wpisano dokładne liczby do', n, 'analiz')


def main():
    now = datetime.now(PL); u = now - timedelta(days=35)
    if '--test' in sys.argv:
        G = mecze('basketball/nba', miesiace(6, now)); n, e = test_nba(G, u, **NBA)
        print('NBA, ostatnie 35 dni, %d meczów: zwycięzca trafiony %.0f%%, błąd różnicy %.1f pkt, błąd sumy %.1f pkt (same średnie: %.1f i %.1f); rozrzut %.1f / %.1f' % (n, e[5] * 100, e[0], e[2], e[1], e[3], e[6], e[7]))
        pilka.test(now)
        return
    s = open(sys.argv[1], encoding='utf-8').read(); od, do = sys.argv[2], sys.argv[3]
    sp = importlib.util.spec_from_file_location('tas', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py')); tas = importlib.util.module_from_spec(sp); sp.loader.exec_module(tas)
    L = tas.run_js(s, now, ";print('@@'+JSON.stringify([...M,...BK].filter(m=>m.d>='%s'&&m.d<='%s').map(m=>[m.sp||'f',m.d,m.time,m.l,m.h,m.a,m.an?(m.sp==='b'?[m.ph,100-m.ph]:[m.ph,m.pd,m.pa]):null,m.sp==='b'&&dayMk0(m)!==m?dayMk0(m).mk:null,kick(m)>NOWT()])))" % (od, do)); W = {}
    print('Ocena drużyn z prawdziwych wyników do', now.strftime('%d.%m, %H:%M'), '(bez kontuzji i składów; wartości ujemne w ataku/obronie = gorzej od średniej)')
    if any(x[0] == 'b' for x in L):
        G = mecze('basketball/nba', miesiace(6, now)); M = ucz_nba(G, now, **NBA); T = list(M['A'])
        for _, d, t, l, h, a, an, mk, _p in [x for x in L if x[0] == 'b']:
            H, Y = nazwa(h, T), nazwa(a, T)
            if not H or not Y: print('  brak danych:', h, '–', a); continue
            k = datetime.strptime(d + t, '%Y-%m-%d%H:%M').replace(tzinfo=PL); bh, ba = wczoraj(G, H, k), wczoraj(G, Y, k); ph, pa, p = licz_nba(M, H, Y, bh, ba)
            print('  %s %s %s – %s: %.0f:%.0f, szansa gosp. %.0f%%%s%s' % (d[5:], t, h, a, ph, pa, p * 100, ' (w aplikacji %d%%)' % an[0] if an else '', ''.join(' [%s gra dzień po dniu]' % n for n, b in ((h, bh), (a, ba)) if b)))
            if an and _p:
                ln, su = z_linii(mk, h, a) if mk else (None, None); o = lambda x: next((round((k - g[0]).total_seconds() / 86400) for g in reversed(G) if x in g[1:3]), None)
                W['|'.join((d, h, a))] = {'l': ln, 'su': su, 'd': [bilans(G, H, k, 1), bilans(G, Y, k, 2)], 'f': [bilans(G, x, k, ile=10) for x in (H, Y)], 'r': [[round(M[q][x], 1) for q in 'AD'] for x in (H, Y)], 'o': [o(H), o(Y)], 'dane': now.strftime('%d.%m')}
                R = [g for g in G if g[0] < k][-200:]; x = W['|'.join((d, h, a))]; x['wl'] = [round(100 * p), 100 - round(100 * p)]; x['kl'] = klucze_nba(x, h.strip(), a, bh, ba, sum(g[3] + g[4] for g in R) / len(R))
                tb = pilka.tabela.karta_nba(h.strip(), a, k.replace(tzinfo=None), now)
                if tb:
                    x['tab'] = tb
                    for z in tb['t']: print('      stawka:', *z)
                for z in x['kl']: print('      klucz:', z)
                if ln is not None: print('      linia Superbetu: gospodarze %+.1f, suma %s' % (ln, su))
            for n, z in ((h, H), (a, Y)): print('      %s: atak %+.1f, obrona %+.1f; ostatnie: %s' % (n, M['A'][z], M['D'][z], forma(G, z)))
    F = [x for x in L if x[0] == 'f']
    if F:
        P = {}; pilka.raport([x[:7] for x in F], now, P); W.update({'|'.join((x[1], x[4], x[5])): P['|'.join((x[1], x[4], x[5]))] for x in F if x[6] and x[8] and '|'.join((x[1], x[4], x[5])) in P})
    if '--wpisz' in sys.argv:
        wpisz(sys.argv[1], W)


if __name__ == '__main__':
    main()
