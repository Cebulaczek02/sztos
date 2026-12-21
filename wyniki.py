"""Dopisuje wyniki zakończonych meczów NBA (ESPN, publiczne API) do bloku /*FIN*/ w aplikacji.

Użycie:
  python3 -I wyniki.py ../index.html            # dopisz wyniki, wypisz stan meczów
  python3 -I wyniki.py ../index.html --wait     # sprawdzaj co 5 min, aż skończą się wszystkie rozpoczęte mecze z analizą
"""
import json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PL = ZoneInfo('Europe/Warsaw')


def espn(date):
    u = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}'
    r = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
    return json.load(urllib.request.urlopen(r, timeout=20))['events']


def matches(s):
    # b('2026-12-21','00:00','Home','Away',...  ; analiza, jeśli w tej samej linii jest {an:
    out = []
    for line in s.splitlines():
        m = re.match(r"\s*b\('(\d{4}-\d\d-\d\d)','(\d\d:\d\d)','([^']+)','([^']+)'", line)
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
            if tm['home']['team']['displayName'] == h and tm['away']['team']['displayName'] == a:
                st = c['status']['type']
                if st['name'] == 'STATUS_FINAL':
                    fin[key] = {'s': [int(tm['home']['score']), int(tm['away']['score'])]}
                    print('KONIEC', key, fin[key]['s'])
                else:
                    pending += an
                    print('TRWA  ', key, st.get('detail'))
                break
        else:
            print('BRAK  ', key)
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
