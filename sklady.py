#!/usr/bin/env python3
"""Sztos: oficjalne składy tuż przed meczem (dane ESPN). Nic nie zmienia w aplikacji, tylko wypisuje.

  python3 -I sklady.py ../index.html                  # mecze zaczynające się w ciągu 100 minut (Premier League i NBA)
  python3 -I sklady.py ../index.html --dzien 2026-12-27   # sprawdzian na rozegranym dniu

Piłka: skład jest ok. godziny przed meczem. „Stały” = zaczynał co najmniej 4 z ostatnich 6 meczów ligowych. Wypisuje stałych poza składem i strzelców z kuponów, którzy nie zaczynają.
NBA: kontuzje według ESPN; oficjalny raport PDF jest dokładniejszy i to on decyduje.
Wynik służy do kuponów jeszcze nieułożonych i do opisu meczu. Postawionych kuponów nie zmieniamy.
"""
import importlib.util, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PL = ZoneInfo('Europe/Warsaw')
A = 'https://site.api.espn.com/apis/site/v2/sports/'


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def get(x):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(A + x, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except (OSError, ValueError):
            if i == 2: raise
            time.sleep(1 + i)


def sklad(i):
    """{drużyna: {zawodnik: czy zaczyna}}; pusto, gdy składu jeszcze nie ma"""
    return {r['team']['displayName']: {p['athlete']['displayName']: bool(p.get('starter')) for p in r.get('roster', [])} for r in get('soccer/eng.1/summary?event=' + i).get('rosters', [])}


def main():
    s = open(sys.argv[1], encoding='utf-8').read(); ln = modul('linie'); now = datetime.now(PL); dz = sys.argv[sys.argv.index('--dzien') + 1] if '--dzien' in sys.argv else None
    czas = lambda e: datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(PL)
    bliski = lambda e: czas(e).strftime('%Y-%m-%d') == dz if dz else timedelta(0) < czas(e) - now < timedelta(minutes=100)
    d = datetime.fromisoformat(dz).replace(tzinfo=PL) if dz else now
    mecze = lambda sp, K: list({e['id']: e for k in K for e in get(sp + '/scoreboard?limit=600&dates=' + k)['events']}.values())  # ESPN nie przyjmuje zakresów, więc miesiące albo dni
    E = mecze('soccer/eng.1', sorted({(d - timedelta(days=x)).strftime('%Y%m') for x in (-1, 0, 28, 56)})); W = [e for e in E if bliski(e)]
    strz = {}  # strzelcy z kuponów dnia: (gospodarz, gość) -> nazwiska
    for b in json.loads(re.search(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND', s, re.S)[1]):
        for l in b['L']:
            m = re.match(r'(.+): [12]\+ celn', l[6])
            if m and l[0] == 'f' and (not dz or l[1] == dz): strz.setdefault((l[4], l[5]), set()).add(m[1])
    strony = lambda e: [next(c['team']['displayName'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == w) for w in ('home', 'away')]
    for e in sorted(W, key=czas):
        h, a = strony(e); S = sklad(e['id']); print('\n⚽ %s %s – %s' % (czas(e).strftime('%d.%m %H:%M'), h, a))
        if not any(any(v.values()) for v in S.values()): print('  składu jeszcze nie ma (zwykle jest ok. 60 minut przed meczem)'); continue
        for t in (h, a):
            P = sorted((x for x in E if t in strony(x) and czas(x) < czas(e) and x['status']['type'].get('completed')), key=czas)[-6:]
            with ThreadPoolExecutor(6) as ex: L = [x.get(t, {}) for x in ex.map(lambda x: sklad(x['id']), P)]
            ile = {}
            for x in L:
                for z, g in x.items(): ile[z] = ile.get(z, 0) + g
            brak = sorted(((n, z, 'na ławce' if z in S[t] else 'poza kadrą') for z, n in ile.items() if n >= 4 and not S[t].get(z)), reverse=True)
            print('  %s: bez %s' % (t, ', '.join('%s (%s, zaczynał %d z %d)' % (z, g, n, len(L)) for n, z, g in brak)) if brak else '  %s: wszyscy stali zawodnicy grają' % t)
        ma = {' '.join(sorted(ln.nrm(z).split())): g for v in S.values() for z, g in v.items()}
        for (x, y), Z in strz.items():
            if ln.ta_sama(h, x, False) and ln.ta_sama(a, y, False):
                for z in sorted(Z): print('  strzelec z kuponu: %s – %s' % (z, {True: 'zaczyna', False: 'UWAGA, na ławce', None: 'UWAGA, nie ma go w kadrze'}[ma.get(' '.join(sorted(ln.nrm(z).split())))]))
    B = [e for e in mecze('basketball/nba', [(d + timedelta(days=x)).strftime('%Y%m%d') for x in (-1, 0, 1)]) if bliski(e)] if not dz else []
    if B:
        I = {t['displayName']: [(z['athlete']['displayName'], z['status']) for z in t['injuries']] for t in get('basketball/nba/injuries')['injuries']}
        for e in sorted(B, key=czas):
            print('\n🏀 %s %s – %s' % (czas(e).strftime('%d.%m %H:%M'), *strony(e)))
            for t in strony(e): print('  %s: %s' % (t, ', '.join('%s (%s)' % (z, {'Out': 'nie gra', 'Day-To-Day': 'niepewny'}.get(x, x)) for z, x in I.get(t, [])) or 'bez kontuzji'))
    if not W and not B: print('Składy: w ciągu 100 minut nie zaczyna się żaden mecz.')


if __name__ == '__main__': main()
