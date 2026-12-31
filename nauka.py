#!/usr/bin/env python3
"""Sztos: uczenie się na rozliczonych typach.

  python3 -I nauka.py ../index.html          # policz wnioski z wyników i zapisz poprawki od jutra
  python3 -I nauka.py ../index.html --tylko  # tylko pokaż raport

Porównuje zapisane szanse z tym, co weszło (każdy typ liczony raz), osobno dla każdego rodzaju typu.
Rodzaj, który wchodzi rzadziej, niż zakładaliśmy, dostaje niższą szansę, więc kupony i tasiemki wybierają go rzadziej.
Poprawka jest ostrożna: przy małej liczbie typów prawie nic nie zmienia, a szans nigdy nie podnosi.
Dla NBA liczy też, jak bardzo mylą się przewidywane wyniki, i według tego poszerza rozrzut (sT: suma punktów, sD: różnica).
Blok w aplikacji: /*NAU*/const NAU=[{od,sT,sD,r:{'b|Poniżej':0.98}}];/*NAUEND*/ ('od' = pierwszy dzień meczów, których dotyczy).
Wpisów z minionych dni i z dziś nie zmienia, więc stare kupony zostają takie, jakie były.
"""
import importlib.util, json, math, os, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

RX = re.compile(r'/\*NAU\*/const NAU=(\[.*?\]);/\*NAUEND\*/', re.S)
START = '2026-12-27'   # wcześniejsze dni są rozliczone albo postawione
K, MIN_N, MIN_R = 60, 8, .85   # waga ostrożności (w typach), najmniej typów, największa obniżka
KN, ST0, SD0 = 300, 17.8, 13.7    # rozrzut wyników NBA wokół linii bukmacherów: 4158 meczów z lat 2023-2026 (sprawdzone 28.12.2026)
DUMP = r'''
;{const R={},add=(l,x)=>{if(x.d<odZ()||voidL({...l,x}))return;const k=legHit(l);if(k===true||k===false)R[[x.sp||'f',x.d,x.h,x.a,l.t].join('|')]=[x.sp||'f',nauKat(l.t),l.p/nauR(x.sp,x.d,l.t),k?1:0,x.d+x.h]};
for(const T of TASH)for(const k in T.t)for(const l of tasL(T)(k))add(l,l.x);
for(const b of BETS)for(const l of betL(b))add(l,l.x);
print('@@'+JSON.stringify({L:Object.values(R),B:BK.filter(m=>m.an&&fin(m)&&m.d>=odZ()).map(m=>[m.s,fin(m).s])}))}
'''


def policz(o):
    g = {}
    for sp, kat, p, hit, mecz in o['L']:
        g.setdefault(sp + '|' + kat, []).append((p, hit, mecz))
    r, rap = {}, []
    for k, L in sorted(g.items()):
        n, exp, hit = len(L), sum(x[0] for x in L), sum(x[1] for x in L)
        pri = K * exp / n
        f = max(MIN_R, min(1, (hit + pri) / (exp + pri))) if n >= MIN_N else 1
        if f < .995:
            r[k] = round(f, 3)
        rap.append((k, n, len({x[2] for x in L}), exp / n, hit / n, f))
    B, n = o['B'], len(o['B'])
    eT = [sum(a) - sum(s) for s, a in B]
    eD = [(a[0] - a[1]) - (s[0] - s[1]) for s, a in B]
    roz = lambda e, s0: round(max(s0, math.sqrt((s0 ** 2 * KN + sum(x * x for x in e)) / (KN + n))), 1)
    return r, roz(eT, ST0), roz(eD, SD0), rap, eT, eD


def main():
    path = sys.argv[1]
    s = open(path, encoding='utf-8').read()
    m = RX.search(s)
    if not m:
        sys.exit('Brak bloku /*NAU*/ w ' + path)
    sp = importlib.util.spec_from_file_location('tas', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py'))
    tas = importlib.util.module_from_spec(sp); sp.loader.exec_module(tas)
    now = datetime.now(ZoneInfo('Europe/Warsaw'))
    r, sT, sD, rap, eT, eD = policz(tas.run_js(s, now, DUMP))
    print('Nauka z rozliczonych typów (rodzaj: typów / meczów, zakładana szansa -> weszło, mnożnik):')
    for k, n, mm, p, h, f in rap:
        print('  %-14s %3d / %3d   %2.0f%% -> %3.0f%%   x%.3f%s' % (k, n, mm, p * 100, h * 100, f, '' if n >= MIN_N else ' (za mało danych)'))
    if eT:
        sr = lambda e: sum(e) / len(e)
        print('  NBA, %d meczów: suma punktów średnio %+.1f względem naszej, różnica dla gospodarzy %+.1f; rozrzut sT=%s, sD=%s' % (len(eT), sr(eT), sr(eD), sT, sD))
    if '--tylko' in sys.argv:
        return
    od = max(START, (now + timedelta(days=1)).strftime('%Y-%m-%d'))
    N = [x for x in json.loads(m.group(1)) if x['od'] < od]
    new = {'od': od, 'sT': sT, 'sD': sD, 'r': r}
    if not N or {k: v for k, v in N[-1].items() if k != 'od'} != {k: v for k, v in new.items() if k != 'od'}:
        N.append(new)
    s = s[:m.start()] + '/*NAU*/const NAU=%s;/*NAUEND*/' % json.dumps(N, ensure_ascii=False, separators=(',', ':')) + s[m.end():]
    open(path, 'w', encoding='utf-8').write(s)
    print('Zapisano poprawki dla meczów od', od)


if __name__ == '__main__':
    main()
