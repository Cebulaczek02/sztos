#!/usr/bin/env python3
"""Sztos: próba „nasze liczby” poza aplikacją. Czy tam, gdzie nasza analiza daje więcej niż Superbet, naprawdę mamy rację?

  python3 -I nasze.py ../index.html   # przy każdej aktualizacji po sb_tasiemki.py i wyniki.py: zapisz nowe typy, zanotuj aktualny kurs, rozlicz

Skąd pomysł (28.12.2026, przegląd kuponów z 26-28.12): na 1746 meczach pięciu lig nasze szanse na rożne, celne strzały i kartki zgadzały się z wynikami
(np. mówiliśmy 82%, wchodziło 82%, prognoza rożnych 9,70 na mecz, było 9,71). Dawnych kursów Superbetu na te rynki nie ma, więc nie wiadomo, czy to wystarcza, żeby z nim wygrać.
Typ: nasza szansa 45-85%, szansa razy kurs co najmniej 1,08, z meczu najwyżej jeden na rożne, jeden na celne strzały i jeden na kartki. Do prognozy kartek dodajemy czerwone (0,1 na drużynę), bo model liczy same żółte.
Osobno („gola”): poniżej 2,5 gola przy bardzo silnym wietrze (pogoda.py), bo na 872 takich meczach padało mniej goli, niż mówiły kursy.
Osobno („Wygrana”): faworyt kursów, któremu nasza analiza bez kursów daje co najmniej 10 pkt proc. mniej albo woli rywala. Na meczach z lat 2022-2026 taki faworyt wygrywał częściej, niż mówiły kursy (44% zamiast 40% i 71% zamiast 67%).
Zapisany typ się nie zmienia. 28.12.2026 lista zapisana od nowa po poprawie prognoz (WAGI w pilka.py), zanim zaczął się pierwszy mecz. Każdy liczony po 10 zł na niby. Do kuponów i balansu dopiero po ok. 100 rozliczonych typach z dobrym wynikiem i na polecenie właściciela.
Kurs, który po naszym typie spada, to wczesny znak, że mamy rację. Plik: ../nasze-typy.json
"""
import importlib.util, json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PLIK = os.path.join(HERE, '..', 'nasze-typy.json'); MIN_W = 1.08
JS = """;{const Z=%s,O={};for(const m of M)if(m.lm&&m.st&&kick(m)>NOWT()+6e5){const n={...m,st:m.st.map(x=>x[0]==='Kartki'?[x[0],x[1]+.1,x[2]+.1]:x)};
const w=m.lic&&m.lic.wl,fk1=m.ph>=m.pa,F=w&&((fk1?w[0]<=m.ph-10||w[2]>w[0]:w[2]<=m.pa-10||w[0]>w[2]))?'Wygrana '+(fk1?m.h.trim():m.a):'';
for(const [,L] of m.lm)for(const [t,o,p] of L){if(t===F){O[fk(m)+'|'+t]={d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,t,o,p,q:p+.04,w:1};continue}const q=linP(n,t);if(q!==null)O[fk(m)+'|'+t]={d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,t,o,p,q};else if(t==='Poniżej 2,5 gola'&&m.lic&&m.lic.pog&&m.lic.pog.d>=29)O[fk(m)+'|'+t]={d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,t,o,p,q:p+.04,w:1}}}
print('@@'+JSON.stringify({O,W:Z.map(z=>{const x={sp:'f',d:z.d,time:z.time,l:z.l,h:z.h,a:z.a,tz:1};return [legHit({t:z.t,x}),kick(x)<=NOWT()]})}))}"""


def main():
    sp = importlib.util.spec_from_file_location('tasiemki', os.path.join(HERE, 'tasiemki.py')); tas = importlib.util.module_from_spec(sp); sp.loader.exec_module(tas)
    now = datetime.now(ZoneInfo('Europe/Warsaw')); B = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else {}; K = list(B)
    R = tas.run_js(open(sys.argv[1], encoding='utf-8').read(), now, JS % json.dumps([B[k] for k in K])); kiedy = now.strftime('%d.%m, %H:%M')
    for k, (r, go) in zip(K, R['W']):
        if r is not None: B[k]['r'] = int(r)
        if not go and k in R['O']: B[k].update(o2=R['O'][k]['o'], p2=R['O'][k]['p'], kiedy2=kiedy)
    rodz = lambda t: next(x for x in ('rożnych', 'kartek', 'celnych', 'gola', 'Wygrana') if x in t); ma = {(b['d'], b['h'], rodz(b['t'])) for b in B.values()}
    for k, x in sorted(R['O'].items(), key=lambda z: -z[1]['o'] * z[1]['q']):
        g = (x['d'], x['h'], rodz(x['t']))
        if (x.get('w') or x['o'] * x['q'] >= MIN_W) and (x.get('w') or .45 <= x['q'] <= .85) and g not in ma:
            ma.add(g); B[k] = dict(x, q=round(x['q'], 3), kiedy=kiedy, r=None); print('NASZ TYP', x['d'], x['h'], '–', x['a'], '|', x['t'], x['o'], 'kurs %.0f%%, my %.0f%%' % (100 * x['p'], 100 * x['q']))
    json.dump(B, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    od = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''   # od 2.01.2027 statystyki od zera
    Z = [b for b in B.values() if b['r'] is not None and b['d'] >= od]; V = [b for b in B.values() if b.get('o2') and b['d'] >= od]
    print('Nasze liczby: zapisane %d, rozliczone %d' % (len(B), len(Z)))
    for n in ('razem', 'rożnych', 'celnych', 'kartek', 'gola', 'Wygrana'):
        q = [b for b in Z if n == 'razem' or n in b['t']]
        if q: print('  %-8s %d typów: my %.0f%%, Superbet %.0f%%, weszło %.0f%%; z 100 zł wraca %.0f zł' % (n, len(q), *(100 * sum(b[c] for b in q) / len(q) for c in 'qpr'), 100 * sum(b['o'] * b['r'] for b in q) / len(q)))
    if V: print('  kurs po naszym typie: spadł %d, wzrósł %d, bez zmian %d' % (sum(b['o2'] < b['o'] for b in V), sum(b['o2'] > b['o'] for b in V), sum(b['o2'] == b['o'] for b in V)))


if __name__ == '__main__': main()
