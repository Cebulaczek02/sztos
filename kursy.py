#!/usr/bin/env python3
"""Sztos: śledzenie kursów (od 28.12.2026). Czy po naszym typie kurs spada?

  python3 -I kursy.py ../index.html   # przy każdej aktualizacji, po saldo.py i nfl.py

Dla każdego typu z kuponów dnia, NFL, NHL i tenisa zapisuje aktualny kurs i szansę bez marży, dopóki mecz się nie zacznie. Ostatni zapis przed meczem to „kurs końcowy”.
Miara: nasz kurs razy końcowa szansa. Powyżej 100 zł ze 100 = wzięliśmy kurs lepszy, niż wart był typ tuż przed meczem. Przez marżę zwykły typ ma ok. 95-97.
To pokazuje jakość typów szybciej niż wygrane i przegrane, ale dopiero po ok. 100 typach i tylko wtedy, gdy ostatni zapis jest blisko meczu.
Historia jest w ../kursy/historia.json (poza repozytorium). Do aplikacji trafia blok /*STA*/ wewnątrz części administracyjnej, więc widzi go tylko pełny kod.
"""
import importlib.util, json, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..', 'kursy'); PLIK = os.path.join(D, 'historia.json')
PL = ZoneInfo('Europe/Warsaw'); RX = re.compile(r'/\*STA\*/const STA=(.*?);/\*STAEND\*/', re.S)


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def ceny(m, ln, d, sp, h, a):
    """Wszystkie typy meczu z kursem i szansą: {typ: (kurs, szansa)}"""
    od = [o for o in d['odds'] if o.get('status') == 'active']; H, A = d['matchName'].split('·')[:2]; out = {}
    if sp == 'f':
        ln.MIN_K = ln.MIN_ST = 1.01
        for _, L in ln.pilka(d, h, a, {}):
            for t, o, p in L: out[t] = (o, p)
        for o in od:
            q = o['marketName'] == 'Zawodnik - liczba celnych strzałów' and re.match(r'(.+) - powyżej ([01])\.5$', o['name'])
            if q: out[' '.join(sorted(ln.nrm(q[1]).split())) + '|' + q[2]] = (o['price'], .93 / o['price'])
        return out
    P = {}
    for o in od:
        if o['marketName'] in ('Zwycięzca (z dogrywką)', 'Handicap (z dogrywką)', 'Liczba punktów (z dogrywką)'): P.setdefault((o['marketName'], o.get('specialBetValue')), []).append(o)
    for (n, k), v in P.items():
        if len(v) != 2: continue
        for o, p in zip(v, m.bez_marzy([o['price'] for o in v])):
            if n[0] == 'Z': t = 'Wygrana %s (z dogrywką)' % (h if o['name'] == '1' else a)
            elif n[0] == 'L': t = ('Powyżej ' if o['name'].lower().startswith('pow') else 'Poniżej ') + str(k).replace('.', ',') + ' pkt w meczu'
            else:
                x = re.match(r'^(.*) \(([-\d.]+)\)$', o['name'])
                if not x: continue
                w = float(x[2]); t = (h if x[1] == H else a) + (' przegra najwyżej %d pkt albo wygra' % int(w) if w > 0 else ' wygra różnicą ponad %s pkt' % str(-w).replace('.', ','))
            out[t] = (o['price'], p)
    return out


