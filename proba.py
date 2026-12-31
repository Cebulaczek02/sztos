#!/usr/bin/env python3
"""Sztos: próba krótszych kuponów poza aplikacją (na życzenie właściciela z 28.12.2026).

  python3 -I proba.py ../index.html             # po saldo.py: zapisz krótkie kupony na te same dni, rozlicz i porównaj z kuponami z aplikacji
  python3 -I proba.py ../index.html --historia  # porównanie na meczach z dwóch sezonów pięciu lig

Aplikacja układa kupony dnia po staremu. Tu dla tych samych dni i meczów powstaje kupon z jak najmniejszą liczbą typów (kurs 2 do 2, kurs 5 do 4, kurs 10 do 5, z meczu 1).
Druga próba, „faworyci” (tylko piłka, od 30.12.2026): same wygrane faworytów z kursem 1,20-1,60, od największej szansy, aż do kursu 2, 5 albo 10. Gdy faworytów jest za mało, kuponu nie ma.
Na 2606 dniach z 14 sezonów pięciu lig kupon z kursem 2 z faworytów zwracał 103 zł ze 100 zł (±3), a z typów „nie przegra” i goli 88 zł (±2). Średnie kursy rynku; zakres kursów wybrany po obejrzeniu danych, więc prawdziwy wynik może być gorszy. Marża Superbetu na Premier League to 7,1%, a średnia rynku ok. 4,3%, więc u nas trzeba liczyć o ok. 5 zł mniej.
Kupony próbne są w ../proba-kupony.json (poza repozytorium), nie wchodzą do balansu i po zapisaniu się nie zmieniają.
"""
import importlib.util, json, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PLIK = os.path.join(HERE, '..', 'proba-kupony.json'); OD = '2026-12-29'


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


KROTKI = """
function dayShort(gr,T){for(const [pm,mp] of [[1,.5],[1,.4],[2,.5],[2,.4]]){const G=pm>1?gr.map(g=>({...g,opts:g.opts.filter(o=>!/strzel/.test(o.t)||/celn/.test(o.t))})):gr,L=bestCouponP(G,T,mp,({2:2,5:4,10:5})[T],pm);if(L){L.minP=Math.min(...L.map(l=>l.p));return L}}return dayBest(gr,T)}
"""


def kursy(L):
    o = p = 1
    for x in L: o *= x[7]; p *= x[8]
    return o, p


def faworyci(W, T):
    """W: typy „Wygrana …” z jednego dnia jako wiersze kuponu"""
    L, o = [], 1
    for x in sorted((x for x in W if 1.2 <= x[7] <= 1.6), key=lambda x: -x[8]):
        L.append(x); o *= x[7]
        if o >= T * .92: return L
        if len(L) >= {2: 3, 5: 6, 10: 8}[T]: break
    return None


def historia(tas, s, now):
    import random
    pk = modul('pilka'); G, _ = pk.dane(now); D = {}
    for g in G.values():
        for r in g:
            q = pk.z_kursow(r); u = pk.para(r, 'Avg>2.5', 'Avg<2.5'); w = pk.para(r, 'FTHG', 'FTAG')
            if q and u and w: D.setdefault(r['t'].date().isoformat(), []).append((q, u, w))
    random.seed(1); Z = []
    for d in sorted(D):
        x = D[d]; random.shuffle(x)
        Z += [x[i:i + 4] for i in range(0, len(x), 4) if len(x[i:i + 4]) >= 3]
    gr = []
    for z in Z:
        g = []
        for i, (q, u, (a, b)) in enumerate(z):
            (h, x, y), ov, o = q[0], q[1], q[3]; dc = lambda i, j: 1 / (1 / o[i] + 1 / o[j])
            W = [['1', o[0], h, a > b], ['2', o[2], y, a < b], ['1X', dc(0, 1), h + x, a >= b], ['X2', dc(1, 2), x + y, a <= b], ['12', dc(0, 2), h + y, a != b]]
            for f in (W, [['P', u[0], ov, a + b > 2], ['N', u[1], 1 - ov, a + b < 3]]):
                g.append({'m': str(i), 'opts': [{'t': t, 'o': k, 'p': p, 'w': int(v)} for t, k, p, v in f if k >= 1.1]})
        gr.append(g)
    r = tas.run_js(s, now, KROTKI + ";{const GR=%s;print('@@'+JSON.stringify(GR.map(g=>TD.map(T=>[dayBest,dayShort].map(f=>{const L=f(g,T);return L&&L.length?[L.length,L.reduce((a,l)=>a*l.o,1),L.reduce((a,l)=>a*l.p,1),+L.every(l=>l.w)]:null})))))}" % json.dumps(gr))
    print('Historia: %d zestawów po 3-4 mecze z jednego dnia, %s do %s' % (len(gr), min(D), max(D)))
    for i, T in enumerate((2, 5, 10)):
        P = [x[i] for x in r if x[i][0] and x[i][1] and x[i][0][1] >= T * .95 and x[i][1][1] >= T * .95]
        for j, n in enumerate(('długi (aplikacja)', 'krótki (próba)')):
            q = [x[j] for x in P]; N = len(q); z = [x[3] * x[1] for x in q]; m = sum(z) / N; se = (sum((v - m) ** 2 for v in z) / N / N) ** .5
            print('  kurs %-2d %-18s n=%d typów %.1f, śr. kurs %.2f, zakładane %.1f%%, weszło %.1f%%, z 100 zł wraca %.0f zł (±%.0f)' % (T, n, N, sum(x[0] for x in q) / N, sum(x[1] for x in q) / N, 100 * sum(x[2] for x in q) / N, 100 * sum(x[3] for x in q) / N, 100 * m, 100 * se))
        d = [x[1][3] * x[1][1] - x[0][3] * x[0][1] for x in P]; m = sum(d) / len(d)
        print('     różnica na korzyść krótkich: %+.0f zł na 100 zł (±%.0f)' % (100 * m, 100 * (sum((v - m) ** 2 for v in d) / len(d) ** 2) ** .5))


