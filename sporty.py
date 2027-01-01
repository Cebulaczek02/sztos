#!/usr/bin/env python3
"""Sztos: wszystkie mecze NFL, NHL i tenisa z analizą oraz kupony dnia (od 29.12.2026, polecenie właściciela: „żeby wyglądały jak piłka”).

  python3 sporty.py   # (bez -I, bo potrzebuje openpyxl) po tenis.py i nhl.py, przed nfl.py (to nfl.py wpisuje całość do bloku /*SPO*/ jako klucz `x`)

Mecze: każdy z oferty Superbetu na 7 dni. Tenis tylko duże turnieje (bez ITF, UTR, challengerów i pokazówek).
Szanse: NFL 80% kurs + 20% analiza, NHL średnia kursu i analizy, tenis z kursów (w teście dokładniejsze od rankingu). Sumy i handicapy z kursów bez marży.
Kupony dnia (na niby, poza balansem): kurs 2, 5 i 10, jeden typ z meczu, ten sam pomysł (mecz i strona, nawet przy innej linii) najwyżej w 2 kuponach. Do 6 godzin przed pierwszym meczem dnia są wstępne i układają się od nowa, potem się nie zmieniają.
Kurs 2: łączny kurs co najmniej 2,10 (polecenie właściciela z 29.12, 22:30), 2-3 typy, każdy co najmniej 60%; w pozostałych co najmniej 50%. Odpada: strona, której nasza analiza daje ponad 12 pkt proc. mniej niż kursy, mecz NFL z niepewnym rozgrywającym, suma, która w meczach u siebie i na wyjeździe wchodziła rzadziej niż w połowie, i mecz z wpisem `nie` w ../sporty-notatki.json.
Notatki z wiadomości: ../sporty-notatki.json {"nazwa drużyny albo gracza": {"t": "tekst", "nie": 1, "qb": "rozgrywający NFL potwierdzony w wiadomościach"}}. Dane: ../sporty.json (poza repozytorium).
"""
import base64, importlib.util, itertools, json, math, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(HERE, '..'); PLIK = os.path.join(G, 'sporty.json'); PL, UTC = ZoneInfo('Europe/Warsaw'), ZoneInfo('UTC')
KURSY = {2: (2.0999, 2.5, 3), 5: (4.5, 5.7, 4), 10: (9, 11.8, 5)}
pl = lambda x, n=1: ('%.*f' % (n, x)).replace('.', ',')
js = lambda f, d: json.load(open(os.path.join(G, f), encoding='utf-8')) if os.path.exists(os.path.join(G, f)) else d


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def wszedl(t, m, s):
    """1 / 0 / None; s = wynik (punkty, gole albo sety)"""
    x, y = s; r = lambda w: re.match(w, t); d = lambda n: x - y if n == m['h'] else y - x; f = lambda z: float(z.replace(',', '.'))
    q = r(r'^Wygrana (.+?)(?: \(z dogrywką\))?$')
    if q: return int(d(q[1]) > 0) if x != y else None
    q = r(r'^(Powyżej|Poniżej) ([\d,]+) (?:pkt w meczu|gola)$')
    if q: return int((x + y > f(q[2])) == (q[1] == 'Powyżej'))
    q = r(r'^(.+) wygra różnicą ponad ([\d,]+) pkt$')
    if q: return int(d(q[1]) > f(q[2]))
    q = r(r'^(.+) przegra najwyżej ([\d,]+) pkt albo wygra$')
    if q: return int(d(q[1]) >= -f(q[2]))
    q = r(r'^(.+) wygra co najmniej jednego seta$')
    if q: return int((x if q[1] == m['h'] else y) >= 1)
    if t.startswith('Mecz w '): return int((x + y == 2) == ('dwóch' in t))


