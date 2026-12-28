#!/usr/bin/env python3
"""Sztos: tryb OFF przełącznika (tylko pełny kod). Analizy i kupony w całości własną metodą, z osobną historią i osobnym wirtualnym balansem (start 1000 zł).

  python3 -I wlasne.py ../index.html   # przy każdej aktualizacji, po sb_tasiemki.py, saldo.py; przed kursy.py

Tryb ON to dotychczasowe analizy i kupony (blok /*BET*/), tego skryptu nie dotyczą. Tu wszystko trafia do bloku /*WLA*/ wewnątrz części /*ADM*/:
A = analizy (zamrożone, gdy mecz się zacznie), B = kupony dnia (zamrożone w chwili ułożenia, jak w saldo.py).

Metoda:
- piłka: gole z własnej oceny (wlasna() w pilka.py), rożne, celne i kartki z naszych prognoz policzonych na własnych golach; bez kursów i bez typów na zawodników;
- NBA: siła drużyn z sezonu, parkiet, mecz dzień po dniu i kontuzje (braki.py); rozrzut 14,1 pkt różnicy i 17,4 pkt sumy (druzyny.py --test);
- kurs służy do dwóch rzeczy: jest ceną i hamulcem. Typ, któremu dajemy dużo więcej niż bukmacher, odpada (wynik, gole i NBA ponad 10%, rożne, celne i kartki ponad 25%), bo na 6111 takich przypadkach
  z lat 2022-2026 wchodziło ich mniej, niż mówiły kursy (24% zamiast 26% i 15% zamiast 17%);
- kupony krótkie (kurs 2 do 2 typów, 5 do 4, 10 do 5), z meczu jeden typ, a gdy meczów brakuje, dwa.
"""
import contextlib, importlib.util, io, json, math, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PL = ZoneInfo('Europe/Warsaw'); RX = re.compile(r'/\*WLA\*/const WLA=(.*?);/\*WLAEND\*/', re.S); SR, SS = 14.1, 17.4
phi = lambda x: .5 * (1 + math.erf(x / math.sqrt(2))); num = lambda x: float(x.replace(',', '.')); pl = lambda x, k=1: ('%.*f' % (k, x)).replace('.', ',')


def modul(n):
    sp = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + '.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def cdn(k, L, f):
    """Szansa na najwyżej k zdarzeń przy średniej L i rozrzucie f (jak w aplikacji)"""
    r = L / (f - 1) if f > 1 else 0; t = f ** -r if f > 1 else math.exp(-L); s = 0
    for i in range(int(k) + 1): s += t; t *= (r + i) / (i + 1) * (1 - 1 / f) if f > 1 else L / (i + 1)
    return s


def szansa_f(t, h, a, W):
    """Własna szansa typu piłkarskiego; None, gdy go nie liczymy (zawodnicy)"""
    S = W['S']; I = range(10); su = lambda c: sum(S[i][j] for i in I for j in I if c(i, j)); w = W['w']
    if t == 'Wygrana ' + h: return w[0]
    if t == 'Wygrana ' + a: return w[2]
    if t == 'Remis': return w[1]
    if t == h + ' nie przegra (1X)': return w[0] + w[1]
    if t == a + ' nie przegra (X2)': return w[1] + w[2]
    if t == 'Ktoś wygra (12)': return w[0] + w[2]
    if t == 'Obie drużyny strzelą': return su(lambda i, j: i and j)
    if t in ('Nie obie strzelą', 'Nie obie drużyny strzelą'): return su(lambda i, j: not (i and j))
    m = re.match(r'(Powyżej|Poniżej) ([\d,]+) gola$', t)
    if m: x = num(m[2]); return su(lambda i, j: (i + j > x) == (m[1] == 'Powyżej'))
    for n, q in ((h, 0), (a, 1)):
        g = lambda c: su(lambda i, j: c((i, j)[q]))
        for k, c in ((' strzeli gola', lambda z: z > 0), (' strzeli 2+ gole', lambda z: z > 1), (' nie strzeli gola', lambda z: z == 0), (' strzeli najwyżej 1 gola', lambda z: z < 2)):
            if t == n + k: return g(c)
    m = re.match(r'(?:(.+): )?(powyżej|poniżej) ([\d,]+) (rzutów rożnych|kartek|celnych strzałów)$', t, re.I)
    if m:
        n = {'r': 'Rzuty rożne', 'k': 'Kartki', 'c': 'Strzały celne'}[m[4][0]]; v = W['st'][n]; d = .1 if n == 'Kartki' else 0  # model liczy żółte, zakład też czerwone
        L = v[0 if m[1] == h else 1] + d if m[1] else sum(v) + 2 * d; c = cdn(num(m[3]) - .5, L, 1 if n == 'Kartki' else 1.12 if n[0] == 'S' else 1.4 if m[1] else 1.17)
        return c if m[2].lower() == 'poniżej' else 1 - c


