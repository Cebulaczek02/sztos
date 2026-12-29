#!/usr/bin/env python3
"""Tabela ligi przed meczem i stawka meczu: kto o co gra. Używa jej pilka.py (karta „O co grają” w analizie, pole lic.st).
    python3 -I tabela.py --test KATALOG   # czy stawka meczu coś dodaje do kursów (pliki RRRR_LIGA.csv z football-data)
Tabela liczy się z prawdziwych wyników, przy równych punktach decyduje bilans bramek, potem bramki (bez odjętych punktów i bez meczów bezpośrednich)."""
import csv, glob, html, json, math, os, re, sys, time, unicodedata, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
SPADA = 3; LM = 4  # miejsca spadkowe (z barażem) i miejsca w Lidze Mistrzów


def tabela(M):
    """M: [(gosp., gość, gole, gole)] -> {drużyna: [punkty, mecze, bramki +, bramki -]}"""
    T = {}
    for h, a, x, y in M:
        for t, p, q in ((h, x, y), (a, y, x)):
            r = T.setdefault(t, [0, 0, 0, 0]); r[0] += 3 * (p > q) + (p == q); r[1] += 1; r[2] += p; r[3] += q
    return T


def kolejnosc(T): return sorted(T, key=lambda t: (-T[t][0], T[t][3] - T[t][2], -T[t][2], t))


def stawka(T, t, n=None):
    """Miejsce, punkty, straty i miejsce po wygranej, gdyby inni nie grali. n: ile drużyn w lidze"""
    K = kolejnosc(T); n = n or len(K); p, m = T[t][0], T[t][1]; i = K.index(t); W = {k: list(v) for k, v in T.items()}; W[t][0] += 3; W[t][2] += 1; w = kolejnosc(W).index(t)
    zost = 2 * (n - 1) - m; lm = T[K[LM - 1]][0] if i >= LM else T[K[LM]][0]; sp = T[K[n - SPADA]][0] if i < n - SPADA else T[K[n - SPADA - 1]][0]
    return {'m': i + 1, 'p': p, 'g': m, 'zost': zost, 'po': w + 1, 'lider': T[K[0]][0] - p if i else p - T[K[1]][0], 'lm': p - lm, 'sp': p - sp, 'n': n}


def klasa(s):
    """tytul | puchary | spadek | nic (pod koniec sezonu nie ma już o co grać) | srodek"""
    z = s['zost'] * 3; blisko = min(9, max(3, z * .25))
    if s['m'] == 1 or s['lider'] <= min(6, z) and s['m'] <= 4: return 'tytul'
    if s['sp'] <= min(blisko, 4) or s['m'] > s['n'] - SPADA: return 'spadek'
    if s['m'] <= LM or -s['lm'] <= min(6, z): return 'puchary'
    return 'nic' if s['zost'] <= 8 and s['sp'] > z * .5 and -s['lm'] > z * .5 else 'srodek'