def rynki(sp, m, od, sb):
    """Pary kursów z tego samego rynku -> [(typ, kurs, szansa bez marży)]"""
    O = {}
    for x in od:
        if x.get('status') == 'active': O.setdefault(x['marketName'], {})[x['name']] = x['price']
    out = []; para = lambda a, b: sb.bez_marzy([a, b])
    if sp != 'ten':
        S = O.get('Liczba punktów (z dogrywką)' if sp == 'nfl' else 'Liczba goli (z dogrywką i rzutami karnymi)', {}); jed = 'pkt w meczu' if sp == 'nfl' else 'gola'
        for l in sorted({k.split()[-1] for k in S}, key=float):
            a, b = S.get('Powyżej ' + l), S.get('Poniżej ' + l)
            if a and b and float(l) % 1 == .5:
                p = para(a, b); out += [('Powyżej %s %s' % (l.replace('.', ','), jed), a, p[0]), ('Poniżej %s %s' % (l.replace('.', ','), jed), b, p[1])]
        if sp == 'nfl':
            H = O.get('Handicap (z dogrywką)', {})
            for k, o in H.items():
                n, l = re.match(r'^(.+) \((-?[\d.]+)\)$', k).groups(); l = float(l); dr = m['a'] if n == m['h'] else m['h']; o2 = next((v for kk, v in H.items() if kk == '%s (%s)' % (dr, ('%g' % -l) if l else '0')), None)
                if o2 and l % 1 == .5: out.append(('%s wygra różnicą ponad %s pkt' % (n, pl(-l)) if l < 0 else '%s przegra najwyżej %d pkt albo wygra' % (n, l - .5), o, para(o, o2)[0]))
    else:
        for n in (m['h'], m['a']):
            S = O.get(n + ' wygra seta', {})
            if len(S) == 2: out.append((n + ' wygra co najmniej jednego seta', S['Tak'], para(S['Tak'], S['Nie'])[0]))
        S = O.get('Liczba setów', {})
        if 'Poniżej 2.5' in S and 'Powyżej 2.5' in S: p = para(S['Poniżej 2.5'], S['Powyżej 2.5']); out += [('Mecz w dwóch setach', S['Poniżej 2.5'], p[0]), ('Mecz w trzech setach', S['Powyżej 2.5'], p[1])]
    return [(t, o, round(p, 3)) for t, o, p in out if .3 <= p <= .9]


def forma(L, t, n=5):
    """L: [(data, gosp, gość, x, y)] -> ostatnie n: [data, rywal, wynik, W/L/D, dom]"""
    o = []
    for d, h, a, x, y in [z for z in L if t in z[1:3]][-n:][::-1]:
        u = h == t; a1, b1 = (x, y) if u else (y, x); o.append([d[8:10] + '.' + d[5:7], a if u else h, '%d:%d' % (a1, b1), 'W' if a1 > b1 else 'L' if a1 < b1 else 'D', 'dom' if u else 'wyjazd'])
    return o


def serie(L, h, a):
    D = [x + y for _, p, _, x, y in L if p == h]; W = [x + y for _, _, q, x, y in L if q == a]
    return D, W


def udzial(t, D, W):
    q = re.match(r'^(Powyżej|Poniżej) ([\d,]+) ', t)
    if not q or len(D) < 7 or len(W) < 7: return None
    l = float(q[2].replace(',', '.')); f = lambda Z: sum((z > l) == (q[1] == 'Powyżej') for z in Z); return f(D), len(D), f(W), len(W)