def szansa_b(t, h, a, rz, su):
    """rz: przewidywana przewaga gospodarzy, su: suma punktów"""
    m = re.match(r'(Powyżej|Poniżej) ([\d,]+) pkt w meczu$', t)
    if m: p = phi((su - num(m[2])) / SS); return p if m[1] == 'Powyżej' else 1 - p
    for n, q in ((h, rz), (a, -rz)):
        if t in ('Wygrana ' + n, 'Wygrana %s (z dogrywką)' % n): return phi(q / SR)
        m = re.match(re.escape(n) + r' wygra różnicą ponad ([\d,]+) pkt$', t)
        if m: return phi((q - num(m[1])) / SR)
        m = re.match(re.escape(n) + r' przegra najwyżej ([\d,]+) pkt albo wygra$', t)
        if m: return phi((q + num(m[1]) + .5) / SR)


def rynki(m, f):
    """[[rodzaj, [[typ, kurs, własna szansa], ...]], ...] z prawdziwych linii Superbetu"""
    out = []
    for n, O in m['lm']:
        L = []
        for t, o, p in O:
            q = f(t)
            if q is None or not .2 <= q <= .96 or o < 1.05: continue
            if q > p * (1.25 if re.search(r'rożnych|kartek|celnych', t) else 1.1): continue
            L.append([t, o, round(q, 3)])
        if L: out.append([n, sorted(L, key=lambda x: -x[2])])
    return out


def najlepszy(mk):
    L = [x for _, O in mk for x in O if x[2] >= .55]; return max(L, key=lambda x: x[1] * x[2]) if L else None


def tekst_f(m, W, mk):
    h, a = m['h'].strip(), m['a']; w = W['w']; pr = lambda x: '%.0f%%' % (100 * x); st = W['st']
    zm = lambda x: 'o %.0f%% %s niż średnia ligi' % (abs(x - 1) * 100, 'więcej' if x > 1 else 'mniej') if abs(x - 1) >= .03 else 'tyle co średnia ligi'
    T = ['Moja ocena bez kursów: %s %s, remis %s, %s %s. Spodziewam się ok. %s gola gospodarzy i %s gola gości.' % (h, pr(w[0]), pr(w[1]), a, pr(w[2]), pl(W['lam'][0]), pl(W['lam'][1]))]
    T.append(' '.join('%s: gole %s, strzały %s, a rywale mają strzałów %s.' % (n, zm(r[0]), zm(r[2]), zm(r[3])) for n, r in zip((h, a), W['r'])))
    T.append('Przewiduję ok. %s rzutów rożnych, %s celnych strzałów i %s żółtych kartek.' % tuple(pl(sum(st[k])) for k in ('Rzuty rożne', 'Strzały celne', 'Kartki')))
    b = najlepszy(mk)
    if b: T.append('Najlepszy typ według moich liczb: „%s”, daję %s przy kursie %s.' % (b[0], pr(b[2]), pl(b[1], 2)))
    T.append('Ryzyko: te liczby nie znają kontuzji ani składów, więc przed meczem sprawdź, kto nie gra.')
    return T


def tekst_b(m, rz, su, R, bh, ba, mk, sila):
    h, a = m['h'], m['a']; T = ['Moja ocena bez kursów: %s %.0f%%, %s %.0f%%. Przewiduję różnicę ok. %s pkt dla %s i ok. %s pkt w meczu.' % (h, 100 * phi(rz / SR), a, 100 * phi(-rz / SR), pl(abs(rz)), h if rz > 0 else a, pl(su, 0))]
    z = lambda x: ('+' if x > 0 else '−' if x < 0 else '') + pl(abs(x)); T.append(' '.join('%s: atak %s pkt, obrona %s pkt względem średniej ligi.' % (n, z(x[0]), z(x[1])) for n, x in zip((h, a), sila)))
    if R:
        o = ['%s: nie gra %s, odejmuję ok. %s pkt.' % (n, ', '.join(x[2][:4]), pl(x[0] + x[1] / 2)) for n, x in zip((h, a), R) if x[2] and x[0] + x[1] / 2 >= .3]; T.append('Kontuzje są w tej ocenie. ' + (' '.join(o) or 'Nie ma braków, które mocno zmieniają siłę drużyn.'))
    else: T.append('Raportu kontuzji na ten mecz jeszcze nie ma, więc ocena ich nie zna.')
    for n, b in ((h, bh), (a, ba)):
        if b: T.append('%s gra dzień po dniu, za co odejmuję 1 pkt.' % n)
    b = najlepszy(mk)
    if b: T.append('Najlepszy typ według moich liczb: „%s”, daję %.0f%% przy kursie %s.' % (b[0], 100 * b[2], pl(b[1], 2)))
    return T


