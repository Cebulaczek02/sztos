#!/usr/bin/env python3
"""Sztos: łamaki (jedna drużyna prowadzi do przerwy, a mecz wygrywa druga).

  python3 -I lamaki.py ../index.html           # rozlicz zapisane
  python3 -I lamaki.py ../index.html --nowe    # rozlicz i dołóż nowe, jeśli jest okazja (po sb_tasiemki.py, które zapisuje ../lamaki-kursy.json)

Szansa: gole z kursów rozłożone na połowy (45% / 55%), uśrednione z częstością z 2496 meczów pięciu lig (2,5% na każdą stronę).
Na tych meczach model osobno był za ostrożny (np. 1,4% zamiast 2,3%), a słabsi, którzy wygrywają rzadziej niż w 15% meczów, odwracali wynik w ok. 0,9%, więc ich pomijamy.
Dodajemy tylko, gdy szansa razy kurs wynosi co najmniej 1,15 i nie więcej niż 3 naraz. Nie wchodzą do balansu, kuponów ani tasiemek.
Blok w aplikacji: /*LAM*/const LAM=[{id,kiedy,d,time,l,h,a,typ,o,p,x,ht,ft,r}];/*LAMEND*/
"""
import importlib.util, json, math, os, re, sys, urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


pilka, sb = modul('pilka'), modul('sb_tasiemki')
PL = ZoneInfo('Europe/Warsaw')
RX = re.compile(r'/\*LAM\*/const LAM=(\[.*?\]);/\*LAMEND\*/', re.S)
LIGI = re.compile(r'^(Anglia - (Premier League|Championship)|Hiszpania - (LaLiga|La Liga)|Włochy - Serie A|Niemcy - (Bundesliga|2\. Bundesliga)|Francja - Ligue 1|Portugalia - Primeira Liga|Holandia - Eredivisie|Belgia - Pro League|Szkocja - Premiership)$')
ILE, MIN_W, MIN_S = 3, 1.15, .18
P = pilka.P


def odwroc(lh, la, q=.45, N=9):
    """(szansa na 1/2, szansa na 2/1)"""
    f = lambda q: {d: sum(P(i, lh * q) * P(i - d, la * q) for i in range(N) if 0 <= i - d < N) for d in range(1 - N, N)}
    A, B = f(q), f(1 - q)
    return sum(A[x] * B[y] for x in A for y in B if x > 0 and x + y < 0), sum(A[x] * B[y] for x in A for y in B if x < 0 and x + y > 0)


def kandydaci(now):
    out = []
    for d, t, l, h, a, k in json.load(open(os.path.join(HERE, '..', 'lamaki-kursy.json'), encoding='utf-8')):
        m = {n: o for n, _, o in k['Mecz']}; g = {n.split()[0]: o for n, x, o in k['Liczba goli'] if x == '2.5'}
        if not LIGI.match(l) or len(m) != 3 or len(g) != 2 or datetime.strptime(d + t, '%Y-%m-%d%H:%M').replace(tzinfo=PL) < now + timedelta(hours=1):
            continue
        w, _u, lam, _o = pilka.z_kursow({'AvgH': m['1'], 'AvgD': m['X'], 'AvgA': m['2'], 'Avg>2.5': g['powyżej'], 'Avg<2.5': g['poniżej']})
        for typ, p, wy in zip(('1/2', '2/1'), odwroc(*lam), (w[2], w[0])):
            o = next((x[2] for x in k['1. połowa/mecz'] if x[0] == typ), None); p = (p + .025) / 2
            if o and wy >= MIN_S and p * o >= MIN_W:
                out.append((p * o, {'id': '|'.join((d, h, a, typ)), 'kiedy': now.strftime('%d.%m, %H:%M'), 'd': d, 'time': t, 'l': l, 'h': h, 'a': a, 'typ': typ, 'o': o, 'p': round(p, 4), 'x': [m['1'], m['X'], m['2']]}))
    return sorted(out, key=lambda x: -x[0])


def rozlicz(L, now):
    for x in L:
        k = datetime.strptime(x['d'] + x['time'], '%Y-%m-%d%H:%M')
        if 'r' in x or k.replace(tzinfo=PL) > now - timedelta(minutes=100):
            continue
        a, f = k - timedelta(hours=5), '%Y-%m-%d %H:%M:%S'
        q = urllib.parse.urlencode({'currentStatus': 'finished', 'startDate': a.strftime(f), 'endDate': (a + timedelta(hours=10)).strftime(f)})
        for e in (sb.get('events/by-date?' + q) or {}).get('data') or []:
            md = e.get('metadata') or {}; p = [z for z in md.get('periods') or [] if z['type'] == 'RegularPeriod']
            if e['sportId'] == 5 and e['matchName'].split('·')[:2] == [x['h'], x['a']] and md.get('status') == 'FINISHED' and len(p) >= 2:
                s = lambda z: [int(z['homeTeamScore']), int(z['awayTeamScore'])]; h, d = s(p[0]), s(p[1]); w = [h[0] + d[0], h[1] + d[1]]; z = lambda r: '1' if r[0] > r[1] else '2' if r[0] < r[1] else 'X'
                x.update(ht=h, ft=w, r=int(z(h) + '/' + z(w) == x['typ'])); print('ŁAMAK', x['id'], 'do przerwy', h, 'koniec', w, 'WSZEDŁ' if x['r'] else 'nie wszedł')
        if 'r' not in x:
            print('ŁAMAK bez wyniku:', x['id'])


def main():
    s = open(sys.argv[1], encoding='utf-8').read(); m = RX.search(s); now = datetime.now(PL)
    L = json.loads(m[1]); rozlicz(L, now)
    if '--nowe' in sys.argv:
        for w, x in kandydaci(now):
            czeka = [y for y in L if 'r' not in y]
            if len(czeka) >= ILE:
                break
            if not any((y['d'], y['h']) == (x['d'], x['h']) for y in L):
                L.append(x); print('NOWY ŁAMAK', x['id'], 'kurs', x['o'], 'szansa %.1f%%' % (x['p'] * 100))
    L.sort(key=lambda x: (x['d'], x['time']))
    open(sys.argv[1], 'w', encoding='utf-8').write(s[:m.start()] + '/*LAM*/const LAM=%s;/*LAMEND*/' % json.dumps(L, ensure_ascii=False, separators=(',', ':')) + s[m.end():])
    print('Łamaki: %d, czeka %d' % (len(L), sum('r' not in x for x in L)))


if __name__ == '__main__':
    main()
