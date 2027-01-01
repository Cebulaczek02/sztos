#!/usr/bin/env python3
"""Sztos: celne strzały piłkarzy. Używa go linie.py.

Dane: ESPN (składy i celne strzały z każdego meczu sezonu), zapamiętane w ../strzelcy.json, więc kolejne uruchomienia dociągają tylko nowe mecze.
Liczymy tylko występy od pierwszej minuty. Szansa: średnia celnych na mecz, ściągnięta do liczby wszystkich strzałów (waga 20 meczów),
razy to, ile celnych strzałów pozwala oddać rywal, i mała poprawka na boisko.
Od 1.01.2027 tylko piłkarz, który zaczął ostatni mecz drużyny i miał celny strzał w co najmniej 2 z 5 ostatnich występów (wpadka: Barry, dwa razy w trzy dni na ławce).
Kto ostatni mecz zaczął na ławce, następny zaczyna w ok. 53 przypadkach na 100, a kto grał od początku, w ok. 82.
Sprawdzian na sezonie 2026/27 Premier League (1717 występów, zawsze tylko z wcześniejszych meczów): przy szansie 50-60% weszło 56%, 60-70%: 57%, 70-80%: 88% (24 typy).
"""
import json, math, os, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
PLIK = os.path.join(HERE, '..', 'strzelcy.json')
B = 'https://site.api.espn.com/apis/site/v2/sports/soccer/%s/'
ZM = .9  # stały zawodnik czasem siada na ławce i wchodzi na końcówkę; bez tego szanse były za wysokie o ok. 5 pkt (931 występów z szansą od 50%, 4 ligi)


def G(u):
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except Exception:
            pass
    return {}


def sezon(lg, now):
    """Wszystkie rozegrane mecze ligi w sezonie: [{date, T: {home: [drużyna, {piłkarz: [od 1. minuty, celne, strzały, pozycja]}]}}]"""
    try:
        C = json.load(open(PLIK, encoding='utf-8'))
    except (OSError, ValueError):
        C = {}
    Z = C.setdefault(lg, {'do': '%d-08-01' % (now.year - (now.month < 7)), 'm': {}})
    d, D = datetime.strptime(Z['do'], '%Y-%m-%d') - timedelta(1), []
    while d.date() <= now.date():
        D.append(d.strftime('%Y%m%d')); d += timedelta(1)
    with ThreadPoolExecutor(12) as ex:
        ev = {e['id']: e['date'] for s in ex.map(lambda x: G(B % lg + 'scoreboard?dates=' + x), D) for e in s.get('events', []) if e['competitions'][0]['status']['type'].get('completed')}
        ids = [i for i in ev if i not in Z['m']]
        for i, s in zip(ids, ex.map(lambda i: G(B % lg + 'summary?event=' + i), ids)):
            T = {}
            for t in s.get('rosters', []):
                P = {}
                for p in t.get('roster', []):
                    v = {x['name']: x.get('value') or 0 for x in p.get('stats', [])}
                    if p.get('starter') or v.get('appearances', 0) >= 1:
                        P[p['athlete']['displayName']] = [int(bool(p.get('starter'))), int(v.get('shotsOnTarget', 0)), int(v.get('totalShots', 0)), (p.get('position') or {}).get('abbreviation')]
                T[t['homeAway']] = [t['team']['displayName'], P]
            if len(T) == 2 and T['home'][1]:
                Z['m'][i] = {'date': ev[i], 'T': T}
    Z['do'] = now.strftime('%Y-%m-%d')
    json.dump(C, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return sorted(Z['m'].values(), key=lambda r: r['date'])


def szanse(R, h, a):
    """{piłkarz: (szansa na 1+ celny, na 2+, mecze od 1. minuty, celne w nich, w ilu miał celny)} dla stałych zawodników obu drużyn (nazwy ESPN)"""
    odd, og, ile, n = {}, {}, 0, 0
    for r in R:
        for s, o in (('home', 'away'), ('away', 'home')):
            z = sum(v[1] for v in r['T'][s][1].values()); x = odd.setdefault(r['T'][o][0], [0, 0]); x[0] += 1; x[1] += z; ile += z; n += 1
    if not n:
        return {}
    sr, out = ile / n, {}
    for t, ryw, dom in ((h, a, 1.06), (a, h, .94)):
        Q = [r['T'][s][1] for r in R for s in ('home', 'away') if r['T'][s][0] == t]
        x = odd.get(ryw, [0, 0]); fa = (x[1] + 8 * sr) / (x[0] + 8) / sr * dom
        for k in {k for P in Q[-3:] for k in P}:
            st = [P[k] for P in Q if k in P and P[k][0]]
            if len(st) < 6 or st[-1][3] == 'G' or sum(k in P and P[k][0] for P in Q[-3:]) < 2 or not Q[-1].get(k, [0])[0]:
                continue  # za mało danych, nie gra ostatnio od pierwszej minuty albo ostatni mecz zaczął na ławce
            if sum(v[1] > 0 for v in st[-5:]) < 2:
                continue  # najwyżej 1 celny strzał w 5 ostatnich występach: mówiliśmy 47%, wchodziło 38%
            m, c, w = len(st), sum(v[1] for v in st), sum(v[2] for v in st)
            l = (c + 20 * w / m * .33) / (m + 20) * fa * ZM
            out[k] = (1 - math.exp(-l), 1 - math.exp(-l) * (1 + l), m, c, sum(v[1] > 0 for v in st))
    return out