def test(kat):
    R = {}; n = 0
    def dod(k, r, g):
        q = R.setdefault(k, [0, 0., 0., 0., 0.]); q[0] += 1; q[1] += r; q[2] += r * r; q[3] += g; q[4] += g * g
    for p in sorted(glob.glob(os.path.join(kat, '*_[EDSIF]*.csv'))):
        D = []
        for r in csv.DictReader(open(p, encoding='utf-8', errors='replace', newline='')):
            try: t = next(datetime.strptime(r['Date'], f) for f in ('%d/%m/%Y', '%d/%m/%y') if len(r['Date']) == (10 if 'Y' in f else 8)); D.append((t, r['HomeTeam'], r['AwayTeam'], int(r['FTHG']), int(r['FTAG']), r))
            except (KeyError, ValueError, StopIteration, TypeError): pass
        D.sort(key=lambda x: x[0]); L = len({x[1] for x in D}); M = []; dz = None; buf = []
        if L < 16: continue
        for t, h, a, x, y, r in D:
            if t != dz: M += buf; buf = []; dz = t; T = tabela(M)
            buf.append((h, a, x, y))
            if len(T) < L or min(T[h][1], T[a][1]) < 8: continue
            def kurs(*K):
                for k in K:
                    try:
                        v = [float(r[c]) for c in k]
                        if min(v) > 1: return v
                    except (KeyError, ValueError, TypeError): pass
            o = kurs(('PSCH', 'PSCD', 'PSCA'), ('AvgCH', 'AvgCD', 'AvgCA'), ('AvgH', 'AvgD', 'AvgA'), ('BbAvH', 'BbAvD', 'BbAvA'), ('B365H', 'B365D', 'B365A')); u = kurs(('AvgC>2.5', 'AvgC<2.5'), ('Avg>2.5', 'Avg<2.5'), ('BbAv>2.5', 'BbAv<2.5'))
            if not o: continue
            n += 1; q = [1 / z for z in o]; e = 1.0
            while sum(z ** e for z in q) > 1: e += .002
            q = [z ** e for z in q]; ov = None if not u else (1 / u[0]) / (1 / u[0] + 1 / u[1]); g = (x + y > 2) - ov if ov else 0
            S = [stawka(T, h, L), stawka(T, a, L)]; C = [klasa(s) for s in S]; w = [(x > y) - q[0], (y > x) - q[2]]
            for i in (0, 1):
                s, z = S[i], S[1 - i]; pozno = s['zost'] <= 8
                dod('gra o: ' + C[i], w[i], g)
                if s['m'] > 1 and s['po'] == 1: dod('wygrana daje 1. miejsce', w[i], g)
                if s['m'] > LM and s['po'] <= LM: dod('wygrana daje miejsce w Lidze Mistrzów', w[i], g)
                if s['m'] > L - SPADA and s['po'] <= L - SPADA: dod('wygrana wyciąga ze strefy spadkowej', w[i], g)
                if pozno and C[i] in ('spadek', 'tytul', 'puchary') and C[1 - i] == 'nic': dod('koniec sezonu: gra o coś z drużyną, która nie gra już o nic', w[i], g)
                if pozno and C[i] == 'spadek' and C[1 - i] == 'nic': dod('   w tym walka o utrzymanie', w[i], g)
    print('Meczów z kursami: %d (od 9. kolejki). Różnica = ile częściej drużyna wygrywała, niż mówiły kursy.' % n)
    for k, (c, a, b, d, f) in sorted(R.items()):
        s = math.sqrt(max(b / c - (a / c) ** 2, 0) / c); v = math.sqrt(max(f / c - (d / c) ** 2, 0) / c); print('  %-62s n=%5d  wygrane %+.1f pkt proc. (±%.1f)  powyżej 2,5 gola %+.1f (±%.1f)' % (k, c, 100 * a / c, 100 * s, 100 * d / c, 100 * v))



# ---- karta „O co grają” (pole lic.tab): tabela, stawka, następny mecz, przewidywany skład ----
K_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kursy')
ROZGR = {'E0': ('eng.1', 'eng.fa', 'eng.league_cup'), 'SP1': ('esp.1', 'esp.copa_del_rey'), 'I1': ('ita.1', 'ita.coppa_italia'), 'D1': ('ger.1', 'ger.dfb_pokal'), 'F1': ('fra.1', 'fra.coupe_de_france')}
EURO = ('uefa.champions', 'uefa.europa', 'uefa.europa.conf')
PUCH = {'eng.fa': 'FA Cup', 'eng.league_cup': 'Carabao Cup', 'esp.copa_del_rey': 'Puchar Króla', 'ita.coppa_italia': 'Puchar Włoch', 'ger.dfb_pokal': 'Puchar Niemiec', 'fra.coupe_de_france': 'Puchar Francji', 'uefa.champions': 'Liga Mistrzów', 'uefa.europa': 'Liga Europy', 'uefa.europa.conf': 'Liga Konferencji'}


def get(u, js=True):
    b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read().decode('utf-8', 'replace'); return json.loads(b) if js else b


def pamiec(plik, godz, f):
    """Wynik f() zapamiętany na kilka godzin; przy błędzie sieci stary wynik albo nic"""
    p = os.path.join(K_, plik)
    try: d = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): d = None
    if d is not None and time.time() - os.path.getmtime(p) < godz * 3600: return d
    try: n = f(); json.dump(n, open(p, 'w', encoding='utf-8'), ensure_ascii=False); return n
    except (OSError, ValueError, KeyError): return d or []


def terminarz(sciezki, plik, now):
    """[[czas UTC, gosp., gość, rozgrywki]] nieskończone mecze z tego i następnego miesiąca"""
    def f():
        o = []; y, m = now.year, now.month
        for s in sciezki:
            for mies in ('%d%02d' % (y, m), '%d%02d' % ((y, m + 1) if m < 12 else (y + 1, 1))):
                for e in get('https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s&limit=600' % (s, mies)).get('events', []):
                    t = {x['homeAway']: x['team']['displayName'] for x in e['competitions'][0]['competitors']}
                    if not e['status']['type'].get('completed'): o.append([e['date'], t['home'], t['away'], s.split('/')[-1]])
        return sorted(o)
    return pamiec(plik, 6, f)


