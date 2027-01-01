#!/usr/bin/env python3
"""Sztos: liczby do analiz piłkarskich (5 lig). Uruchamia go druzyny.py; sam: python3 -I pilka.py --test

Dane: football-data.co.uk (wyniki, xG, strzały, rożne, kartki, faule i średnie kursy bukmacherów, dwa sezony). Aktualizowane ok. 2 razy w tygodniu.
Co z czego, bo tak wypadło w sprawdzianie na rozegranych meczach (26.12.2026):
- szanse 1/X/2 i gole: średnie kursy bez marży. Na 1505 meczach były lepsze od każdego modelu, a dokładanie modelu tylko je psuło;
- rożne, celne strzały, kartki, faule: ocena drużyn połączona z siłą z kursów. Na 1651 meczach wyraźnie lepsze od średniej ligi;
- od 28.12.2026 rożne biorą też pod uwagę strzały, na które pozwala rywal, celne biorą też pod uwagę wszystkie strzały i spodziewane gole, a kartki faule, sędziego, derby i to, jak wyrównany jest mecz (WAGI);
- xG i gole dają ocenę ataku i obrony do opisu w analizie.
"""
import csv, html, io, json, math, os, re, sys, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pogoda, tabela

LIGI = {'E0': 'Premier League', 'SP1': 'La Liga', 'I1': 'Serie A', 'D1': 'Bundesliga', 'F1': 'Ligue 1'}
URL = 'https://football-data.co.uk/'
HL, K = 240, 8
# (kolumny gosp./gość, waga oceny drużyn, wpływ siły z kursów, poprawka średniej, rozrzut na drużynę)
STAT = {'Rzuty rożne': ('HC', 'AC', .5, .4, 1.0), 'Strzały celne': ('HST', 'AST', .5, .4, 1.03), 'Faule': ('HF', 'AF', 1, 0, .98), 'Kartki': ('HY', 'AY', .5, -.1, .99)}
# Wagi z regresji Poissona na 13 202 meczach pięciu lig (2019-2026, 28.12.2026). Uczone na starszych sezonach i sprawdzone na sezonach 2023-25 oraz 2025-27: lepsze od starych wag w obu
# (celne ok. 7 i 2,4 odchylenia, kartki 4,2 i 6, faule 4,8 i 3,4). Rożne: liczą się też strzały, na które pozwala rywal; na liniach pięciu sezonów lepiej o 4 odchylenia dla drużyny i 2 dla sumy meczu. Zmęczenie, faza sezonu i pogoda nic nie dodawały.
# 31.12.2026, wniosek z przegranych „poniżej” na faworytów z 30.12 (Arsenal, Chelsea, Newcastle, Brentford): na 4309 meczach 18 lig z całego 2026 roku celnych było stale o 3,4% więcej, niż mówiła prognoza
# (6 odchyleń), a rożnych tym więcej, im większy faworyt (3,7 odchylenia). Stąd celne '1' .021 -> .055 i rożne 'sila' .18 -> .217. Liczone bez sprawdzanego okresu: celne lepsze w 4 okresach z 4, rożne w 3 z 4 (zysk mały, ale prognoza przestała być zaniżona).
WAGI = {'Rzuty rożne': {'domc': -.08, 'A': .41, 'B': .37, 'sila': .217, 'strzB': .25, 'gole': .04},
        'Strzały celne': {'1': .055, 'dom': -.094, 'A': .269, 'B': .148, 'sila': .206, 'strzA': .319, 'strzB': .429, 'gole': .23},
        'Kartki': {'1': -.043, 'dom': .027, 'A': .514, 'B': .592, 'sila': -.066, 'fauA': .27, 'fauB': .296, 'rowny': .313, 'sedzia': .373, 'derby': .159},
        'Faule': {'1': -.016, 'dom': .005, 'A': .962, 'B': .968, 'sila': -.013, 'rowny': .134, 'derby': .07, 'gole': -.039}}
