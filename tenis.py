#!/usr/bin/env python3
"""Sztos: próba tenisa poza aplikacją (od 28.12.2026, zgoda właściciela).

  python3 tenis.py          # rozlicz stare typy, zapisz nowe, pokaż wynik
  python3 tenis.py --test   # sprawdzian zasady na meczach od 2024 r.

Zasada wybrana na 11 tys. meczów z lat 2024-2026: kursy są dokładniejsze od rankingu Elo, a najmniej traci się na wyraźnych faworytach w dużych turniejach.
Typ: wygrana faworyta z szansą co najmniej 75% (kurs bez marży), gdy nasze Elo też daje mu co najmniej 70%. Tylko Wielki Szlem, ATP/WTA 1000 i 500, turnieje kończące sezon i United Cup.
Typy są w ../tenis/typy.json (poza repozytorium), nie wchodzą do balansu i po zapisaniu się nie zmieniają. Od 28.12.2026 `nfl.py` pokazuje je w zakładce „NFL i tenis”.
"""
import glob, importlib.util, json, math, os, re, sys, time, unicodedata, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'tenis'); PLIK = os.path.join(D, 'typy.json')
PL = ZoneInfo('Europe/Warsaw'); UA = {'User-Agent': 'Mozilla/5.0'}
MIN_P, MIN_E = .75, .70
DUZE = re.compile(r'United Cup|Australian Open|French Open|Roland Garros|Wimbledon|US Open|Finals|1000|500|Indian Wells|Miami|Monte|Madryt|Madrid|Rzym|Rome|Toronto|Montreal|Cincinnati|Szanghaj|Shanghai|Par[iy][sż]|Doha|Dubaj|Dubai|Pekin|Beijing|Wuhan', re.I)
nrm = lambda x: re.sub(r'[^a-z ]+', ' ', unicodedata.normalize('NFD', x.lower().replace('ł', 'l').replace('ø', 'o').replace('đ', 'd')).encode('ascii', 'ignore').decode()).split()