def nastepny(N, pasuje, kiedy):
    """Pierwszy mecz drużyny co najmniej 12 godzin po tym meczu; kiedy: czas polski bez strefy"""
    for d, h, a, r in N:
        t = datetime.fromisoformat(d.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Warsaw')).replace(tzinfo=None)
        if (t - kiedy).total_seconds() > 43200 and (pasuje(h) or pasuje(a)): return (t.date() - kiedy.date()).days, t, a if pasuje(h) else h, 'u siebie' if pasuje(h) else 'na wyjeździe', r


pkt = lambda n: '%d %s' % (n, 'punkt' if n == 1 else 'punkty' if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 'punktów')
mecze_ = lambda q: ('%.1f' % q).rstrip('0').rstrip('.').replace('.', ',') + ' ' + ('meczu' if q % 1 else 'mecz' if q == 1 else 'mecze' if q in (2, 3, 4) else 'meczów')
PO = {'Tottenham Hotspur': 'Tottenham', 'Brighton & Hove Albion': 'Brighton', 'AFC Bournemouth': 'Bournemouth', 'Newcastle United': 'Newcastle'}
dni = lambda n: 'następnego dnia' if n == 1 else 'za %d dni' % n


def opis(s):
    """Dwa krótkie zdania o miejscu w tabeli i o tym, co daje wygrana"""
    x = '%d. miejsce, %s po %d meczach. ' % (s['m'], pkt(s['p']), s['g'])
    if s['m'] == 1: x += 'Prowadzi, a druga drużyna ma tyle samo punktów. ' if not s['lider'] else 'Prowadzi z przewagą %s. ' % pkt(s['lider']).replace('punkt', 'punktu', 1).replace('punktuy', 'punktów').replace('punktuów', 'punktów')
    else:
        if s['lider'] <= 10: x += 'Do lidera traci %s. ' % pkt(s['lider']) if s['lider'] else 'Ma tyle samo punktów co lider. '
        if s['m'] > LM and s['lm'] < -9: pass
        elif s['m'] > LM: x += 'Do pierwszej czwórki traci %s. ' % pkt(-s['lm']) if s['lm'] else 'Ma tyle samo punktów co czwarta drużyna. '
        elif s['m'] <= LM: x += 'Nad 5. miejscem ma %s przewagi. ' % pkt(s['lm']) if s['lm'] else 'Piąta drużyna ma tyle samo punktów. '
    if s['m'] > s['n'] - SPADA: x += 'Jest w strefie spadkowej, do bezpiecznego miejsca traci %s. ' % pkt(-s['sp']) if s['sp'] else 'Jest w strefie spadkowej, ale ma tyle samo punktów co drużyna nad nią. '
    elif s['sp'] <= 9: x += 'Nad strefą spadkową ma %s przewagi. ' % pkt(s['sp']) if s['sp'] else 'Ma tyle samo punktów co drużyna w strefie spadkowej. '
    if s['po'] < s['m']: x += 'Wygrana może %s.' % ('dać 1. miejsce' if s['po'] == 1 else 'wyciągnąć ze strefy spadkowej na %d. miejsce' % s['po'] if s['m'] > s['n'] - SPADA >= s['po'] else 'dać awans na %d. miejsce' % s['po'])
    elif s['m'] == 1: x += 'Wygrana utrzyma 1. miejsce.'
    else: x += 'Sama wygrana nie daje jeszcze awansu w tabeli.'
    return x


WAGA = {'tytul': 'gra o czołówkę', 'puchary': 'gra o pierwszą czwórkę', 'spadek': 'walczy o utrzymanie', 'srodek': 'środek tabeli', 'nic': 'nie gra już o nic ważnego'}
prosto = lambda x: {w for w in re.findall(r'[a-z]+', unicodedata.normalize('NFKD', x).encode('ascii', 'ignore').decode().lower()) if w not in ('fc', 'afc', 'cf', 'ac', 'sc', 'the', 'and', 'hove', 'albion', 'hotspur', 'wanderers', 'city', 'town', 'united')}
def ta_sama(n, m):
    a, b = prosto(n), prosto(m)
    if not a or not b or not (a <= b or b <= a): return False
    p = lambda z: {w for w in ('city', 'united') if w in z.lower()}; return p(n) == p(m) or not (p(n) and p(m))


def sklad_przew(h, a):
    """Przewidywane jedenastki ze Sports Mole: [gosp., gość] albo None"""
    B = 'https://www.sportsmole.co.uk'; SM = lambda z: {'Tottenham': 'spurs', 'Manchester City': 'man city', 'Manchester United': 'man utd', 'Nottingham Forest': 'nottm forest', 'Wolverhampton': 'wolves'}.get(z, z)
    def f():
        o = {}
        for u in sorted(set(re.findall(r'href="(/football/[^"]*/preview/[^"]*-vs-[^"]*_\d+\.html)"', get(B + '/football/preview/', False)))): o[u] = ''
        return o
    L = pamiec('zapowiedzi.json', 3, f) or {}; w = lambda z: {x for x in re.findall(r'[a-z]+', SM(z).lower()) if x not in ('fc',)}; oc = lambda z, q: len(w(z) & set(q.split('-'))) / max(1, len(w(z)))
    k = [(oc(h, p[0]) + oc(a, p[1]), u) for u in L for p in [re.sub(r'-prediction.*', '', u.split('/')[-1]).split('-vs-')] if len(p) == 2 and oc(h, p[0]) >= .5 and oc(a, p[1]) >= .5]
    if not k: return None
    u = max(k)[1]
    def g():
        x = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '|', get(B + u, False)))); return [z.strip(' |') for z in re.findall(r'possible starting lineup:?[| ]*([^|]{40,260})', x)[:2]]
    X = pamiec('xi-%s.json' % re.search(r'_(\d+)\.html', u)[1], 3, g); return X if X and len(X) == 2 and all(z.count(';') >= 3 for z in X) else None