def nfl_m(ev, sb, now, stare):
    N = modul('nfl'); R = N.mecze(); A = N.Analiza(); [A.ucz(r) for r in R]; W0 = N.wagi(A.T); ESPN = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/'
    INJ = {t['displayName']: t['injuries'] for t in json.loads(N.get(ESPN + 'injuries'))['injuries']}; SC = {}; NOT = js('sporty-notatki.json', {})
    for d in {(datetime.fromisoformat(e['s'])).astimezone(N.NY).strftime('%Y%m%d') for e in ev}:
        for e in json.loads(N.get(ESPN + 'scoreboard?dates=' + d))['events']: SC[tuple(x['team']['displayName'] for x in sorted(e['competitions'][0]['competitors'], key=lambda x: x['homeAway'] == 'away'))] = e
    sez = R[-1]['season']; X = {v: k for k, v in N.DR.items()}; L = [(r['gameday'], X.get(r['home_team'], r['home_team']), X.get(r['away_team'], r['away_team']), int(r['home_score']), int(r['away_score'])) for r in R if r['season'] == sez and r['result']]
    for e in ev:
        h, a = e['h'], e['a']
        if h not in N.DR or a not in N.DR: print('UWAGA: nieznana drużyna', h, a); continue
        t = datetime.fromisoformat(e['s']).replace(tzinfo=None); r = next((r for r in R if (r['home_team'], r['away_team']) == (N.DR[h], N.DR[a]) and abs(datetime.fromisoformat(r['gameday']) - t) < timedelta(days=2)), None)
        od = sb.get('events/%s' % e['id'])['data'][0]['odds']; o = {x['name']: x['price'] for x in od if x['marketName'] == 'Zwycięzca (z dogrywką)' and x.get('status') == 'active'}
        if not r or set(o) != {'1', '2'}: continue
        qb = [N.rozgr(A, N.DR[n], n, INJ, NOT) for n in (h, a)]
        nie = [n for n, q in zip((h, a), qb) if not NOT.get(n, {}).get('qb') and any(z['status'] in ('Questionable', 'Doubtful') and (z['athlete'].get('position') or {}).get('abbreviation') == 'QB' and z['athlete']['displayName'] in {q[1]} | {x[1] for x in A.ost.get(N.DR[n], [])[-4:]} for z in INJ.get(n, []))]
        q = sb.bez_marzy([o['1'], o['2']]); an = A.szansa(A.cechy(r, qb[0][0], qb[1][0]), W0); p = N.szansa(an, q[0]); T, B = N.opis(R, INJ, r, N.DR[h], N.DR[a], q[0], an, now); T = T[:-1]
        T.append('Rozgrywający według ostatnich meczów, kontuzji i wiadomości: %s (%s) i %s (%s).%s' % (qb[0][1], h, qb[1][1], a, ' Niepewny występ rozgrywającego: %s, więc tego meczu nie bierzemy do kuponów.' % ', '.join(nie) if nie else ''))
        rh, ra = int(r['home_rest'] or 7), int(r['away_rest'] or 7); T.append('Odpoczynek: %s %d dni, %s %d dni.' % (h, rh, a, ra)); w = (SC.get((h, a)) or {}).get('weather') or {}
        dach = {'dome': 'hala', 'closed': 'dach zamknięty', 'open': 'dach otwarty', 'outdoors': 'otwarty stadion'}.get(r.get('roof'), 'brak danych o dachu')
        T.append('Boisko: %s.%s' % (dach, ' Prognoza: %d°C.' % round((w['temperature'] - 32) / 1.8) if w.get('temperature') is not None and r.get('roof') in ('outdoors', 'open') else ''))
        D, W = serie(L, h, a); yield dict(e, tur='NFL', o=[o['1'], o['2']], p=round(p, 3), q=round(q[0], 3), an=round(an, 3), mk=rynki('nfl', e, od, sb), D=D, W=W, fo=[forma(L, h), forma(L, a)], hh=[list(z) for z in L if {z[1], z[2]} == {h, a}], tx=T, br=B, nie=bool(nie), dog=1)


