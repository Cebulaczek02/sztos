#!/usr/bin/env python3
"""Sztos: tryb OFF przełącznika (tylko pełny kod). Analizy i kupony w całości własną metodą, z osobną historią i osobnym wirtualnym balansem (start 1000 zł).

  python3 -I wlasne.py ../index.html   # przy każdej aktualizacji, po sb_tasiemki.py, saldo.py; przed kursy.py

Tryb ON to dotychczasowe analizy i kupony (blok /*BET*/), tego skryptu nie dotyczą. Tu wszystko trafia do bloku /*WLA*/ wewnątrz części /*ADM*/:
A = analizy (zamrożone, gdy mecz się zacznie), B = kupony dnia (zamrożone w chwili ułożenia, jak w saldo.py).

Metoda (od 28.12.2026, wieczór: użytkownik dał wolną rękę, „decydujesz ty”): najdokładniejsza znana szansa, a potem ostry wybór:
- wygrana i gole: szansa z kursów bez marży, bo w testach była dokładniejsza niż własna (7826 meczów); własna ocena jest hamulcem: gdy daje dużo więcej niż kurs (ponad 10%), typ odpada;
- rożne, celne i kartki drużyn: średnia własnej prognozy i kursu; odpada, gdy własna jest ponad 25% wyższa. Bez typów na zawodników;
- NBA: szansa z kursów Superbetu przesunięta o różnicę między linią DraftKings (ESPN) a linią Superbetu; hamulcem jest własna ocena z kontuzjami (braki.py);
- kupon dnia powstaje tylko wtedy, gdy szansa razy kurs daje co najmniej 1 (OFFMIN w aplikacji). Inaczej w tym dniu nie ma kuponu;
- kupony krótkie (kurs 2 do 2 typów, 5 do 4, 10 do 5).
"""
import contextlib, importlib.util, io, json, math, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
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


def rynki(m, f, g=None):
    """[[rodzaj, [[typ, kurs, szansa], ...]], ...] z prawdziwych linii Superbetu; f: własna szansa, g: poprawka szansy z kursu"""
    out = []
    for n, O in m['lm']:
        L = []
        for t, o, p in O:
            q = f(t)
            if q is None or o < 1.05: continue
            st = re.search(r'rożnych|kartek|celnych', t)
            if q > p * (1.25 if st else 1.1): continue
            z = (p + q) / 2 if st else p + (g(t) if g else 0)
            if .2 <= z <= .96: L.append([t, o, round(z, 3)])
        if L: out.append([n, sorted(L, key=lambda x: -x[2])])
    return out


def wybor(mk):
    L = [x for _, O in mk for x in O if x[2] >= .5]; b = max(L, key=lambda x: x[1] * x[2]) if L else None; pr = lambda x: '%.0f%%' % (100 * x)
    if b and b[1] * b[2] >= 1: return 'Mój wybór: „%s”, szansa %s przy kursie %s. Ze 100 zł wraca średnio ok. %.0f zł%s.' % (b[0], pr(b[2]), pl(b[1], 2), 100 * b[1] * b[2], ', więc według moich liczb kurs jest wyższy, niż powinien' if b[1] * b[2] >= 1.015 else ', czyli kurs jest mniej więcej uczciwy')
    return 'W tym meczu nie widzę typu, który by się opłacał: kursy są niższe, niż powinny być przy tych szansach.' + (' Najbliżej jest „%s”, szansa %s przy kursie %s.' % (b[0], pr(b[2]), pl(b[1], 2)) if b else '')


def tekst_f(m, W, mk):
    st = W['st']; return [wybor(mk), 'Moje prognozy na ten mecz: ok. %s rzutów rożnych, %s celnych strzałów i %s żółtych kartek.' % tuple(pl(sum(st[k])) for k in ('Rzuty rożne', 'Strzały celne', 'Kartki'))] + m['text']


def tekst_b(m, rz, su, R, dk, sb, mk):
    h, a = m['h'], m['a']; T = [wybor(mk), 'Moja ocena bez kursów: różnica ok. %s pkt dla %s i ok. %s pkt w meczu%s.' % (pl(abs(rz)), h if rz > 0 else a, pl(su, 0), ', z kontuzjami' if R else '; raportu kontuzji jeszcze nie ma')]
    if dk: T.append('Porównanie bukmacherów: DraftKings daje %s przewagę %s pkt i sumę %s, Superbet ok. %s i %s. Większa różnica między nimi to szansa na dobry kurs.' % (h if dk[0] > 0 else a, pl(abs(dk[0])), pl(dk[1]), pl(sb[0] if dk[0] > 0 else -sb[0]), pl(sb[1])))
    return T + m['text']