def sb():
    sp = importlib.util.spec_from_file_location('sb_tasiemki', os.path.join(HERE, 'sb_tasiemki.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()


def pobierz(now):
    """tennis-data.co.uk: pięć sezonów, bieżący odświeżany co 3 dni"""
    os.makedirs(D, exist_ok=True); st = None
    for y in range(now.year - 5, now.year + 1):
        for w in ('', 'w'):
            f = '%s/%d%s.xlsx' % (D, y, w)
            if os.path.exists(f) and (y < now.year - (now.month < 2) or time.time() - os.path.getmtime(f) < 3 * 86400): continue
            try:
                st = st or get('https://tennis-data.co.uk/data.php').decode('latin-1'); m = re.search(r'href="([^"]*/%d%s/%d\.xlsx?)"' % (y, w, y), st, re.I)
                if m: b = get('https://tennis-data.co.uk/' + m[1]); open(f, 'wb').write(b) if b[:2] == b'PK' else None
            except OSError as e: print('dane %d%s: %s' % (y, w, e))


def mecze():
    import openpyxl
    R = []
    for f in glob.glob(D + '/*.xlsx'):
        it = openpyxl.load_workbook(f, read_only=True, data_only=True).active.iter_rows(values_only=True); H = [str(x).strip() for x in next(it)]
        for r in it:
            d = dict(zip(H, r))
            if d.get('Winner') and hasattr(d.get('Date'), 'year'): d['k'] = 'w' if f.endswith('w.xlsx') else 'm'; R.append(d)
    return sorted(R, key=lambda d: d['Date'])


class Elo:
    def __init__(s): s.A, s.S = {}, {}
    def szansa(s, k, a, b, n):
        g = lambda T, x: T.get(x, [1500, 0])[0]
        return 1 / (1 + 10 ** (-(.5 * (g(s.A, (k, a)) - g(s.A, (k, b))) + .5 * (g(s.S, (k, a, n)) - g(s.S, (k, b, n)))) / 400))
    def ucz(s, k, w, l, n):
        for T, a, b in ((s.A, (k, w), (k, l)), (s.S, (k, w, n), (k, l, n))):
            for q in (a, b): T.setdefault(q, [1500, 0])
            p = 1 / (1 + 10 ** ((T[b][0] - T[a][0]) / 400)); x, y = (250 / (T[q][1] + 5) ** .4 for q in (a, b))
            T[a][0] += x * (1 - p); T[b][0] -= y * (1 - p); T[a][1] += 1; T[b][1] += 1


def bez_marzy(a, b):
    """Metoda potęgowa: faworyci wygrywają częściej, niż wynika ze zwykłego podziału marży"""
    lo, hi = .5, 3.
    for _ in range(50):
        m = (lo + hi) / 2
        if a ** -m + b ** -m > 1: lo = m
        else: hi = m
    return a ** -m


def licz(q):
    if not q: return 'brak'
    n = len(q); z = [o * w for _, o, w in q]; m = sum(z) / n; return 'typów %d, zakładane %.1f%%, weszło %.1f%%, z 100 zł wraca %.0f zł (±%.0f)' % (n, 100 * sum(x[0] for x in q) / n, 100 * sum(x[2] for x in q) / n, 100 * m, 100 * (sum((x - m) ** 2 for x in z) / n / n) ** .5)


def test(R):
    E = Elo(); Q = {}; num = lambda x: float(x) if isinstance(x, (int, float)) and x > 1 else None
    for d in R:
        w, l, n, k = d['Winner'].strip(), d['Loser'].strip(), d['Surface'], d['k']; a, b = num(d.get('AvgW')), num(d.get('AvgL'))
        if d['Date'].year >= 2024 and a and b and d['Comment'] == 'Completed' and re.search('Grand|1000|500|Cup|Champ', str(d.get('Series') or d.get('Tier'))):
            p = bez_marzy(a, b); e = E.szansa(k, w, l, n); v = (p, a, 1) if p >= .5 else (1 - p, b, 0); e = e if p >= .5 else 1 - e
            if 1 / (1 + (b if p < .5 else a) / (a if p < .5 else b)) >= MIN_P and e >= MIN_E: Q.setdefault(d['Date'].year, []).append(v)
        if d['Comment'] in ('Completed', 'Retired'): E.ucz(k, w, l, n)
    for y in sorted(Q): print(' ', y, licz(Q[y]))


def ten_sam(x, imie):
    """'Etcheverry T.M.' i 'Tomas Martin Etcheverry'"""
    t, n = nrm(x), nrm(imie); s = [z for z in t if len(z) > 1]; i = [z for z in t if len(z) == 1]
    return bool(s) and set(s) <= set(n) and (not i or any(z[0] == i[0] for z in n if z not in s))


def wyniki(B, now):
    """Wyniki z Superbetu (zakończone mecze). Krecz i walkower: zwrot, nie liczymy."""
    ot = [b for b in B if b.get('r') is None and datetime.fromisoformat(b['start']) < now]
    for dz in sorted({b['start'][:10] for b in ot}):
        a = datetime.fromisoformat(dz); L = {e['eventId']: e for e in sb().get('events/by-date?currentStatus=finished&startDate=%s&endDate=%s' % ((a - timedelta(hours=6)).strftime('%Y-%m-%d+%H:%M:%S'), (a + timedelta(hours=60)).strftime('%Y-%m-%d+%H:%M:%S')))['data'] if e['sportId'] == 2}
        for b in ot:
            e = L.get(b['id'])
            if b['start'][:10] != dz or not e: continue
            m = e.get('metadata', {}); x, y = int(m.get('homeTeamScore') or 0), int(m.get('awayTeamScore') or 0)
            b['wynik'] = '%d:%d' % (x, y); do3 = b.get('k') == 'm' and re.search('Australian|French|Roland|Wimbledon|US Open', b['tur'])
            b['r'] = -1 if max(x, y) < (3 if do3 else 2) else int((x > y) == (b['typ'] == b['a']))
            print('ROZLICZONY', b['a'], '–', b['b'], b['wynik'], {1: 'wszedł', 0: 'nie wszedł', -1: 'zwrot'}[b['r']])


def main():
    now = datetime.now(PL); pobierz(now); R = mecze()
    if '--test' in sys.argv: return test(R)
    B = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else []; wyniki(B, now)
    E = Elo()
    for d in R:
        if d['Comment'] in ('Completed', 'Retired'): E.ucz(d['k'], d['Winner'].strip(), d['Loser'].strip(), d['Surface'])
    N = {k: {x[1] for x in E.A if x[0] == k and E.A[x][1] >= 20} for k in 'mw'}; m = sb(); st = m.get('struct')['data']; T = {t['id']: t['localNames'].get('pl-PL') or '' for t in st['tournaments']}
    u = now.astimezone(ZoneInfo('UTC')); L = m.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime('%Y-%m-%d+%H:%M:%S'), (u + timedelta(days=7)).strftime('%Y-%m-%d+%H:%M:%S')))['data']
    stare = {b['id'] for b in B}
    for e in L:
        n = T.get(str(e['tournamentId']), ''); g = [x.strip() for x in e['matchName'].split('·')]
        if e['sportId'] != 2 or not DUZE.search(n) or re.search('ITF|UTR|Challenger|Exhibition|kwalif|debel|juni', n, re.I) or len(g) != 2 or '/' in e['matchName'] or e['eventId'] in stare: continue
        d = m.get('events/%s' % e['eventId'])['data'][0]; o = {x['name']: x['price'] for x in d['odds'] if x['marketName'] == 'Zwycięzca' and x.get('status') == 'active'}
        if set(o) != {'1', '2'}: continue
        a, b = o['1'], o['2']; i = 0 if a < b else 1; zw = (1 / min(a, b)) / (1 / a + 1 / b); p = bez_marzy(min(a, b), max(a, b)); naw = re.search(r'cegl|clay|Roland|French|Monte|Madryt|Madrid|Rzym|Rome', n, re.I) and 'Clay' or re.search('Wimbledon|traw', n, re.I) and 'Grass' or 'Hard'
        el = plec = None
        for k in 'mw':
            f = [[x for x in N[k] if ten_sam(x, y)] for y in g]
            if len(f[0]) == len(f[1]) == 1: el, plec = E.szansa(k, f[i][0], f[1 - i][0], naw), k
        t = m.pl_time(e['matchDate']).replace(tzinfo=PL); ok = zw >= MIN_P and el is not None and el >= MIN_E
        print('%s %s %s – %s: faworyt %s kurs %.2f, szansa %.0f%%, Elo %s%s' % ('TYP  ' if ok else 'pomijam', t.strftime('%d.%m %H:%M'), *g, g[i], min(a, b), 100 * p, '%.0f%%' % (100 * el) if el is not None else 'brak danych', '' if ok else ''))
        if ok: B.append({'id': e['eventId'], 'k': plec, 'tur': n, 'start': t.isoformat(), 'a': g[0], 'b': g[1], 'typ': g[i], 'o': min(a, b), 'p': round(p, 3), 'elo': round(el, 3), 'kiedy': now.strftime('%d.%m.%Y, %H:%M'), 'r': None})
    json.dump(B, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('Próba tenisa: zapisane %d, rozliczone: %s' % (len(B), licz([(b['p'], b['o'], b['r']) for b in B if b['r'] in (0, 1) and b['start'][:10] >= ('2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else '')])))


if __name__ == '__main__': main()