def nhl_m(ev, sb, now, stare):
    N = modul('nhl'); R = sorted(js('nhl/mecze.json', []), key=lambda r: r[1]); A = N.Analiza(); [A.ucz(r) for r in R]; W0 = N.wagi(A.W); sez = R[-1][2]; DR = {r[3] for r in R if r[2] == sez}
    mies = sorted({now.strftime('%Y%m'), (now + timedelta(days=3)).strftime('%Y%m')}); EV = [x for k in mies for x in N.get('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?limit=900&dates=' + k)['events']]
    INJ = {t['displayName']: t['injuries'] for t in N.get('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')['injuries']}
    dz = lambda s: N.czas(s).astimezone(PL).strftime('%Y-%m-%d'); L = [(dz(r[1]), r[3], r[4], r[5], r[6]) for r in R if r[2] == sez]
    zn = lambda x: next(iter([d for d in DR if d == x] or [d for d in DR if x.lower() in d.lower() or d.lower() in x.lower()] or [None]))
    for e in ev:
        h, a = zn(e['h']), zn(e['a']); t = datetime.fromisoformat(e['s'])
        z = next((x for x in EV if N.wiersz(x)[3:5] == [h, a] and abs(N.czas(x['date']) - t) < timedelta(hours=4)), None)
        if not z: print('UWAGA: nie ma w terminarzu', e['h'], e['a']); continue
        od = sb.get('events/%s' % e['id'])['data'][0]['odds']; o = {x['name']: x['price'] for x in od if x['marketName'] == 'Zwycięzca (z dogrywką i rzutami karnymi)' and x.get('status') == 'active'}
        if set(o) != {'1', '2'}: continue
        e = dict(e, h=h, a=a); r = N.wiersz(z); q = sb.bez_marzy([o['1'], o['2']])[0]; x = A.cechy(r); an = N.sg(sum(u * v for u, v in zip(W0, x + [N.lg(q)]))); T, B = [], []
        for n, u in ((h, 1), (a, 0)):
            M = [m for m in L if n in m[1:3]]; gz = [(m[3], m[4]) if m[1] == n else (m[4], m[3]) for m in M]; V = [g for g, m in zip(gz, M) if (m[1] == n) == bool(u)]; w = lambda Z: '%d wygr., %d przegr.' % (sum(i > j for i, j in Z), sum(i < j for i, j in Z)); k = max(1, len(gz)); os_ = max((N.czas(y_[1]) for y_ in R if n in y_[3:5]), default=None); ost = max(1, round((t - os_).total_seconds() / 86400)) if os_ and M else None
            T.append('%s: %s (%s %s), z ostatnich 10 meczów wygrane %d. Średnio strzela %s gola, traci %s.%s' % (n, w(gz), 'u siebie' if u else 'na wyjeździe', w(V), sum(i > j for i, j in gz[-10:]), pl(sum(i for i, _ in gz) / k), pl(sum(j for _, j in gz) / k), ' Ostatni mecz: %s temu.' % ('1 dzień' if ost == 1 else '%d dni' % ost) if ost else ''))
            br = [i for i in INJ.get(n, []) if i['status'] in ('Out', 'Injured Reserve', 'Day-To-Day')]; B.append('%s: %s.' % (n, 'kontuzje: ' + ', '.join(i['athlete']['displayName'] + (' (niepewny)' if i['status'] == 'Day-To-Day' else '') for i in br[:6]) + (' i %d innych' % (len(br) - 6) if len(br) > 6 else '') if br else 'brak zgłoszonych kontuzji'))
        T.append('Bramkarze według zapowiedzi: %s (%s) i %s (%s). Mogą się zmienić przed meczem.' % (r[9], h, r[10], a) if r[9] and r[10] else 'Bramkarze nie są jeszcze podani, więc szansa może się zmienić.')
        if x[3]: T.append('%s gra dzień po dniu, a rywal odpoczywał.' % (a if x[3] > 0 else h))
        D, W = serie(L, h, a); yield dict(e, tur='NHL', o=[o['1'], o['2']], p=round((an + q) / 2, 3), q=round(q, 3), an=round(an, 3), mk=rynki('nhl', e, od, sb), D=D, W=W, fo=[forma(L, h), forma(L, a)], hh=[list(m) for m in L if {m[1], m[2]} == {h, a}], tx=T, br=B, nie=False, dog=1)


