#!/usr/bin/env python3
"""Sztos: archiwum tasiemek i ich wyniki.

  python3 -I tasiemki.py ../index.html           # dopisz wyniki do zapisanych tasiemek
  python3 -I tasiemki.py ../index.html --nowa    # ułóż nową tasiemkę z bet builderów (buildery.py), ale tylko przy dobrej okazji, potem dopisz wyniki
  python3 -I tasiemki.py ../index.html --nowa --teraz   # to samo bez czekania na okazję, tylko na wyraźną prośbę właściciela
  python3 -I tasiemki.py ../index.html --swieta 2026-12-24   # świąteczny bonus tylko z meczów tego dnia
  python3 -I tasiemki.py ../index.html --z STARY.html 2026-12-21T01:26:17+01:00   # zapisz tasiemkę ze starszej wersji

Zapisane tasiemki nigdy się nie zmieniają; dochodzą tylko wyniki (publiczna oferta Superbetu, bez logowania).
Blok w aplikacji: /*TAS*/const TASH=[{id,kiedy,kursy,n,t:{20:[[sport,data,godz,liga,gosp,gość,typ,kurs,szansa,superbet]]}}],TRES={'data|gosp|gość':[a,b]};/*TASEND*/
Od 30.12.2026 tasiemki są z bet builderów (bb:1): jeden wpis na mecz, typ „A + B + C”, wspólny kurs i szansa, jedenaste pole to szanse pojedynczych typów,
a e={'data|gosp|gość':[liga ESPN, numer meczu]} służy do rozliczenia. Wynik w TRES jest wtedy z rożnymi, kartkami i celnymi: {s,c,k,so}.
TASH[0] to najnowsza tasiemka. Piłka: wynik po 90 minutach. Koszykówka: wynik z dogrywką.
"""
import json, os, re, subprocess, sys, tempfile, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_sp = importlib.util.spec_from_file_location('sb', os.path.join(HERE, 'sb_tasiemki.py'))
sb = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(sb)
JSC = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc'
PL = ZoneInfo('Europe/Warsaw')
RX = re.compile(r'/\*TAS\*/const TASH=(\[.*?\]),TRES=(\{.*?\});/\*TASEND\*/', re.S)
DUMP = '''
;{const A=tasMatches().filter(m=>!globalThis.SZ_DAY||m.d===globalThis.SZ_DAY),Z=typeof tasSet==='function'?tasSet(A):null;print('@@'+JSON.stringify({n:A.length,kursy:TXASOF,t:Object.fromEntries(TAS.map(t=>[t,(Z?Z[t]:tasiemka(A,t)).map(l=>{const x=A[l.i];return [x.sp||'f',x.d,x.time,x.l||'',x.h,x.a,l.t,l.o,Math.round(l.p*1000)/1000,l.sb?1:0]})]))}))}
'''


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def run_js(html, now, dump, day=None):
    """Uruchamia kod aplikacji na podaną chwilę i zwraca JSON wypisany przez dump jako '@@...'."""
    js = max(re.findall(r'<script[^>]*>(.*?)</script>', html, re.S), key=len)
    k = js.rstrip().rfind('}')
    js = open(os.path.join(HERE, 'tasiemki.js'), encoding='utf-8').read() + 'globalThis.SZ_NOW=%s;\n' % json.dumps(now.isoformat()) + 'globalThis.SZ_DAY=%s;\n' % json.dumps(day) + js[:k] + dump + js[k:]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'a.js'); open(p, 'w', encoding='utf-8').write(js)
        r = subprocess.run([JSC, p], capture_output=True, text=True, timeout=60)
    m = re.search(r'^@@(.*)$', r.stdout, re.M)
    if not m:
        sys.exit('Błąd kodu aplikacji: ' + (r.stdout + r.stderr)[-600:])
    return json.loads(m.group(1))


def snap(html, now, day=None):
    """Liczy tasiemki kodem samej aplikacji, na podaną chwilę."""
    o = run_js(html, now, DUMP, day)
    return {'id': now.strftime('%Y-%m-%dT%H:%M'), 'kiedy': now.strftime('%d.%m, %H:%M'), 'kursy': o['kursy'], 'n': o['n'], 't': o['t']}


# Od 28.12.2026 (decyzja właściciela) tasiemki tylko przy dobrej okazji, nie codziennie. Dawne zestawy z kursem 20 oddawałyby średnio 54-67 zł ze 100,
# te z bet builderów 65-68 zł przy ostrożniejszym liczeniu (30.12.2026), więc próg to 65.
OKAZJA, ODSTEP = 65, 7
nrm = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())


def wyniki_bb(tash, tres, now):
    """Mecze z bet builderów: wynik, rożne, kartki i celne z ESPN po numerze meczu"""
    miss = []
    for T in tash:
        for l in [l for L in T['t'].values() for l in L if T.get('e')]:
            k = '|'.join((l[1], l[4], l[5])); start = datetime.strptime(l[1] + l[2], '%Y-%m-%d%H:%M').replace(tzinfo=PL)
            if isinstance(tres.get(k), dict) or k not in T['e'] or start > now - timedelta(minutes=100):  # sam wynik (lista) z dawnej tasiemki nie wystarcza
                continue
            try:
                f = modul('buildery').wynik(*T['e'][k])
            except OSError:
                f = None
            if f and ('c' in f or now > start + timedelta(hours=8)):  # statystyki bywają z opóźnieniem, więc najpierw na nie czekamy
                tres[k] = f
            else:
                miss.append(k + (' [bez statystyk]' if f else ' [trwa]'))
    return miss