MECZE = """;print('@@'+JSON.stringify([...M,...BK].filter(m=>m.an&&m.lm&&kick(m)>NOWT()).map(m=>({sp:m.sp||'f',d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,lm:m.lm,lic:m.lic,ku:m.sp==='b'?[m.ph,100-m.ph]:[m.ph,m.pd,m.pa]}))))"""
KUPONY = """;{const N=NOWT(),S=bal(),has=new Set(BETS.map(b=>b.id)),out=[],days={};let free=S.B-S.play;for(const m of [...M,...BK])if(m.an&&m.mk){const k=(m.sp||'f')+'|'+m.d;(days[k]=days[k]||[]).push(m)}
for(const [q,A] of Object.entries(days).sort((a,b)=>a[0].slice(2)<b[0].slice(2)?-1:1)){const [sp,d]=q.split('|');if(!A.every(m=>kick(m)>N))continue;for(const k of TD){const id='d|'+q+'|'+k;if(has.has(id))continue;const L=dayLegs(A,k);if(!L.length||L.reduce((a,l)=>a*l.o,1)<k*.9)continue;const st=S.stake(L,k);if(st>free)continue;free-=st;
out.push({id,typ:'d',sp,d,k,st,mp:L.minP||0,L:L.map(l=>[l.x.sp||'f',l.x.d,l.x.time,l.x.l||'',l.x.h,l.x.a,l.t,l.o,Math.round(l.p*1000)/1000,1])})}}
print('@@'+JSON.stringify({out,B:S.B,play:S.play,won:S.won,n:S.done.length}))}"""
off = lambda s: s.replace("const TRYB=", "const TRYB=false&&", 1)


def main():
    p = sys.argv[1]; s = open(p, encoding='utf-8').read(); now = datetime.now(PL); tas = modul('tasiemki'); W = json.loads(RX.search(s)[1]); kiedy = now.strftime('%d.%m, %H:%M'); cicho = io.StringIO()
    X = tas.run_js(s, now, MECZE); F = [m for m in X if m['sp'] == 'f']; N = [m for m in X if m['sp'] == 'b']; k = lambda m: '|'.join((m['d'], m['h'], m['a']))
    if F:
        P = {}
        with contextlib.redirect_stdout(cicho): modul('pilka').raport([['f', m['d'], m['time'], m['l'], m['h'], m['a'], None] for m in F], now, P)
        for m in F:
            w = P.get(k(m), {}).get('_w')
            if not w: print('  bez własnej oceny (brak danych):', m['h'], '–', m['a']); continue
            mk = rynki(m, lambda t: szansa_f(t, m['h'].strip(), m['a'], w)); q = [round(100 * x) for x in w['w']]; q[1] = 100 - q[0] - q[2]
            W['A'][k(m)] = {'ph': q[0], 'pd': q[1], 'pa': q[2], 'ku': m['ku'], 's': w['s'], 'st': [['Gole'] + [round(z, 2) for z in w['lam']]] + [[n] + [round(z, 1) for z in v] for n, v in w['st'].items()], 'lic': w['lic'], 'mk': mk, 'text': tekst_f(m, w, mk), 'psrc': 'moja ocena bez kursów: gole, strzały, rożne i odpoczynek z dwóch sezonów'}
    if N:
        dr = modul('druzyny'); G = dr.mecze('basketball/nba', dr.miesiace(6, now)); Q = dr.ucz_nba(G, now, **dr.NBA); T = list(Q['A'])
        try:
            with contextlib.redirect_stdout(cicho): B = modul('braki').main(zapis=False)
        except Exception as e: B = {}; print('  kontuzje niedostępne:', type(e).__name__)
        for m in N:
            H, Y = dr.nazwa(m['h'], T), dr.nazwa(m['a'], T)
            if not H or not Y: continue
            c = datetime.strptime(m['d'] + m['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL); bh, ba = dr.wczoraj(G, H, c), dr.wczoraj(G, Y, c); a, b, _ = dr.licz_nba(Q, H, Y, bh, ba); R = B.get((H, Y))
            if R: a -= R[0][0] + R[0][1] / 2; b -= R[1][0] + R[1][1] / 2
            rz, su = a - b, a + b; mk = rynki(m, lambda t: szansa_b(t, m['h'], m['a'], rz, su)); q = round(100 * phi(rz / SR)); l = dict(m['lic'] or {}); l['wl'] = [q, 100 - q]
            W['A'][k(m)] = {'ph': q, 'ku': m['ku'], 's': [round(a), round(b)], 'lic': l, 'mk': mk, 'text': tekst_b(m, rz, su, R, bh, ba, mk, [(Q['A'][t], Q['D'][t]) for t in (H, Y)]), 'psrc': 'moja ocena bez kursów: siła drużyn z sezonu, parkiet, zmęczenie' + (' i kontuzje' if R else '')}
    zap = lambda: RX.sub(lambda _: '/*WLA*/const WLA=%s;/*WLAEND*/' % json.dumps(W, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('*/', '* /'), s, count=1)
    s = zap(); r = tas.run_js(off(s), now, KUPONY)
    for b in r['out']:
        b['kiedy'] = kiedy; W['B'].append(b); o = q = 1
        for l in b['L']: o *= l[7]; q *= l[8]
        print('OFF', b['id'], 'stawka', b['st'], 'kurs %.2f szansa %.0f%%' % (o, 100 * q), [(l[4], l[6], l[7], l[8]) for l in b['L']])
    open(p, 'w', encoding='utf-8').write(zap())
    print('Tryb OFF: analiz %d, balans %.2f zł, w grze %.2f zł, rozliczone %d, weszło %d' % (len(W['A']), r['B'], r['play'] + sum(b['st'] for b in r['out']), r['n'], r['won']))


if __name__ == '__main__': main()