# Własna ocena meczu bez kursów (28.12.2026): gole, celne, strzały i rożne obu drużyn oraz odpoczynek. Na 7826 meczach z lat 2022-2026 lepsza od samych goli (błąd 0,984 i 0,983 zamiast 0,988 i 0,991),
# ale kursy dalej lepsze (0,966 i 0,970), a dołożenie jej do kursów w żadnej proporcji nie pomagało. Gdy my i kursy wskazujemy innego faworyta (686 meczów), nasz wygrał w 27%, ten z kursów w 44%.
WLASNE = {'g': (.597, .488), 's': (.391, .269), 'h': (.318, .333), 'c': (.283, .263)}
DERBY = {frozenset(x.split('/')) for x in ("Arsenal/Tottenham|Liverpool/Everton|Man City/Man United|Chelsea/Tottenham|Chelsea/Arsenal|Man United/Liverpool|Man United/Leeds|Crystal Palace/Brighton|Newcastle/Sunderland|Fulham/Chelsea|"
         "Real Madrid/Ath Madrid|Real Madrid/Barcelona|Sevilla/Betis|Barcelona/Espanol|Ath Bilbao/Sociedad|Valencia/Levante|Valencia/Villarreal|Inter/Milan|Roma/Lazio|Juventus/Torino|Juventus/Inter|Genoa/Sampdoria|"
         "Dortmund/Schalke 04|Dortmund/Bayern Munich|FC Koln/M'gladbach|Hertha/Union Berlin|Hamburg/Werder Bremen|Hamburg/St Pauli|Paris SG/Marseille|Lyon/St Etienne|Nice/Monaco|Lens/Lille|Lyon/Marseille").split('|')}
P = lambda k, l: math.exp(-l) * l ** k / math.factorial(k)
lg = lambda x: math.log(max(1e-9, x))