def linia_sb(m):
    """Różnica i suma punktów, jakie wynikają z szans Superbetu"""
    O = [(t, p) for _, L in m['lm'] for t, o, p in L if .2 < p < .8]; best = lambda V, f: min(V, key=lambda v: sum((szansa_b(t, m['h'], m['a'], *f(v)) - p) ** 2 for t, p in O if (szansa_b(t, m['h'], m['a'], 0, 0) is not None) and ('pkt w meczu' in t) == (f(v)[1] > 0)))
    return best([x / 4 for x in range(-100, 101)], lambda v: (v, 0)), best([x / 2 for x in range(340, 540)], lambda v: (0, v))


def draftkings(dni):
    out = {}
    for d in dni:
        for e in json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=' + d, timeout=25))['events']:
            c = e['competitions'][0]; o = next((x for x in c.get('odds') or [] if x and x.get('spread') is not None and x.get('overUnder')), None); T = {x['homeAway']: x['team']['displayName'] for x in c['competitors']}
            if o: out[T['home'], T['away'], e['date'][:13]] = (-o['spread'], o['overUnder'])
    return out


MECZE = """;print('@@'+JSON.stringify([...M,...BK].filter(m=>m.an&&m.lm&&kick(m)>NOWT()).map(m=>({sp:m.sp||'f',d:m.d,time:m.time,l:m.l,h:m.h,a:m.a,lm:m.lm,lic:m.lic,text:m.text}))))"""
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
            mk = rynki(m, lambda t: szansa_f(t, m['h'].strip(), m['a'], w))
            W['A'][k(m)] = {'mk': mk, 'text': tekst_f(m, w, mk)}
    if N:
        dr = modul('druzyny'); G = dr.mecze('basketball/nba', dr.miesiace(6, now)); Q = dr.ucz_nba(G, now, **dr.NBA); T = list(Q['A'])
        try:
            with contextlib.redirect_stdout(cicho): B = modul('braki').main(zapis=False)
        except Exception as e: B = {}; print('  kontuzje niedostępne:', type(e).__name__)
        try: DK = draftkings(sorted({(datetime.strptime(m['d'], '%Y-%m-%d') - timedelta(days=z)).strftime('%Y%m%d') for m in N for z in (0, 1)}))
        except Exception as e: DK = {}; print('  DraftKings niedostępny:', type(e).__name__)
        for m in N:
            H, Y = dr.nazwa(m['h'], T), dr.nazwa(m['a'], T)
            if not H or not Y: continue
            c = datetime.strptime(m['d'] + m['time'], '%Y-%m-%d%H:%M').replace(tzinfo=PL); bh, ba = dr.wczoraj(G, H, c), dr.wczoraj(G, Y, c); a, b, _ = dr.licz_nba(Q, H, Y, bh, ba); R = B.get((H, Y))
            if R: a -= R[0][0] + R[0][1] / 2; b -= R[1][0] + R[1][1] / 2
            rz, su = a - b, a + b; sb = linia_sb(m); dk = DK.get((H, Y, c.astimezone(timezone.utc).strftime('%Y-%m-%dT%H'))); q = round(100 * phi(rz / SR)); l = dict(m['lic'] or {}); l['wl'] = [q, 100 - q]
            if not dk: print('  bez linii DraftKings:', m['h'], '–', m['a'])
            mk = rynki(m, lambda t: szansa_b(t, m['h'], m['a'], rz, su), (lambda t: szansa_b(t, m['h'], m['a'], *dk) - szansa_b(t, m['h'], m['a'], *sb)) if dk else None)
            W['A'][k(m)] = {'lic': l, 'mk': mk, 'text': tekst_b(m, rz, su, R, dk, sb, mk), 'wlk': 1 if R else 0}; print('  %s – %s: DraftKings %s, Superbet %s, własna %.1f/%.0f' % (m['h'], m['a'], dk, sb, rz, su))
    zap = lambda: RX.sub(lambda _: '/*WLA*/const WLA=%s;/*WLAEND*/' % json.dumps(W, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/').replace('*/', '* /'), s, count=1)
    s = zap(); r = tas.run_js(off(s), now, KUPONY)
    for b in r['out']:
        b['kiedy'] = kiedy; W['B'].append(b); o = q = 1
        for l in b['L']: o *= l[7]; q *= l[8]
        print('OFF', b['id'], 'stawka', b['st'], 'kurs %.2f szansa %.0f%%' % (o, 100 * q), [(l[4], l[6], l[7], l[8]) for l in b['L']])
    open(p, 'w', encoding='utf-8').write(zap())
    print('Tryb OFF: analiz %d, balans %.2f zł, w grze %.2f zł, rozliczone %d, weszło %d' % (len(W['A']), r['B'], r['play'] + sum(b['st'] for b in r['out']), r['n'], r['won']))


if __name__ == '__main__': main()