def ten_m(ev, sb, now, stare):
    N = modul('tenis'); R = N.mecze(); E = N.Elo(); [E.ucz(d['k'], d['Winner'].strip(), d['Loser'].strip(), d['Surface']) for d in R if d['Comment'] in ('Completed', 'Retired')]; GR = {k: {x[1] for x in E.A if x[0] == k} for k in 'mw'}
    for e in ev:
        od = sb.get('events/%s' % e['id'])['data'][0]['odds']; o = {x['name']: x['price'] for x in od if x['marketName'] == 'Zwycięzca' and x.get('status') == 'active'}
        if set(o) != {'1', '2'}: continue
        nw = 'Clay' if re.search(r'cegl|clay|Roland|French|Monte|Madryt|Rzym', e['tur'], re.I) else 'Grass' if re.search('Wimbledon|traw', e['tur'], re.I) else 'Hard'; npl = {'Clay': 'mączce', 'Grass': 'trawie', 'Hard': 'twardej nawierzchni'}[nw]
        k, F = None, [[], []]
        for kk in 'mw':
            f = [[x for x in GR[kk] if N.ten_sam(x, y)] for y in (e['h'], e['a'])]
            if sum(map(len, f)) > sum(map(len, F)): k, F = kk, f
        n2 = [max(f, key=lambda x: E.A[(k, x)][1]) if f else None for f in F]; q = N.bez_marzy(o['1'], o['2']); an = None; T, fo, hh = [], [], []
        if None not in n2 and min(E.A[(k, x)][1] for x in n2) >= 20: an = round(E.szansa(k, *n2, nw), 3)
        for n, zz, z in zip((e['h'], e['a']), F, n2):  # to samo nazwisko bywa zapisane na dwa sposoby
            M = [d for d in R if d['k'] == k and {d['Winner'].strip(), d['Loser'].strip()} & set(zz) and d['Comment'] in ('Completed', 'Retired')]
            if not M: T.append('%s: brak dawnych meczów w danych.' % n); fo.append([]); continue
            for m_ in sorted((x_ for x_ in stare['m'] if x_.get('g') == 'ten' and x_.get('s') and n in (x_['h'], x_['a'])), key=lambda x_: x_['start']):  # ostatnie dni z naszej aplikacji: plik z wynikami jest uzupełniany z opóźnieniem
                dt = datetime.fromisoformat(m_['start']).replace(tzinfo=None, hour=0, minute=0, second=0)
                if (dt - M[-1]['Date']).days < 1: continue
                ja = m_['s'][0 if m_['h'] == n else 1]; on = m_['s'][1 if m_['h'] == n else 0]; rw = (m_['a'] if m_['h'] == n else m_['h']).split(); rw = '%s %s.' % (' '.join(rw[1:]) or rw[0], rw[0][0])
                M.append({'k': k, 'Winner': zz[0] if ja > on else rw, 'Loser': rw if ja > on else zz[0], 'Date': dt, 'Surface': nw, 'Wsets': max(ja, on), 'Lsets': min(ja, on), 'WRank': None, 'LRank': None, 'Comment': 'Completed'})
            w = lambda d: d['Winner'].strip() in zz; Y = [d for d in M if d['Date'].year == now.year]; H = [d for d in M if d['Surface'] == nw and (now.replace(tzinfo=None) - d['Date']).days < 730]; ost = M[-1]; rk = next((v_ for v_ in ((d['WRank'] if w(d) else d['LRank']) for d in M[::-1]) if isinstance(v_, (int, float))), None); Y0 = [d for d in M if d['Date'].year == now.year - 1]; st_ = len(Y) < 10; dni = (now.replace(tzinfo=None) - ost['Date']).days
            T.append('%s: w %d roku %d wygr., %d przegr. w głównym cyklu%s, z ostatnich 10 wygrane %d. Na %s przez 2 lata %d z %d. Ranking przy ostatnim meczu: %s, ostatni oficjalny mecz %d.%s.' % (n, now.year - st_, sum(map(w, Y0 if st_ else Y)), len(Y0 if st_ else Y) - sum(map(w, Y0 if st_ else Y)), ' (w tym roku na razie %d wygr., %d przegr.)' % (sum(map(w, Y)), len(Y) - sum(map(w, Y))) if st_ and Y else '', sum(map(w, M[-10:])), npl, sum(map(w, H)), len(H), '%d' % rk if isinstance(rk, (int, float)) else 'brak', ost['Date'].day, ost['Date'].strftime('%m.%Y')) + (' To długa przerwa, więc forma jest niewiadomą.' if dni > 100 else ''))
            fo.append([[d['Date'].strftime('%d.%m'), (d['Loser'] if w(d) else d['Winner']).strip(), '%d:%d' % (((d.get('Wsets') or 0), (d.get('Lsets') or 0)) if w(d) else ((d.get('Lsets') or 0), (d.get('Wsets') or 0))), 'W' if w(d) else 'L', {'Hard': 'twarda', 'Clay': 'mączka', 'Grass': 'trawa'}.get(d['Surface'], '')] for d in M[-5:][::-1]])
        if None not in n2:
            for d in R:
                if d['k'] == k and any(d['Winner'].strip() in x and d['Loser'].strip() in y for x, y in (F, F[::-1])): u = d['Winner'].strip() in F[0]; hh.append([d['Date'].strftime('%Y-%m-%d'), e['h'], e['a'], *(((d.get('Wsets') or 0), (d.get('Lsets') or 0)) if u else ((d.get('Lsets') or 0), (d.get('Wsets') or 0)))])
        T.append('Nasz ranking z dawnych meczów daje: %s %d%%, %s %d%%.' % (e['h'], round(an * 100), e['a'], round(100 - an * 100)) if an is not None else 'Za mało danych, żeby policzyć nasz ranking, więc szansa jest tylko z kursów.')
        yield dict(e, o=[o['1'], o['2']], p=round(q, 3), q=round(q, 3), an=an, mk=rynki('ten', e, od, sb), D=[], W=[], fo=fo, hh=hh[-5:], tx=T, br=[], nie=False, dog=0)


