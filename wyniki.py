"""Dopisuje wyniki zakończonych meczów NBA i piłki nożnej z analizą (ESPN, publiczne API) do bloku /*FIN*/ w aplikacji.

Użycie:
  python3 -I wyniki.py ../index.html            # dopisz wyniki, wypisz stan meczów
  python3 -I wyniki.py ../index.html --wait     # sprawdzaj co 5 min, aż skończą się wszystkie rozpoczęte mecze z analizą
"""
import json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PL = ZoneInfo('Europe/Warsaw')
# Mecz przełożony, odwołany albo przerwany: bukmacher czeka 48 godzin od planowanej godziny, potem typ liczy się z kursem 1,00 (meczyki.pl o Superbecie, 1.01.2027)
PRZEL, OFF = ('STATUS_POSTPONED', 'STATUS_CANCELED', 'STATUS_ABANDONED'), {'s': [0, 0], 'off': 1}


def przelozony(key, k, now, fin):
    if now > k + timedelta(hours=48): fin[key] = dict(OFF); print('PRZEŁOŻONY', key, '-> zwrot, kurs 1,00'); return 0
    print('PRZEŁOŻONY', key, '-> czeka do', (k + timedelta(hours=48)).strftime('%d.%m, %H:%M')); return 1


def espn(date):
    u = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}'
    r = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
    for i in range(3):  # chwilowy brak sieci nie może przerwać rozliczania
        try:
            return json.load(urllib.request.urlopen(r, timeout=20))['events']
        except OSError:
            if i == 2:
                raise
            time.sleep(3)


LG = {'Premier League': 'eng.1', 'La Liga': 'esp.1', 'Serie A': 'ita.1', 'Bundesliga': 'ger.1', 'Ligue 1': 'fra.1',
      'Liga Mistrzów': 'uefa.champions', 'Liga Europy': 'uefa.europa', 'Superpuchar Włoch': 'ita.super_cup'}
ALIAS = {'Atlético Madryt': 'Atlético Madrid', 'Athletic Bilbao': 'Athletic Club', 'Inter': 'Internazionale',
         'Brighton': 'Brighton & Hove Albion', 'Tottenham': 'Tottenham Hotspur', 'Bournemouth': 'AFC Bournemouth', 'Newcastle': 'Newcastle United', 'Real Madryt': 'Real Madrid', 'PSG': 'Paris Saint-Germain'}


def G(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20))


def football(s, fin, now):
    """Mecze piłkarskie z analizą: wynik, rożne, kartki, celne strzały drużyn i zawodników."""
    pend = 0
    for d, t, l, h, a in re.findall(r"\{d:'(\d{4}-\d\d-\d\d)',time:'(\d\d:\d\d)',l:'([^']+)',v:(?:'[^']*'|\"[^\"]*\"),h:'([^']+)',a:'([^']+)',an:\{", s):
        key = f'{d}|{h}|{a}'
        k = datetime.strptime(d + ' ' + t, '%Y-%m-%d %H:%M').replace(tzinfo=PL)
        if key in fin or k > now or l not in LG:
            continue
        base = f'https://site.api.espn.com/apis/site/v2/sports/soccer/{LG[l]}/'
        hit = None
        for e in G(base + 'scoreboard?dates=' + d.replace('-', ''))['events']:
            tm = {x['homeAway']: x['team']['displayName'] for x in e['competitions'][0]['competitors']}
            if tm['home'] == ALIAS.get(h.strip(), h.strip()) and tm['away'] == ALIAS.get(a, a):
                hit = e
        if not hit:
            print('BRAK  ', key)
            continue
        st = hit['competitions'][0]['status']['type']
        if st['name'] in PRZEL: pend += przelozony(key, k, now, fin); continue
        if not st['name'].startswith(('STATUS_FULL_TIME', 'STATUS_FINAL')):
            pend += 1
            print('TRWA  ', key, st.get('detail'))
            continue
        sm = G(base + 'summary?event=' + hit['id'])
        side = {x['homeAway']: x for x in hit['competitions'][0]['competitors']}
        bt = {t['team']['displayName']: {x['name']: float(x['displayValue'] or 0) for x in t['statistics']} for t in sm['boxscore']['teams']}
        H, A = bt[side['home']['team']['displayName']], bt[side['away']['team']['displayName']]
        f = {'s': [int(side['home']['score']), int(side['away']['score'])],
             'c': [int(H['wonCorners']), int(A['wonCorners'])],
             'k': [int(H['yellowCards'] + H['redCards']), int(A['yellowCards'] + A['redCards'])],
             'so': [int(H['shotsOnTarget']), int(A['shotsOnTarget'])], 'p': {}}
        for r in sm.get('rosters', []):
            for pl in r.get('roster', []):
                v = {x['name']: x.get('value') for x in pl.get('stats', [])}
                if pl.get('starter') or (v.get('appearances') or 0) >= 1:
                    f['p'][pl['athlete']['displayName']] = int(v.get('shotsOnTarget') or 0)
        if 'AET' in st['name'] or 'PEN' in st['name']:
            print('UWAGA: dogrywka/karne, wynik ESPN może obejmować dogrywkę:', key)
        fin[key] = f
        print('KONIEC', key, f['s'], 'rożne', f['c'], 'kartki', f['k'], 'celne', f['so'])
    return pend