def karta(div, G, H, Y, h, a, kiedy, now):
    """Pole lic.tab: {'t': [[nazwa, waga, opis, następny mecz], ...], 'xi': [skład, skład]}"""
    if div not in ROZGR: return None
    od = datetime(kiedy.year - (kiedy.month < 7), 7, 1); R = [r for r in G if od <= r['t'] < kiedy]; T = tabela([(r['HomeTeam'], r['AwayTeam'], int(r['FTHG']), int(r['FTAG'])) for r in R]); n = 18 if div in ('D1', 'F1') else 20
    if H not in T or Y not in T or len(T) < n: return None
    N = terminarz(['soccer/' + s for s in ROZGR[div] + EURO], 'terminarz-%s.json' % div, now); o = []
    for x, t in ((h, H), (a, Y)):
        s = stawka(T, t, n); z = nastepny(N, lambda q: ta_sama(q, x), kiedy)
        o.append([x, WAGA[klasa(s)], opis(s), 'Następny mecz %s (%s): %s, %s%s.' % (dni(z[0]), z[1].strftime('%d.%m'), PO.get(z[2], z[2]), z[3], ', ' + PUCH[z[4]] if z[4] in PUCH else '') if z and z[0] <= 10 else ''])
    r = {'t': o}; q = sklad_przew(h, a)
    if q: r['xi'] = q
    return r


def karta_nba(h, a, kiedy, now):
    S = pamiec('nba-tabela.json', 2, lambda: [[c['name'], [[e['team']['displayName'], {x['name']: x.get('displayValue') for x in e['stats']}] for e in c['standings']['entries']]] for c in get('https://site.api.espn.com/apis/v2/sports/basketball/nba/standings')['children']]); N = terminarz(['basketball/nba'], 'terminarz-NBA.json', now); o = []
    for x in (h, a):
        for c, E in S:
            f = lambda v: float((v.get('gamesBehind') or '-').replace('-', '0') or 0); E = sorted(E, key=lambda e: int(float(e[1].get('playoffSeed') or 99))); i = next((i for i, e in enumerate(E) if ta_sama(e[0], x)), None)
            if i is None: continue
            v = E[i][1]; m = i + 1; r6 = f(v) - f(E[5][1]); r10 = f(v) - f(E[9][1]); st = v.get('streak') or ''
            t = '%d. miejsce na %s, bilans %s. ' % (m, 'Wschodzie' if 'East' in c else 'Zachodzie', v.get('overall', ''))
            if st[:1] in 'WL' and st[1:].isdigit() and int(st[1:]) >= 3: t += '%s z rzędu: %s. ' % ('Wygrane' if st[0] == 'W' else 'Porażki', st[1:])
            t += 'Jest w szóstce, która wchodzi od razu do play-offów.' if m <= 6 else 'Do 6. miejsca, które daje pewne play-offy, traci %s.' % mecze_(r6) if m <= 10 and r6 > 0 else 'Ma taki sam dorobek jak 6. drużyna, która wchodzi od razu do play-offów.' if m <= 10 else 'Do 10. miejsca, ostatniego dającego szansę na play-offy, traci %s.' % mecze_(r10) if r10 > 0 else 'Ma taki sam dorobek jak 10. drużyna, ostatnia z szansą na play-offy.'
            z = nastepny(N, lambda q: ta_sama(q, x), kiedy); o.append([x, 'czołówka' if m <= 6 else 'walczy o play-offy' if m <= 10 or r10 <= 4 else 'daleko od play-offów', t, 'Następny mecz %s (%s): %s, %s.' % (dni(z[0]), z[1].strftime('%d.%m'), z[2], z[3]) if z and z[0] <= 4 else '']); break
    return {'t': o} if len(o) == 2 else None


if __name__ == '__main__' and '--test' in sys.argv: test(sys.argv[-1])