def rozlicz(S, sb, now):
    ot = [m for m in S['m'] if not m.get('s') and not m.get('zw') and datetime.fromisoformat(m['start']) < now - timedelta(hours=1.5)]
    for sp in ('nfl', 'nhl'):
        for d in {datetime.fromisoformat(m['start']).astimezone(ZoneInfo('America/New_York')).strftime('%Y%m%d') for m in ot if m['g'] == sp}:
            for e in modul('nhl').get('https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s' % ({'nfl': 'football/nfl', 'nhl': 'hockey/nhl'}[sp], d))['events']:
                t = {x['homeAway']: x for x in e['competitions'][0]['competitors']}
                for m in ot:
                    if m['g'] == sp and e['status']['type'].get('completed') and (m['h'], m['a']) == tuple(t[w]['team']['displayName'] for w in ('home', 'away')): m['s'] = [int(t[w].get('score') or 0) for w in ('home', 'away')]
    ot = [m for m in ot if m['g'] == 'ten']
    if ot:
        a, b = min(m['start'] for m in ot)[:10], (now + timedelta(days=1)).strftime('%Y-%m-%d'); F = {e['eventId']: e for e in sb.get('events/by-date?currentStatus=finished&startDate=%s+00:00:00&endDate=%s+00:00:00' % (a, b))['data'] if e['sportId'] == 2}
        for m in ot:
            if m['id'] in F: z = F[m['id']].get('metadata', {}); s = [int(z.get(k) or 0) for k in ('homeTeamScore', 'awayTeamScore')]; m.update({'s': s} if max(s) >= 2 else {'zw': 1, 'sp': s})
    I = {m['id']: m for m in S['m']}
    for k in S['k']:
        for l in k['L']:
            m = I[l['id']]
            if l.get('r') is None and (m.get('s') or m.get('zw')): w = -1 if m.get('zw') else wszedl(l['t'], m, m['s']); l['r'] = -1 if w is None else w
        if k.get('r') is None and all(l.get('r') is not None for l in k['L']): k['r'] = int(all(l['r'] for l in k['L'])); k['O'] = round(math.prod(1 if l['r'] == -1 else l['o'] for l in k['L']), 2); print('KUPON', k['g'], k['d'], 'kurs', k['k'], 'wszedł' if k['r'] else 'nie wszedł')


def pomysl(t):
    """Ten sam pomysł, nawet gdy linia jest trochę inna (jak w aplikacji, od 31.12.2026): Seattle -3,5 i Seattle -6,5 to jedno"""
    r = re.match(r'Wygrana (.+?)(?: \(z dogrywką\))?$|(.+?) (?:wygra różnicą|przegra najwyżej|wygra co najmniej)', t); return 'za ' + (r[1] or r[2]) if r else re.sub(r'\d+(?:,\d+)?', '#', t)


