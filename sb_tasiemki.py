#!/usr/bin/env python3
"""Sztos: mecze i kursy do tasiemek z publicznej oferty Superbetu (bez logowania).

Uzycie: python3 sb_tasiemki.py app.html 2026-12-21 2026-12-22
Wstawia do app.html (miedzy /*TX*/ a /*TXEND*/) mecze pilki noznej i koszykowki z podanych dni
(czas polski), z kursami Superbetu i szansami z kursow po usunieciu marzy bukmachera.
Pomija ligi polskie, e-sport i wirtualne.
"""
import gzip, importlib.util, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

API = 'https://production-superbet-offer-pl.freetls.fastly.net/v2/pl-PL/'
UA = {'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'}  # bez kompresji oferta jest 10 razy większa


def get(path):
    for _ in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=30).read()
            return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
        except Exception:
            time.sleep(1)
    return None


def pl_time(s):
    """UTC 'YYYY-MM-DD HH:MM:SS' -> czas polski (zima +1, lato +2)."""
    u = datetime.strptime(s, '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
    y = u.year
    def last_sun(m):
        d = datetime(y, m, 31, 1, tzinfo=timezone.utc)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    off = 2 if last_sun(3) <= u < last_sun(10) else 1
    return u + timedelta(hours=off)


def P(x):
    return str(x).replace('.', ',')


def bez_marzy(o):
    """Kursy -> szanse bez marży (Shin). Na 25 984 meczach dokładniejsze dla wyniku i goli, a na 4158 meczach dla NBA (zwycięzca, handicap, suma punktów); reszta rynków: zwykły podział."""
    q = [1 / x for x in o]; s = sum(q); lo, hi = 0., .3; g = lambda z: [((z * z + 4 * (1 - z) * x * x / s) ** .5 - z) / (2 * (1 - z)) for x in q]
    for _ in range(40):
        z = (lo + hi) / 2
        if sum(g(z)) > 1: lo = z
        else: hi = z
    q = g(z); s = sum(q); return [x / s for x in q]


def build(ev, cat, tour):
    h, a = ev['matchName'].split('·')[:2]
    od = [o for o in ev.get('odds', []) if o.get('status') == 'active' and ';' not in o['marketName']]
    g = lambda n: [o for o in od if o['marketName'] == n]
    mk = []

    nba = ev['sportId'] == 4 and tour.endswith('NBA')

    def add(f, arr):
        if nba:  # NBA: szerszy wybór, bo z tych kursów układamy też kupon dnia
            o = sorted([x for x in arr if x[1] >= 1.04 and .25 <= x[2] <= .9], key=lambda x: -x[2])
            o = [o[i] for i in sorted({round(i * (len(o) - 1) / 17) for i in range(18)})] if len(o) > 18 else o
        else:
            o = sorted([x for x in arr if x[1] >= 1.04 and .5 <= x[2] <= .985], key=lambda x: -x[2])[:5]
        if o:
            mk.append([f, [[x[0], x[1], round(x[2], 3)] for x in o]])

    def pairs(lst, lab, shin=False):
        by = {}
        for o in lst:
            by.setdefault(o.get('specialBetValue'), []).append(o)
        r = []
        for k, v in by.items():
            if len(v) != 2:
                continue
            q = [1 / o['price'] for o in v]; q = bez_marzy([o['price'] for o in v]) if shin else [x / sum(q) for x in q]
            for o, x in zip(v, q):
                l = lab(o, k)
                if l:
                    r.append([l, o['price'], x])
        return r

    if ev['sportId'] == 5:
        m = g('Mecz')
        if len(m) == 3:
            p = dict(zip([o['name'] for o in m], bez_marzy([o['price'] for o in m])))
            add('Wynik', [['Wygrana ' + h if o['name'] == '1' else 'Wygrana ' + a if o['name'] == '2' else 'Remis', o['price'], p[o['name']]] for o in m])
            nm = {'1X': (h + ' nie przegra (1X)', p.get('1', 0) + p.get('X', 0)), 'X2': (a + ' nie przegra (X2)', p.get('2', 0) + p.get('X', 0)), '12': ('Ktoś wygra (12)', p.get('1', 0) + p.get('2', 0))}
            add('Podwójna szansa', [[nm[o['name']][0], o['price'], nm[o['name']][1]] for o in g('Podwójna szansa') if o['name'] in nm])
        add('Gole', pairs(g('Liczba goli'), lambda o, k: ('Powyżej ' if o['name'].startswith('powyżej') else 'Poniżej ') + P(k) + ' gola', True))
        for t in (h, a):
            def lab(o, k, t=t):
                up = o['name'].startswith('powyżej')
                if k == '0.5':
                    return t + (' strzeli gola' if up else ' nie strzeli gola')
                if k == '1.5':
                    return t + (' strzeli 2+ gole' if up else ' strzeli najwyżej 1 gola')
            add('Gole ' + t, pairs(g(t + ' - liczba goli'), lab))
        bt = g('Obie drużyny strzelą')
        if len(bt) == 2:
            s = sum(1 / o['price'] for o in bt)
            add('Obie strzelą', [['Obie drużyny strzelą' if re.match('tak', o['name'], re.I) else 'Nie obie drużyny strzelą', o['price'], (1 / o['price']) / s] for o in bt])
    else:
        z = g('Zwycięzca (z dogrywką)')
        if len(z) == 2:
            q = dict(zip([o['name'] for o in z], bez_marzy([o['price'] for o in z])))
            add('Zwycięzca', [['Wygrana ' + (h if o['name'] == '1' else a) + ' (z dogrywką)', o['price'], q[o['name']]] for o in z])
        def hl(o, k):
            mm = re.match(r'^(.*) \(([-\d.]+)\)$', o['name'])
            if not mm:
                return None
            x = float(mm.group(2))
            return mm.group(1) + (' przegra najwyżej %d pkt albo wygra' % int(x) if x > 0 else ' wygra różnicą ponad ' + P(-x) + ' pkt')
        add('Handicap', pairs(g('Handicap (z dogrywką)'), hl, nba))
        add('Punkty', pairs(g('Liczba punktów (z dogrywką)'), lambda o, k: ('Powyżej ' if o['name'].startswith('powyżej') else 'Poniżej ') + P(k) + ' pkt w meczu', nba))
    if not mk:
        return None
    t = pl_time(ev['matchDate'])
    lg = tour if not cat or tour.startswith(cat) else cat + ' - ' + tour
    return ['f' if ev['sportId'] == 5 else 'b', t.strftime('%Y-%m-%d'), t.strftime('%H:%M'), lg, h, a, mk]


def main():
    app, d0, d1 = sys.argv[1], sys.argv[2], sys.argv[3]
    a = datetime.strptime(d0, '%Y-%m-%d') - timedelta(hours=2)
    b = datetime.strptime(d1, '%Y-%m-%d') + timedelta(hours=23)
    lst = get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (a.strftime('%Y-%m-%d+%H:%M:%S'), b.strftime('%Y-%m-%d+%H:%M:%S')))['data']
    st = get('struct')['data']
    C = {c['id']: c['localNames']['pl-PL'] for c in st['categories']}
    T = {t['id']: t['localNames']['pl-PL'] for t in st['tournaments']}
    ev = [e for e in lst if e['sportId'] in (4, 5) and 'Polska' not in (C.get(str(e['categoryId']), '') + T.get(str(e['tournamentId']), ''))]
    with ThreadPoolExecutor(16) as ex:
        det = list(ex.map(lambda e: (get('events/%s' % e['eventId']) or {}).get('data', [None])[0], ev))
    out, pelne, lam = [], [], []
    for e, d in zip(ev, det):
        if not d:
            continue
        r = build(d, C.get(str(e['categoryId']), ''), T.get(str(e['tournamentId']), ''))
        pelne.append((d, r))
        k = {n: [[o['name'], o.get('specialBetValue'), o['price']] for o in d['odds'] if o['marketName'] == n and o.get('status') == 'active'] for n in ('1. połowa/mecz', 'Mecz', 'Liczba goli')} if r and r[0] == 'f' else {}
        if k.get('1. połowa/mecz'):
            lam.append(r[1:6] + [k])
        if r and d0 <= r[1] <= d1:
            out.append(r)
    # kursy do zakładki Łamaki (lamaki.py) i prawdziwe linie do kuponów (linie.py)
    here = os.path.dirname(os.path.abspath(__file__))
    json.dump(lam, open(os.path.join(here, '..', 'lamaki-kursy.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    out.sort(key=lambda r: (r[1], r[2]))
    now = pl_time(datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'))
    s = open(app, encoding='utf-8').read()
    # kursy na dni po d1 zostaja z poprzedniego odswiezenia
    m = re.search(r'/\*TX\*/const TXASOF=.*?,TX=(\[.*\]);/\*TXEND\*/', s, re.S)
    out += [r for r in (json.loads(m.group(1)) if m else []) if r[1] > d1]
    js = '/*TX*/const TXASOF=%s,TX=%s;/*TXEND*/' % (json.dumps(now.strftime('%d.%m, %H:%M')), json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    s, n = re.subn(r'/\*TX\*/.*?/\*TXEND\*/', lambda m: js, s, flags=re.S)
    if n != 1:
        sys.exit('Brak znacznikow /*TX*/ ... /*TXEND*/ w ' + app)
    sp = importlib.util.spec_from_file_location('linie', os.path.join(here, 'linie.py')); li = importlib.util.module_from_spec(sp); sp.loader.exec_module(li)
    s, rap = li.wpisz(s, pelne, build, datetime.now(timezone.utc))
    open(app, 'w', encoding='utf-8').write(s)
    print('\n'.join(rap))
    print('OK: %d meczow (pilka %d, kosz %d), %d KB' % (len(out), sum(r[0] == 'f' for r in out), sum(r[0] == 'b' for r in out), len(js) // 1024))


if __name__ == '__main__':
    main()