def main():
    s = open(sys.argv[1], encoding='utf-8').read(); now = datetime.now(PL); os.makedirs(D, exist_ok=True)
    K = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else {}; ts = now.strftime('%Y-%m-%dT%H:%M')
    kiedy = lambda x: datetime.strptime(x['start'], '%Y-%m-%dT%H:%M').replace(tzinfo=PL)
    w = re.search(r'/\*WLA\*/const WLA=(.*?);/\*WLAEND', s, re.S)  # tryb OFF (wlasne.py)
    for b in json.loads(re.search(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND', s, re.S)[1]) + (json.loads(w[1])['B'] if w else []):
        if b['typ'] != 'd': continue
        for sp, d, t, l, h, a, typ, o, p, _ in b['L']:
            k = '|'.join((sp, d, h, a, typ))
            if k not in K and datetime.strptime(d + t, '%Y-%m-%d%H:%M').replace(tzinfo=PL) > now: K[k] = {'sp': sp, 'start': d + 'T' + t, 'h': h, 'a': a, 't': typ, 'o': o, 'p': p, 'kiedy': b['kiedy'], 'L': []}
    spo = json.loads(re.search(r'/\*SPO\*/const SPO=(.*?);/\*SPOEND', s, re.S)[1])
    for g in ('nfl', 'ten', 'nhl'):
        for b in spo.get(g, []):
            k = g + '|%s' % b['id']
            if k not in K and datetime.fromisoformat(b['start']) > now: K[k] = {'sp': g, 'id': b['id'], 'start': b['start'][:16], 'h': b.get('h') or b['a'], 'a': b['a'] if 'h' in b else b['b'], 't': 'Wygrana ' + b['typ'], 'typ': b['typ'], 'o': b['o'], 'p': b.get('q', b['p']), 'kiedy': b['kiedy'].replace('.2026', ''), 'L': []}
    W = [x for x in K.values() if kiedy(x) > now]; n = 0
    if W:
        m, ln = modul('sb_tasiemki'), modul('linie'); u = now.astimezone(ZoneInfo('UTC')); f = '%Y-%m-%d+%H:%M:%S'
        E = m.get('events/by-date?currentStatus=active&offerState=prematch&startDate=%s&endDate=%s' % (u.strftime(f), (max(map(kiedy, W)).astimezone(ZoneInfo('UTC')) + timedelta(hours=3)).strftime(f)))['data']; C = {}
        for x in W:
            if 'id' in x: e = next((e for e in E if e['eventId'] == x['id']), None)
            else: e = next((e for e in E if e['sportId'] == (5 if x['sp'] == 'f' else 4) and '·' in e['matchName'] and abs(m.pl_time(e['matchDate']).replace(tzinfo=PL) - kiedy(x)) < timedelta(hours=3) and all(ln.ta_sama(p, q, x['sp'] == 'b') for p, q in zip(e['matchName'].split('·'), (x['h'], x['a'])))), None)
            if not e: continue
            if e['eventId'] not in C: C[e['eventId']] = (m.get('events/%s' % e['eventId']) or {}).get('data', [None])[0]
            d = C[e['eventId']]
            if not d: continue
            if 'id' in x:
                od = {o['name']: o['price'] for o in d['odds'] if o['marketName'].startswith('Zwycięzca') and '&' not in o['marketName'] and o['marketName'] in ('Zwycięzca', 'Zwycięzca (z dogrywką)', 'Zwycięzca (z dogrywką i rzutami karnymi)') and o.get('status') == 'active'}
                if set(od) != {'1', '2'}: continue
                i = 0 if x['typ'] == x['h'] else 1; q = [od['1'], od['2']]; c = (q[i], m.bez_marzy(q)[i])
            else:
                z = re.match(r'(.+): ([12])\+ celn', x['t']); c = ceny(m, ln, d, x['sp'], x['h'], x['a']).get(' '.join(sorted(ln.nrm(z[1]).split())) + '|%d' % (int(z[2]) - 1) if z else x['t'])
            if not c: continue
            z = [ts, c[0], round(c[1], 3)]; n += 1
            if x['L'] and x['L'][-1][0] == ts: x['L'][-1] = z
            else: x['L'].append(z)
    json.dump(K, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    out = [[x['sp'], x['start'], x['h'], x['a'], x['t'], x['o'], x['kiedy'], *x['L'][-1]] for x in K.values() if x['L']]
    v = RX.search(s); w = json.dumps({'kiedy': now.strftime('%d.%m, %H:%M'), 'K': sorted(out, key=lambda x: x[1])}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    open(sys.argv[1], 'w', encoding='utf-8').write(s[:v.start()] + '/*STA*/const STA=' + w + ';/*STAEND*/' + s[v.end():])
    G = [x for x in out if datetime.strptime(x[1], '%Y-%m-%dT%H:%M').replace(tzinfo=PL) <= now and x[1] >= ('2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else '')]
    print('Kursy: śledzone typy %d, zapisane teraz %d z %d; po meczach %d%s' % (len(K), n, len(W), len(G), ', kurs spadł w %d, wzrósł w %d, ze 100 zł wg kursu końcowego %.1f zł' % (sum(x[8] < x[5] for x in G), sum(x[8] > x[5] for x in G), 100 * sum(x[5] * x[9] for x in G) / len(G)) if G else ''))


if __name__ == '__main__': main()