def csvy(sciezka):
    # serwer nie lubi szybkiego pobierania: skończony sezon zapisany na stałe, bieżący na 2 godziny (../kursy/fd, poza repozytorium)
    k = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kursy', 'fd', sciezka.replace('/', '_')); now = datetime.now(); y = now.year % 100 - (now.month < 7)
    if os.path.exists(k) and (('/%02d%02d/' % (y - 1, y)) in sciezka or time.time() - os.path.getmtime(k) < 7200): return list(csv.DictReader(open(k, encoding='utf-8', newline='')))
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(URL + sciezka, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read()
            t = b.decode('utf-8-sig', 'replace'); os.makedirs(os.path.dirname(k), exist_ok=True); open(k, 'w', encoding='utf-8', newline='').write(t); return list(csv.DictReader(io.StringIO(t)))
        except OSError:
            if i == 2: raise
            time.sleep(4 * (i + 1))


def f(r, k):
    try: return float(r[k])
    except (KeyError, ValueError, TypeError): return None


def para(r, a, b):
    x = (f(r, a), f(r, b)); return None if None in x else x


def dane(now):
    """{liga: rozegrane mecze}, nadchodzące mecze z kursami"""
    y = now.year % 100 - (now.month < 7); S = ['%02d%02d' % (y - 1, y), '%02d%02d' % (y, y + 1)]
    with ThreadPoolExecutor(3) as ex:
        R = list(ex.map(lambda x: csvy('mmz4281/%s/%s.csv' % x), [(s, l) for l in LIGI for s in S])); N = csvy('fixtures.csv')
    out = {}
    for i, l in enumerate(LIGI):
        out[l] = sorted((dict(r, t=datetime.strptime(r['Date'], '%d/%m/%Y')) for r in R[2 * i] + R[2 * i + 1] if r.get('FTHG')), key=lambda r: r['t'])
        if l in ESPNK: out[l] += dograne(l, out[l], now)
    return out, [r for r in N if r.get('Div') in LIGI]


ESPNK = {'E0': 'eng.1', 'E1': 'eng.2', 'E2': 'eng.3', 'E3': 'eng.4', 'SC0': 'sco.1', 'P1': 'por.1', 'SP1': 'esp.1', 'SP2': 'esp.2', 'I1': 'ita.1', 'I2': 'ita.2', 'D1': 'ger.1', 'D2': 'ger.2', 'F1': 'fra.1', 'F2': 'fra.2', 'N1': 'ned.1', 'B1': 'bel.1', 'T1': 'tur.1', 'G1': 'gre.1'}


def dograne(kod, G, now, dni=5):
    """Mecze z ostatnich dni, których football-data jeszcze nie ma (odświeża się ok. 2 razy w tygodniu): wyniki, rożne, strzały, faule i kartki z listy meczów ESPN, jedno zapytanie na ligę i dzień.
    Na 52 meczach z 26-27.12.2026 rożne, celne i faule zgadzały się w 51-49 meczach, różnice o 1 (30.12.2026). Zakończone dni są zapisane na stałe w ../kursy/fd/dograne.json."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kursy', 'fd', 'dograne.json'); dzis = now.replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0)
    try: C = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): C = {}
    if not G: return []
    T = {x for r in G[-400:] for x in (r['HomeTeam'], r['AwayTeam'])}; mam = {(r['HomeTeam'], r['AwayTeam']) for r in G if r['t'] > dzis - timedelta(days=dni + 3)}; od = max(G[-1]['t'], dzis - timedelta(days=dni)); out = []; zm = False
    for i in range((dzis - od).days + 1):
        t = od + timedelta(days=i); k = '%s|%s' % (kod, t.strftime('%Y-%m-%d')); x = C.get(k)
        if not x or not x['ok'] and time.time() - x['kiedy'] > 600:
            try: E = json.loads(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s' % (ESPNK[kod], t.strftime('%Y%m%d')), headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read() or b'{"events": []}')['events']
            except (OSError, ValueError, KeyError): continue
            time.sleep(.4); x = {'kiedy': time.time(), 'ok': t < dzis and all(e['status']['type'].get('completed') for e in E), 'm': []}
            for e in E:
                c = e['competitions'][0]; D = {z['homeAway']: z for z in c['competitors']}; kar = {z['team']['id']: [0, 0] for z in D.values()}
                if not e['status']['type'].get('completed') or e['status']['type']['name'] not in ('STATUS_FULL_TIME', 'STATUS_FINAL'): continue
                for z in c.get('details') or []:
                    q = kar.get((z.get('team') or {}).get('id'))
                    if q: q[1 if z.get('redCard') else 0] += bool(z.get('redCard') or z.get('yellowCard'))
                r = {'Div': kod, 'Date': t.strftime('%d/%m/%Y'), 'HomeTeam': D['home']['team']['displayName'], 'AwayTeam': D['away']['team']['displayName'], 'FTHG': D['home']['score'], 'FTAG': D['away']['score'], 'espn': 1}
                for s_, a, b in (('home', 'H', 'HY HR'), ('away', 'A', 'AY AR')):
                    v = {z['name']: z.get('displayValue') for z in D[s_].get('statistics', [])}
                    if float(v.get('totalShots') or 0) + float(v.get('wonCorners') or 0) > 0: r.update({a + 'C': v.get('wonCorners'), a + 'ST': v.get('shotsOnTarget'), a + 'S': v.get('totalShots'), a + 'F': v.get('foulsCommitted')}); r.update(zip(b.split(), map(str, kar[D[s_]['team']['id']])))
                x['m'].append(r)
            C[k] = x; zm = True
        for r in x['m']:
            H, A = nazwa(r['HomeTeam'], T), nazwa(r['AwayTeam'], T)
            if H and A and (H, A) not in mam: out.append(dict(r, HomeTeam=H, AwayTeam=A, t=t)); mam.add((H, A))
    if zm:
        try: C = dict(json.load(open(p, encoding='utf-8')), **{k: v for k, v in C.items() if k.startswith(kod + '|')})
        except (OSError, ValueError): pass
        json.dump({k: v for k, v in C.items() if k[-10:] >= (dzis - timedelta(days=30)).strftime('%Y-%m-%d')}, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return out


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


def sedzia(G, s):
    """[mecze, średnio żółtych] sędziego; None, gdy nieznany"""
    q = [sum(para(x, 'HY', 'AY')) for x in G if s and x.get('Referee') == s and para(x, 'HY', 'AY')]; return (len(q), sum(q)) if q else None


def sedziowie(now):
    """Sędziowie z komunikatów EFL (Championship, League One i Two) i Premier League, zwykle 2-5 dni przed meczem: {(dzień, gospodarz, gość): 'T Parsons'}. Kopia na 6 godzin w ../kursy/sedziowie.json: 'm' EFL, 'p' Premier League, 'r' wpisani ręcznie (mają pierwszeństwo)"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kursy', 'sedziowie.json'); S = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'kiedy': '', 'm': []}
    if S['kiedy'] < (now.replace(tzinfo=None) - timedelta(hours=6)).isoformat():
        try:
            pob = lambda u: urllib.request.urlopen(urllib.request.Request('https://www.efl.com' + u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read().decode('utf-8', 'replace'); M = {}
            for u in sorted(set(re.findall(r'/news/20\d\d/\w+/\d+/referee-appointments[\w-]*/', pob('/news/'))))[:3]:
                t = pob(u)
                for x, y in (('\\u003C', '<'), ('\\u003E', '>'), ('\\u002F', '/')): t = t.replace(x, y)
                d = m = None
                for l in (html.unescape(z).strip() for z in re.sub(r'<[^>]+>', '\n', t).split('\n')):
                    q = re.match(r'\w+day,? (\d+)\w\w (\w+) (20\d\d)$', l)
                    if q: d = datetime.strptime(' '.join(q.groups()), '%d %B %Y').strftime('%Y-%m-%d'); continue
                    q = re.match(r'(.+?) v (.+?) \(\d+[:.]\d\d\)$', l)
                    if q: m = q.groups(); continue
                    q = re.match(r'Referee: (\S+) (.+)$', l)
                    if q and d and m: M[d, m[0], m[1]] = q[1][0] + ' ' + q[2]; m = None
            if M: S = dict(S, kiedy=now.replace(tzinfo=None).isoformat(), m=[[*x, y] for x, y in M.items()]); json.dump(S, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception as e: print('  sędziowie EFL niedostępni:', type(e).__name__)
        try:
            api = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.premierleague.com'}), timeout=20)); M = {}
            for c in api('https://api.premierleague.com/content/premierleague/TEXT/EN/?limit=15&offset=0&tagNames=franchise%3Areferees')['content']:
                k = re.search(r'referee appointments: Matchweek (\d+)', c.get('title') or '', re.I); q = re.search(r'of the (20\d\d)/\d\d', c.get('body') or '')
                if not k or not q: continue
                Q = {m['matchId']: m for m in api('https://sdp-prem-prod.premier-league-prod.pulselive.com/api/v1/competitions/8/seasons/%s/matchweeks/%s/matches' % (q[1], k[1]))['data']}
                for i, r in re.findall(r'data-match-reference="(\d+)"(?:(?!data-match-reference).)*?<strong>Referee:</strong>(?:&nbsp;|\s)*([^.<(]+)', c['body'], re.S):
                    r = html.unescape(r).split()
                    if i in Q and len(r) > 1: M[Q[i]['kickoff'][:10], Q[i]['homeTeam']['name'], Q[i]['awayTeam']['name']] = r[0][0] + ' ' + ' '.join(r[1:])
            if M: S = dict(S, p=[[*x, y] for x, y in M.items()]); json.dump(S, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception as e: print('  sędziowie Premier League niedostępni:', type(e).__name__, e)
    return {tuple(x[:3]): x[3] for x in S['m'] + S.get('p', []) + S.get('r', [])}


def staty(Z, h, a, lam, w=None, sed=None):
    """w: szanse 1/X/2, sed: wynik sedzia(). Bez w liczy starymi wagami."""
    out = {}; L = math.log; q = lam or (1, 1); T = (h, a); mk = sum(Z['Kartki'][:2])
    for n, (_x, _y, u, e, s) in STAT.items():
        if w and lam and n in WAGI:
            mu, A, B = Z[n][:2], *Z[n][2:]; st, fa = Z['Strzały'], Z['Faule']; o = []
            for i in (0, 1):
                t, r = T[i], T[1 - i]
                c = {'1': 1, 'dom': i == 0, 'domc': .5 - i, 'A': L(A.get(t, 1)), 'B': L(B.get(r, 1)), 'sila': L(q[i] / q[1 - i]), 'gole': L(sum(q) / 2.7), 'strzA': L(st[2].get(t, 1)), 'strzB': L(st[3].get(r, 1)), 'fauA': L(fa[2].get(t, 1)), 'fauB': L(fa[3].get(r, 1)),
                     'rowny': .35 - abs(w[0] - w[2]), 'sedzia': L((sed[1] + 15 * mk) / (sed[0] + 15) / mk) if sed else 0, 'derby': frozenset(T) in DERBY}
                o.append(mu[i] * math.exp(sum(v * c[k] for k, v in WAGI[n].items())))
            out[n] = o; continue
        mh, ma, A, B = Z[n]; b = (mh, ma); p = (mh * A.get(h, 1) * B.get(a, 1), ma * A.get(a, 1) * B.get(h, 1))
        out[n] = [s * p[i] ** u * b[i] ** (1 - u) * (q[i] / q[1 - i]) ** (e / 2) for i in (0, 1)]
    return out


nrm = lambda x: re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFD', x.lower().replace('ł', 'l').replace('ø', 'o')).encode('ascii', 'ignore').decode()).strip()
INNE = {'manchester city': 'Man City', 'manchester united': 'Man United', 'nottingham forest': "Nott'm Forest", 'newcastle united': 'Newcastle', 'wolverhampton wanderers': 'Wolves', 'wolverhampton': 'Wolves',
        'atletico madryt': 'Ath Madrid', 'atletico madrid': 'Ath Madrid', 'atletico': 'Ath Madrid', 'athletic bilbao': 'Ath Bilbao', 'athletic club': 'Ath Bilbao', 'real madryt': 'Real Madrid', 'real sociedad': 'Sociedad', 'real betis': 'Betis',
        'rayo vallecano': 'Vallecano', 'espanyol': 'Espanol', 'celta vigo': 'Celta', 'deportivo la coruna': 'La Coruna', 'deportivo de a coruna': 'La Coruna', 'deportivo': 'La Coruna', 'internazionale': 'Inter', 'stade rennais': 'Rennes', 'fc cologne': 'FC Koln', 'inter mediolan': 'Inter', 'ac milan': 'Milan', 'as roma': 'Roma', 'hellas werona': 'Verona', 'hellas verona': 'Verona',
        'bayern monachium': 'Bayern Munich', 'bayern': 'Bayern Munich', 'borussia dortmund': 'Dortmund', 'bayer leverkusen': 'Leverkusen', 'rb lipsk': 'RB Leipzig', 'borussia monchengladbach': "M'gladbach", 'eintracht frankfurt': 'Ein Frankfurt',
        'fc koln': 'FC Koln', 'kolonia': 'FC Koln', 'mainz 05': 'Mainz', 'union berlin': 'Union Berlin', 'fc st pauli': 'St Pauli', 'hamburger sv': 'Hamburg', 'schalke 04': 'Schalke 04',
        'sheffield wednesday': 'Sheffield Weds', 'queens park rangers': 'QPR', 'qpr': 'QPR', 'west bromwich albion': 'West Brom', 'peterborough united': 'Peterboro', 'peterborough': 'Peterboro', 'bristol rovers': 'Bristol Rvs', 'milton keynes dons': 'Milton Keynes Dons', 'mk dons': 'Milton Keynes Dons',
        'sporting': 'Sp Lisbon', 'sporting cp': 'Sp Lisbon', 'braga': 'Sp Braga', 'sporting braga': 'Sp Braga', 'vitoria guimaraes': 'Guimaraes', 'vitoria de guimaraes': 'Guimaraes', 'heart of midlothian': 'Hearts', 'sporting lizbona': 'Sp Lisbon', 'sporting gijon': 'Sp Gijon', 'rc celta fortuna': 'Celta B', 'real sociedad ii': 'Sociedad B', 'saint etienne': 'St Etienne', 'karlsruher sc': 'Karlsruhe', 'fortuna sittard': 'For Sittard',
        'oh leuven': 'Oud-Heverlee Leuven', 'zultewaregem': 'Waregem', 'waaslandbeveren': 'Beveren', 'union stgilloise': 'St. Gilloise', 'union saintgilloise': 'St. Gilloise', 'sinttruidense': 'St Truiden', 'sinttruiden': 'St Truiden',
        'istanbul basaksehir': 'Buyuksehyr', 'basaksehir': 'Buyuksehyr', 'erzurum bb': 'Erzurumspor', 'amed sfk': 'Amedspor', 'goztepe': 'Goztep', 'olympiacos': 'Olympiakos', 'olympiakos pireus': 'Olympiakos', 'asteras tripoli': 'Asteras Tripolis', 'levadiakos': 'Levadeiakos',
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


def klucze(L, h, a, H, Y, w, lam, st, Z, G, derby, sed):
    """Co rozstrzyga ten mecz: 2-3 rzeczy, którymi ten mecz najbardziej różni się od przeciętnego (tekst do karty w analizie)"""
    K = []; n = lambda x, k=1: ('%.*f' % (k, x)).replace('.', ','); pr = lambda x: '%.0f%%' % (100 * x); T = (h, a); i = 0 if w[0] >= w[2] else 1; p = max(w[0], w[2]); g = sum(lam); lig = sum(Z['gra'][:2])
    if p >= .6: K.append(((p - .5) * 6, 'Wyraźny faworyt: %s (%s szans na wygraną). Pytanie, jak szybko otworzy wynik, bo %s zapewne nastawi się na obronę.' % (T[i], pr(p), T[1 - i])))
    elif abs(w[0] - w[2]) < .08: K.append((1 - abs(w[0] - w[2]) * 6, 'Bardzo wyrównany mecz: %s %s, %s %s, remis %s. W takich meczach jest zwykle więcej fauli i kartek.' % (h, pr(w[0]), a, pr(w[2]), pr(w[1]))))
    if abs(g / 2.75 - 1) > .1: K.append((abs(g / 2.75 - 1) * 6, 'Kursy zapowiadają %s goli niż zwykle: średnio %s na mecz (typowo ok. 2,8).' % ('więcej' if g > 2.75 else 'mniej', n(g))))
    for m, x in (('Kartki', 'żółtych kartek'), ('Rzuty rożne', 'rzutów rożnych'), ('Strzały celne', 'celnych strzałów')):
        s, u = sum(st[m]), sum(Z[m][:2]); q = s / u - 1
        if abs(q) > {'Kartki': .1, 'Rzuty rożne': .06, 'Strzały celne': .08}[m]:
            pw = ''
            if m == 'Kartki' and q > 0: pw = ' To derby, a w nich jest ok. 17% więcej kartek.' if derby else ' Sędzia %s pokazuje ich dużo.' % L['s'][0] if L.get('s') and L['s'][2] > L['s'][3] * 1.08 else ''
            K.append((abs(q) * {'Kartki': 6, 'Rzuty rożne': 9, 'Strzały celne': 7}[m], 'Zapowiada się %s %s niż zwykle w tej lidze: ok. %s (średnia %s).%s' % ('więcej' if q > 0 else 'mniej', x, n(s), n(u), pw)))
    for j, t in enumerate(T):
        f = L['f'][j]
        if f and f[4] is not None and f[0] >= 5:
            q, v = f[2] - f[4], f[3] - f[5]
            if abs(q) >= .5: K.append((abs(q) * 1.5, '%s: w ostatnich %d meczach %s gola na mecz przy sytuacjach wartych %s. %s' % (t, f[0], n(f[2]), n(f[4]), 'Taka skuteczność zwykle nie trwa długo.' if q > 0 else 'Gra jest lepsza, niż pokazują wyniki.')))
            if abs(v) >= .6: K.append((abs(v) * 1.3, '%s: w ostatnich %d meczach %s straconego gola na mecz przy sytuacjach rywali wartych %s. %s' % (t, f[0], n(f[3]), n(f[5]), 'W obronie było sporo pecha.' if v > 0 else 'Tyle szczęścia w obronie zwykle nie trwa długo.')))
    A, B = Z['Strzały'][2:]
    for j, (x, y) in enumerate(((H, Y), (Y, H))):
        q = A.get(x, 1) * B.get(y, 1)
        if q >= 1.2: K.append(((q - 1) * 4, '%s: zapowiada się dużo strzałów, ok. %s, czyli o %.0f%% więcej niż przeciętna drużyna, bo rywal na wiele pozwala.' % (T[j], n(Z['Strzały'][j] * q, 0), 100 * (q - 1)) if B.get(y, 1) >= 1.08 else '%s: zapowiada się dużo strzałów, ok. %s, czyli o %.0f%% więcej niż przeciętna drużyna.' % (T[j], n(Z['Strzały'][j] * q, 0), 100 * (q - 1))))
    o = L['o']
    if None not in o and abs(o[0] - o[1]) >= 3 and min(o) <= 4: K.append((.9, 'Odpoczynek: %s gra po %d dniach przerwy, a %s po %d (liczone mecze ligowe).' % (h, o[0], a, o[1])))
    P_ = L.get('pog')
    if P_ and P_['d'] >= pogoda.WIATR: K.append((3, 'Bardzo silny wiatr: ok. %d km/h, w porywach %d km/h. W takich meczach padało mniej goli, niż zapowiadały kursy (2,7 zamiast 2,85).' % (P_['w'], P_['g'])))
    elif P_ and P_['r'] >= 4: K.append((1, 'Mocny deszcz w czasie meczu (ok. %s mm). W takich meczach było trochę więcej kartek, a goli tyle samo.' % n(P_['r'])))
    return [x for _, x in sorted(K, key=lambda z: -z[0])[:3]]


def wlasna(Z, h, a, od):
    """Oczekiwane gole obu drużyn z samych wyników i statystyk; od: dni od ostatniego meczu obu drużyn"""
    o = []; T = (h, a); L = math.log; krotko = [x is not None and x <= 3 for x in od]
    for i in (0, 1):
        s = -.007 - .005 * (.5 - i) + .027 * krotko[i] - .034 * krotko[1 - i]
        for k, n in (('g', 'Bramki'), ('s', 'Strzały celne'), ('h', 'Strzały'), ('c', 'Rzuty rożne')): s += WLASNE[k][0] * L(Z[n][2].get(T[i], 1)) + WLASNE[k][1] * L(Z[n][3].get(T[1 - i], 1))
        o.append(Z['Bramki'][i] * math.exp(s))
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
    G, N = dane(now); teraz = now.replace(tzinfo=None); Z = {}; SE = sedziowie(now)
    print('Piłka: statystyki do meczów z', max(r['t'] for g in G.values() for r in g).strftime('%d.%m.%Y'), '(football-data.co.uk). Nie zna kontuzji ani składów.')
    for _s, d, t, l, h, a, an in L:
        k = next((c for c, n in LIGI.items() if n == l or l.endswith(' - ' + n)), None); T = {x for r in G[k] for x in (r['HomeTeam'], r['AwayTeam'])} if k else ()
        H, Y = nazwa(h, T), nazwa(a, T)
        if not H or not Y: print('  brak danych (inne rozgrywki albo nieznana nazwa: dopisz ją do INNE w pilka.py):', l, h, '–', a); continue
        if k not in Z:
            z = lambda f_: ucz([(r['t'], r['HomeTeam'], r['AwayTeam'], f_(r)) for r in G[k]], teraz)
            Z[k] = dict({n: z(lambda r, v=v: para(r, v[0], v[1])) for n, v in STAT.items()}, gra=z(sygnal), Strzały=z(lambda r: para(r, 'HS', 'AS')), Bramki=z(lambda r: para(r, 'FTHG', 'FTAG')))
        r = next((r for r in N if r['HomeTeam'] == H and r['AwayTeam'] == Y), None)
        ref = (r or {}).get('Referee') or next((v for (d_, x, y), v in SE.items() if d_ == d and nazwa(x, T) == H and nazwa(y, T) == Y), None)
        if not r or not z_kursow(r): r = superbet(d, H, Y, T) or r
        if r and ref: r = dict(r, Referee=ref)  # kursy Superbetu nie mają sędziego, a on zmienia prognozę kartek
        q = z_kursow(r) if r else None
        gra = Z[k]['gra']; own = (gra[0] * gra[2][H] * gra[3][Y], gra[1] * gra[2][Y] * gra[3][H]); lam = q[2] if q else own; S = macierz(*lam); w, o25 = x12(S)
        if q: w, o25 = q[0], q[1]
        sed = sedzia(G[k], r and r.get('Referee')); st = staty(Z[k], H, Y, lam, w, sed); fav = w.index(max(w)) if max(w) >= .5 else None  # przy wyraźnym faworycie wynik ma być zgodny z jego wygraną
        wyn = max((S[i][j], i, j) for i in range(6) for j in range(6) if fav is None or (i > j) - (i < j) == 1 - fav)[1:]
        print('  %s %s %s – %s: ph:%.0f,pd:%.0f,pa:%.0f, przewidywany wynik %d:%d%s' % (d[5:], t, h, a, w[0] * 100, w[1] * 100, w[2] * 100, *wyn, ' | w aplikacji %s' % '/'.join(map(str, an)) if an else ''))
        print('      źródło szans: %s; powyżej 2,5 gola %.0f%%; same wyniki i xG dałyby %.0f/%.0f/%.0f%s' % (('kursy Superbetu' if r.get('sb') else 'średnie kursy') + ' %.2f / %.2f / %.2f' % tuple(q[3]) if q else 'MODEL (brak kursów: szanse mniej pewne)', o25 * 100, *[x * 100 for x in x12(macierz(*own))[0]], '; sędzia ' + r['Referee'] if r and r.get('Referee') else ''))
        print('      st:[["Gole", %.2f, %.2f], %s]' % (*lam, ', '.join('["%s", %.1f, %.1f]' % (n, *v) for n, v in st.items())))
        if wynik is not None:
            x = wynik['|'.join((d, h, a))] = liczby(G[k], H, Y, S, st, r, datetime.strptime(d, '%Y-%m-%d')); pg = pogoda.pogoda(H, d, t)
            if pg: x['pog'] = pg; print('      pogoda: %d°C, deszcz %.1f mm, wiatr %d km/h, porywy %d, średni wiatr z doby %d' % tuple(pg[z] for z in 'trwgd'), '<<< SILNY WIATR' if pg['d'] >= pogoda.WIATR else '')
            tb = tabela.karta(k, G[k], H, Y, h.strip(), a, datetime.strptime(d + t, '%Y-%m-%d%H:%M'), teraz)
            if tb:
                x['tab'] = tb
                for z in tb['t']: print('      stawka:', z[0], '|', z[1], '|', z[2], z[3])
                for n_, z in zip((h, a), tb.get('xi', ())): print('      skład (przewidywany):', n_, '|', z)
            x['kl'] = klucze(x, h.strip(), a, H, Y, w, lam, st, Z[k], G[k], frozenset((H, Y)) in DERBY, sed); x['_st'] = [['Gole'] + [round(z, 2) for z in lam]] + [[n] + [round(z, 1) for z in v] for n, v in st.items()]
            # to samo w całości na własnych liczbach (tryb OFF, wlasne.py)
            lw = wlasna(Z[k], H, Y, x['o']); SW = macierz(*lw); ww, uw = x12(SW); sw = staty(Z[k], H, Y, lw, ww, sed); fw = ww.index(max(ww)) if max(ww) >= .5 else None
            y = liczby(G[k], H, Y, SW, sw, r, datetime.strptime(d, '%Y-%m-%d')); y['wl'] = [round(100 * z) for z in ww] + [round(100 * uw)]
            if pg: y['pog'] = pg
            if tb: y['tab'] = tb
            y['kl'] = [z.replace('Kursy zapowiadają', 'Moje liczby zapowiadają') for z in klucze(y, h.strip(), a, H, Y, ww, lw, sw, Z[k], G[k], frozenset((H, Y)) in DERBY, sed)]
            x['_w'] = {'k': (lam, w, o25), 'on': (H, Y), 'lic': y, 'S': SW, 'w': ww, 'lam': lw, 'st': sw, 's': list(max((SW[i][j], i, j) for i in range(6) for j in range(6) if fw is None or (i > j) - (i < j) == 1 - fw)[1:]),
                       'r': [[Z[k][n][q].get(t, 1) for n in ('Bramki', 'Strzały', 'Strzały celne') for q in (2, 3)] for t in (H, Y)]}
            v, u = x12(macierz(*wlasna(Z[k], H, Y, x['o']))); x['wl'] = [round(100 * z) for z in v] + [round(100 * u)]; print('      WŁASNA OCENA bez kursów: %d/%d/%d, powyżej 2,5 gola %d%%' % tuple(x['wl']))
            for z in x['kl']: print('      klucz:', z)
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
                d0 = r['t']; H = [x for x in g[:i] if x['t'] < d0]; z = lambda f_: ucz([(x['t'], x['HomeTeam'], x['AwayTeam'], f_(x)) for x in H], d0); M = z(sygnal); Z = {k: z(lambda x, v=v: para(x, v[0], v[1])) for k, v in STAT.items()}; Z['Strzały'] = z(lambda x: para(x, 'HS', 'AS'))
            h, a = r['HomeTeam'], r['AwayTeam']; w = x12(macierz(M[0] * M[2].get(h, .85) * M[3].get(a, 1.15), M[1] * M[2].get(a, .85) * M[3].get(h, 1.15)))[0]; y = para(r, 'FTHG', 'FTAG'); k = 0 if y[0] > y[1] else 1 if y[0] == y[1] else 2
            n += 1; e[0] -= lg(q[0][k]); e[1] -= lg(w[k]); e[2] += q[0][k] == max(q[0])
            for m, v in staty(Z, h, a, q[2], q[0], sedzia(H, r.get('Referee'))).items():
                p = para(r, *STAT[m][:2])
                if p:
                    for j in (0, 1): s[m][0] += abs(p[j] - v[j]) / 2; s[m][1] += abs(p[j] - Z[m][j]) / 2
    print('Piłka, ostatnie %d dni, %d meczów. Błąd szans (mniej = lepiej): kursy %.4f, własny model %.4f; faworyt kursów wygrał w %.0f%%' % (dni, n, e[0] / n, e[1] / n, e[2] / n * 100))
    print('  średni błąd na drużynę (nasz / średnia ligi):', ', '.join('%s %.2f / %.2f' % (k, v[0] / n, v[1] / n) for k, v in s.items()))


if __name__ == '__main__':
    if '--test' in sys.argv: test(datetime.now())
    else: sys.exit(__doc__)