def kupony(S, now):
    N = js('sporty-notatki.json', {}); D = {}
    for m in S['m']:  # mecz, którego nie ma już w ofercie (np. wycofanie Noskovej, 1.01.2027), nie trafia do nowych kuponów
        if m['kiedy'] == now.strftime('%d.%m, %H:%M') or datetime.fromisoformat(m['start']) <= now: D.setdefault((m['g'], m['start'][:10]), []).append(m)
    for (g, d), M in sorted(D.items()):
        st = min(datetime.fromisoformat(m['start']) for m in M); jest = [k for k in S['k'] if (k['g'], k['d']) == (g, d)]
        if st <= now or any(k['zam'] for k in jest): continue
        S['k'] = [k for k in S['k'] if (k['g'], k['d']) != (g, d)]; zam = st - now <= timedelta(hours=6); P = {}
        for m in M:
            if m['nie'] or any(N.get(n, {}).get('nie') for n in (m['h'], m['a'])): continue
            C = [('Wygrana %s%s' % (n, ' (z dogrywką)' if m['dog'] else ''), o, p, 0) for n, o, p in ((m['h'], m['o'][0], m['p']), (m['a'], m['o'][1], 1 - m['p']))]
            for t, o, p in m['mk']:
                u = udzial(t, m['D'], m['W']); f = 0
                if u: f = (u[0] + u[2]) / (u[1] + u[3]); f = -9 if min(u[0] / u[1], u[2] / u[3]) < .5 else max(-.1, min(.1, f - p))
                elif re.match('Po(wy|ni)żej', t): f = -9
                if f > -9: C.append((t, o, p, f))
            zle = [n for n, a, p in ((m['h'], m['an'], m['p']), (m['a'], None if m['an'] is None else 1 - m['an'], 1 - m['p'])) if a is not None and a < p - .12]  # analiza wyraźnie nie wierzy w tę stronę
            C = [c for c in C if c[2] >= .5 and c[1] >= 1.1 and not any(n in c[0] for n in zle)]; P[m['id']] = sorted(C, key=lambda c: -(c[1] * c[2] * (1 + .2 * c[3])))
        P = {i: c for i, c in P.items() if c}
        if len(P) < 2: continue
        uz = {}
        for kurs, (lo, hi, mx) in KURSY.items():
            best = None; PK = {i: [x for x in c if kurs != 2 or x[2] >= .6] for i, c in P.items()}; PK = {i: c for i, c in PK.items() if c}
            for n in range(2, mx + 1):
                for ids in itertools.combinations(PK, n):
                    for c in itertools.product(*(PK[i][:6 if n < 4 else 3 if n == 4 else 2] for i in ids if P[i])):
                        o = math.prod(x[1] for x in c)
                        if not lo <= o <= hi or any(uz.get((i, pomysl(x[0])), 0) >= 2 for i, x in zip(ids, c)): continue
                        p = math.prod(x[2] for x in c); v = o * p * math.prod(1 + .2 * x[3] for x in c)
                        if not best or v > best[0]: best = (v, o, p, [dict(id=i, t=x[0], o=x[1], p=round(x[2], 3)) for i, x in zip(ids, c)])
            if not best: continue
            for l in best[3]: uz[(l['id'], pomysl(l['t']))] = uz.get((l['id'], pomysl(l['t'])), 0) + 1
            S['k'].append(dict(g=g, d=d, k=kurs, L=best[3], O=round(best[1], 2), P=round(best[2], 4), kiedy=now.strftime('%d.%m, %H:%M'), zam=zam, r=None)); print('KUPON %s %s kurs %d: %.2f, szansa %.0f%%%s\n      %s' % (g, d, kurs, best[1], 100 * best[2], '' if zam else ' (wstępny)', '; '.join('%s %.2f %.0f%%' % (l['t'], l['o'], 100 * l['p']) for l in best[3])))