def main():
    s = open(sys.argv[1], encoding='utf-8').read(); now = datetime.now(ZoneInfo('Europe/Warsaw')); tas = modul('tasiemki')
    if '--historia' in sys.argv: return historia(tas, s, now)
    B = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else {}
    bets = json.loads(re.search(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND', s, re.S)[1])
    app = {b['id']: b for b in bets if b['typ'] == 'd' and b['d'] >= OD}
    nowe = [i for i, b in app.items() if i not in B]
    if nowe:
        a = "bc=N?dayBest:bestCoupon"; assert s.count(a) == 1
        js = ";{const OUT=[];for(const [sp,d] of %s){const A=(sp==='b'?BK:M).filter(m=>m.an&&m.d===d);if(!A.length||A.some(m=>kick(m)<=NOWT()))continue;for(let i=BETS.length-1;i>=0;i--)if(BETS[i].typ==='d'&&BETS[i].d===d&&BETS[i].sp===sp)BETS.splice(i,1);for(const T of TD){const L=dayLegs(A,T);if(L&&L.length)OUT.push(['d|'+sp+'|'+d+'|'+T,L.map(l=>[sp,l.x.d,l.x.time,l.x.l||'NBA',l.x.h,l.x.a,l.t,l.o,l.p,l.sb||0])])}}print('@@'+JSON.stringify(OUT))}" % json.dumps(sorted({(app[i]['sp'], app[i]['d']) for i in nowe}))
        for i, L in tas.run_js(s.replace(a, "bc=dayShort").replace("function dayBest(gr0,T)", KROTKI + "function dayBest(gr0,T)"), now, js):
            if i in nowe:
                B[i] = {'L': L, 'kiedy': now.strftime('%d.%m, %H:%M')}; o, p = kursy(L); print('PRÓBA', i, 'typów', len(L), 'kurs %.2f szansa %.0f%%' % (o, p * 100), [(x[4], x[6], x[7]) for x in L])
        dni = sorted({app[i]['d'] for i in nowe if app[i]['sp'] == 'f'})
        W = tas.run_js(s, now, ";print('@@'+JSON.stringify(M.filter(m=>m.an&&%s.includes(m.d)&&kick(m)>NOWT()).flatMap(m=>m.mk.flatMap(f=>f.opts).filter(o=>o.t.startsWith('Wygrana ')).map(o=>['f',m.d,m.time,m.l,m.h,m.a,o.t,o.o,o.p,o.sb||0]))))" % json.dumps(dni)) if dni else []
        for i in nowe:
            L = app[i]['sp'] == 'f' and i in B and faworyci([x for x in W if x[1] == app[i]['d']], int(i.split('|')[-1]))
            if L: B[i]['F'] = L; o, p = kursy(L); print('FAWORYCI', i, 'typów', len(L), 'kurs %.2f szansa %.0f%%' % (o, p * 100), [(x[6], x[7]) for x in L])
        json.dump(B, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    para = [[i, app[i]['L'], B[i]['L'], app[i]['st']] for i in B if i in app]
    if not para: return print('Próba: brak kuponów do porównania')
    para += [['F' + i, app[i]['L'], B[i]['F'], app[i]['st']] for i in B if i in app and B[i].get('F')]
    r = tas.run_js(s, now, ";{const w=L=>{const Q=betL({L,mp:0}),h=Q.map(legHit);const fin=L.every(([sp,d,t,l,ho,a])=>FIN[d+'|'+ho+'|'+a]);return !fin?null:h.some(x=>x===false)?0:h.some(x=>x===null||x===undefined)&&!Q.every(l=>legO(l)===1||legHit(l))?null:Q.reduce((a,l)=>a*legO(l),1)};print('@@'+JSON.stringify(%s.map(([i,a,b,st])=>[i,w(a),w(b),st])))}" % json.dumps(para))
    S = {}; od = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''   # od 2.01.2027 statystyki od zera
    for i, a, b, st in [x for x in r if x[0].split('|')[2] >= od]:
        k = i.split('|')[-1]
        if a is not None and b is not None:
            for q in (['faworyci'] if i[0] == 'F' else [k, 'razem']):
                z = S.setdefault(q, [0, 0, 0, 0., 0., 0.]); z[0] += 1; z[1] += a > 0; z[2] += b > 0; z[3] += st; z[4] += a * st; z[5] += b * st
    print('Próba: zapisane %d, rozliczone u obu %d' % (len(B), S.get('razem', [0])[0]))
    for k, z in S.items(): print('  kurs %-5s kuponów %d: aplikacja weszło %d, próba weszło %d; postawione %.0f zł, zwrot aplikacja %.2f, próba %.2f' % (k, *z))


if __name__ == '__main__':
    main()