def results(tash, tres, fin, now):
    BB = {k for T in tash for k in T.get('e', {})}
    need = {(l[0], l[1], l[2], l[4], l[5]) for T in tash for L in T['t'].values() for l in L if '|'.join((l[1], l[4], l[5])) not in BB}
    need = {x for x in need if '|'.join((x[1], x[3], x[4])) not in tres and '|'.join((x[1], x[3], x[4])) not in fin
            and datetime.strptime(x[1] + x[2], '%Y-%m-%d%H:%M').replace(tzinfo=PL) < now - timedelta(minutes=85)}
    if not need:
        return []
    def day(d):
        a = datetime.strptime(d, '%Y-%m-%d') - timedelta(hours=2)
        f = '%Y-%m-%d %H:%M:%S'
        q = urllib.parse.urlencode({'currentStatus': 'finished', 'startDate': a.strftime(f), 'endDate': (a + timedelta(hours=26)).strftime(f)})
        return (sb.get('events/by-date?' + q) or {}).get('data') or []
    ev = {}
    with ThreadPoolExecutor(4) as ex:
        for l in ex.map(day, sorted({x[1] for x in need})):
            for e in l:
                if e['sportId'] in (4, 5) and '·' in e.get('matchName', ''):
                    ev[e['eventId']] = e
    miss = []
    for sp, d, t, h, a in sorted(need):
        hit = None
        for e in ev.values():
            H, A = e['matchName'].split('·')[:2]
            pt = sb.pl_time(e['matchDate']).replace(tzinfo=None)
            near = abs(pt - datetime.strptime(d + t, '%Y-%m-%d%H:%M')) <= timedelta(hours=3)
            if near and (e['sportId'] == 5) == (sp == 'f') and nrm(H) == nrm(h) and nrm(A) == nrm(a):
                hit = e
        md = (hit or {}).get('metadata') or {}
        if md.get('status') != 'FINISHED' or md.get('homeTeamScore') in (None, ''):
            miss.append(f'{d} {t} {h} – {a}' + (f' [{md.get("status")}]' if hit else ''))
            continue
        s = [int(md['homeTeamScore']), int(md['awayTeamScore'])]
        if sp == 'f':  # zakłady na mecz liczą się po 90 minutach
            p = md.get('periods') or []
            r = [x for x in p if x['type'] == 'RegularPeriod']
            if len(r) != len(p) and r:
                s = [sum(int(x[k]) for x in r) for k in ('homeTeamScore', 'awayTeamScore')]
        tres['|'.join((d, h, a))] = s
    return miss


def main():
    path = sys.argv[1]
    # najpierw wnioski z rozliczonych typów (nauka.py), żeby nowe kupony i tasiemki już je uwzględniały
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'nauka.py'), path], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip())
    s = open(path, encoding='utf-8').read()
    m = RX.search(s)
    if not m:
        sys.exit('Brak bloku /*TAS*/ w ' + path)
    tash, tres = json.loads(m.group(1)), json.loads(m.group(2))
    now = datetime.now(PL)
    new = None
    if '--nowa' in sys.argv:
        new = modul('buildery').uloz(now, s)
        o = 1
        for l in new['t'].get('20') or []:
            o *= l[7] * l[8]
        dni = min([(now.replace(tzinfo=None) - datetime.fromisoformat(T['id'][:16])).total_seconds() / 86400 for T in tash if not T.get('sw')] or [99])
        brak = [k for k, L in new['t'].items() if not L]
        ok = not brak and ('--teraz' in sys.argv or o * 100 >= OKAZJA and dni >= ODSTEP)
        print('Okazja na tasiemkę: %s (kurs 20 oddaje średnio %.0f zł ze 100, potrzeba %d; ostatnia %.1f dnia temu, potrzeba %d)%s' % ('TAK' if ok else 'NIE, nie układam', o * 100, OKAZJA, dni, ODSTEP, '. Za mało meczów na kurs ' + ', '.join(brak) if brak else ''))
        if not ok:
            new = None
    elif '--swieta' in sys.argv:  # świąteczny bonus: tylko mecze z podanego dnia, osobna karta (sw)
        day = sys.argv[sys.argv.index('--swieta') + 1]
        new = snap(s, now, day)
        new['id'] += 'S'
        new['sw'] = day
        if any(T.get('sw') == day for T in tash):
            sys.exit('Świąteczna tasiemka na ten dzień już jest')
    elif '--z' in sys.argv:
        i = sys.argv.index('--z')
        new = snap(open(sys.argv[i + 1], encoding='utf-8').read(), datetime.fromisoformat(sys.argv[i + 2]))
    if new and not any(new['t'] == T['t'] or new['id'] == T['id'] for T in tash):
        tash.append(new)
        tash.sort(key=lambda T: T['id'], reverse=True)
    before = len(tres)
    fin = set(re.findall(r'"(\d{4}-\d\d-\d\d\|[^"]+\|[^"]+)":\{s:', s))  # wyniki z ESPN (wyniki.py)
    bets = json.loads((re.search(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', s, re.S) or [0, '[]'])[1])  # postawione kupony (saldo.py)
    miss = results(tash + [{'t': {'x': b['L']}} for b in bets], tres, fin, now) + wyniki_bb(tash, tres, now)
    j = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
    s = s[:m.start()] + '/*TAS*/const TASH=%s,TRES=%s;/*TASEND*/' % (j(tash), j(tres)) + s[m.end():]
    open(path, 'w', encoding='utf-8').write(s)
    print('Tasiemki: %d zestawów (%s). Nowe wyniki: %d. Bez wyniku: %d' % (len(tash), ', '.join(T['kiedy'] for T in tash), len(tres) - before, len(miss)))
    for x in miss:
        print('  brak:', x)


if __name__ == '__main__':
    main()