def matches(s):
    # b('2026-12-21','00:00','Home','Away',...  ; analiza, jeśli w tej samej linii jest {an:
    out = []
    for line in s.splitlines():
        m = re.match(r"\s*b\('(\d{4}-\d\d-\d\d)','(\d\d:\d\d)',['\"]([^'\"]+)['\"],['\"]([^'\"]+)['\"]", line)
        if m:
            out.append((*m.groups(), '{an:' in line))
    return out


def run(path):
    s = open(path, encoding='utf-8').read()
    m = re.search(r'/\*FIN\*/const FINASOF="[^"]*",FIN=(\{.*?\});/\*FINEND\*/', s)
    fin = json.loads(re.sub(r'([{,])(s|c|k|so|p):', r'\1"\2":', m.group(1)))
    games = matches(s)
    now = datetime.now(PL)
    dates = set()
    for d, t, h, a, an in games:
        k = datetime.strptime(d + ' ' + t, '%Y-%m-%d %H:%M').replace(tzinfo=PL)
        if k < now:
            us = k.astimezone(ZoneInfo('America/New_York')).strftime('%Y%m%d')
            dates.add(us)
    ev = [e for dt in sorted(dates) for e in espn(dt)]
    pending = 0
    for d, t, h, a, an in games:
        key = f'{d}|{h}|{a}'
        k = datetime.strptime(d + ' ' + t, '%Y-%m-%d %H:%M').replace(tzinfo=PL)
        if key in fin or k > now:
            continue
        for e in ev:
            c = e['competitions'][0]
            tm = {x['homeAway']: x for x in c['competitors']}
            # te same drużyny mogą grać dwa razy w kilka dni: godzina meczu też musi się zgadzać
            bliski = abs(datetime.fromisoformat(e['date'].replace('Z', '+00:00')) - k) <= timedelta(hours=6)
            if bliski and tm['home']['team']['displayName'] == h and tm['away']['team']['displayName'] == a:
                st = c['status']['type']
                if st['name'] == 'STATUS_FINAL':
                    fin[key] = {'s': [int(tm['home']['score']), int(tm['away']['score'])]}
                    print('KONIEC', key, fin[key]['s'])
                elif st['name'] in PRZEL: pending += przelozony(key, k, now, fin)
                else:
                    pending += an
                    print('TRWA  ', key, st.get('detail'))
                break
        else:
            print('BRAK  ', key)
    pending += football(s, fin, now)
    js = json.dumps(fin, ensure_ascii=False, separators=(',', ':'))
    js = re.sub(r'"(s|c|k|so|p)":', r'\1:', js)
    asof = now.strftime('%d.%m, %H:%M')
    s2 = s[:m.start()] + f'/*FIN*/const FINASOF="{asof}",FIN={js};/*FINEND*/' + s[m.end():]
    open(path, 'w', encoding='utf-8').write(s2)
    return pending, len(fin)


if __name__ == '__main__':
    path = sys.argv[1]
    if '--wait' in sys.argv:
        while True:
            p, n = run(path)
            if p == 0:
                break
            time.sleep(300)
    else:
        run(path)