def loga(S):
    """Małe loga z ESPN, zapisane na stałe w ../sporty-loga.json"""
    N = modul('nhl'); C = js('sporty-loga.json', {}); import urllib.request
    for g, u in (('nfl', 'football/nfl'), ('nhl', 'hockey/nhl')):
        br = {n for m in S['m'] if m['g'] == g for n in (m['h'], m['a'])} - set(C)
        if not br: continue
        for t in N.get('https://site.api.espn.com/apis/site/v2/sports/%s/teams?limit=50' % u)['sports'][0]['leagues'][0]['teams']:
            t = t['team']
            if t['displayName'] in br:
                b = urllib.request.urlopen(urllib.request.Request('https://a.espncdn.com/combiner/i?img=/i/teamlogos/%s/500/%s.png&w=72&h=72' % (g, t['abbreviation'].lower()), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read()
                if b[:4] == b'\x89PNG': C[t['displayName']] = 'data:image/png;base64,' + base64.b64encode(b).decode()
    json.dump(C, open(os.path.join(G, 'sporty-loga.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return C


def main():
    now = datetime.now(PL); sb = modul('sb_tasiemki'); S = js('sporty.json', {'m': [], 'k': []}); rozlicz(S, sb, now); TN = modul('tenis'); N = js('sporty-notatki.json', {})
    T = {str(t['id']): t['localNames'].get('pl-PL') or '' for t in sb.get('struct')['data']['tournaments']}; u = now.astimezone(UTC); fm = '%Y-%m-%d+%H:%M:%S'; EV = {'nfl': [], 'nhl': [], 'ten': []}
    for e in sorted(sb.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime(fm), (u + timedelta(days=7)).strftime(fm)))['data'], key=lambda e: e['matchDate']):
        n = T.get(str(e['tournamentId']), ''); g = [x.strip() for x in e['matchName'].split('·')]; sp = e['sportId']
        k = 'nfl' if sp == 12 and n.endswith('NFL') else 'nhl' if sp == 3 and n.endswith('NHL') else 'ten' if sp == 2 and TN.DUZE.search(n) and not re.search('ITF|UTR|Challenger|Exhibition|kwalif|debel|juni', n, re.I) and '/' not in e['matchName'] else None
        if k and len(g) == 2: t = sb.pl_time(e['matchDate']).replace(tzinfo=PL); EV[k].append({'g': k, 'id': e['eventId'], 's': t.isoformat(), 'h': g[0], 'a': g[1], 'tur': n.split(' - ')[0]})
    I = {m['id']: m for m in S['m']}
    for k, f in (('nfl', nfl_m), ('nhl', nhl_m), ('ten', ten_m)):
        n = 0
        for m in f(EV[k], sb, now, S) if EV[k] else ():
            m['start'] = m.pop('s'); m['kiedy'] = now.strftime('%d.%m, %H:%M'); m['br'] += [N[x]['t'] for x in (m['h'], m['a']) if N.get(x, {}).get('t')]; I[m['id']] = m; n += 1
            print('%s %s %s – %s: %d%% / %d%%, analiza %s, kursy %.2f / %.2f%s' % (k, m['start'][5:16], m['h'], m['a'], round(100 * m['p']), round(100 - 100 * m['p']), '%d%%' % round(100 * m['an']) if m['an'] is not None else 'brak', *m['o'], ' NIEPEWNY ROZGRYWAJĄCY' if m['nie'] else ''))
        print(k, 'w ofercie', len(EV[k]), 'z analizą', n)
    S['m'] = sorted(I.values(), key=lambda m: m['start']); kupony(S, now); S['kiedy'] = now.strftime('%d.%m, %H:%M')
    zost = {e['id'] for z in EV.values() for e in z} | {l['id'] for k in S['k'] for l in k['L']}; bez = [m for m in S['m'] if m['id'] not in zost and datetime.fromisoformat(m['start']) > now]
    for m in bez: print('WYCOFANY Z OFERTY, usuwam:', m['g'], m['start'][5:16], m['h'], '–', m['a'])
    S['m'] = [m for m in S['m'] if m not in bez]; loga(S)
    json.dump(S, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__': main()
