#!/usr/bin/env python3
"""Sztos: wersja dla klienta. Wszystkie analizy, kupony i tasiemki, bez wirtualnego balansu i stawek.

Uzycie: python3 -I make_client.py app.html klient.html 2026-12-27
Zamiast dnia mozna podac dokladna chwile, np. 2026-12-24T03:30 (kod na 24 godziny).
Pakiet na mecze z wybranego czasu: python3 -I make_client.py app.html klient.html okno:2026-12-24T18:00/3   (od kiedy / ile dni)
  Klient widzi mecze, kupony i tasiemki tylko z tego czasu; reszty nie ma w pliku. Dostep sie potem nie zamyka.
  Z dopiskiem /zamazane (okno:2026-12-24T00:00/2/zamazane) pozostale dni sa widoczne, ale kupony i analizy sa zamazane
  (pod rozmyciem jest wypelniacz, nie prawdziwe typy).
  Z chwila po oknie (okno:2026-12-30T15:45/1 2026-12-31T15:45) kod zamyka sie o tej porze. Dopisek claude na koncu: kod pokazuje
  zakladke Claude z dni z okna (takze historie), z hokejem, bez NFL (wyjatek na polecenie wlasciciela, 30.12.2026; inne kody maja tryb Ja bez NFL i hokeja).
Dostep konczy sie po podanym dniu (czas polski): aplikacja sie blokuje, a build.py przestaje dolaczac te wersje.
"""
import json, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


# Okno zakupu [od, do) w milisekundach. Klient widzi mecze zaczynajace sie w oknie; jesli pierwszy mecz sportu danego dnia
# jest w oknie, dostaje caly ten dzien (zeby kupon dnia nie byl urwany). Filtr dziala tez w przegladarce (symulacja zakupu).
KW_JS = r"""
const KW=__KW__,kwIn=t=>t>=KW[0]&&t<KW[1],kwG={};
for(const m of [...M,...BK]){const k=(m.sp||'f')+m.d;kwG[k]=Math.min(kwG[k]??1/0,kick(m))}
const kwFull=k=>kwIn(kwG[k]??0),kwM=m=>kwIn(kick(m))||kwFull((m.sp||'f')+m.d),kwD=[...new Set([...M,...BK].filter(kwM).map(m=>m.d))].sort(),kw0=kwD[0]||key(new Date(KW[0]));
const kwOld=m=>m.d<kw0&&m.d<key(new Date(KW[0]))&&!!m.an,kwCut=(A,f)=>A.splice(0,A.length,...A.filter(f)),kwL=([,d,time])=>kick({d,time});
const kwZ=[...M,...BK].filter(m=>kwD.includes(m.d)&&!kwM(m)&&kick(m)<KW[0]).length;
kwCut(TXM,x=>kwIn(kick(x))||kwD.includes(x.d));kwCut(TASH,T=>Object.values(T.t).every(L=>kwIn(Math.min(...L.map(kwL)))));
kwCut(BETS,b=>b.typ==='d'&&(kwFull(b.sp+b.d)||b.d<kw0));kwCut(M,m=>kwM(m)||kwOld(m));kwCut(BK,m=>kwM(m)||kwOld(m));
kwCut(DAYS,d=>kwD.includes(key(d)));if(!DAYS.length)DAYS.push(pdt(kw0));
const kwT=t=>new Date(t).toLocaleString('pl-PL',{timeZone:'Europe/Warsaw',day:'numeric',month:'numeric',hour:'2-digit',minute:'2-digit'});
function kwInfo(){const A=[...M,...BK].filter(kwM),n=A.filter(m=>kick(m)<=NOWT()).length;
  $('kd').innerHTML='<span>🎟️</span><div><b>Twoje mecze: od '+kwT(KW[0])+' do '+kwT(KW[1])+'.</b> '+(A.length?'Masz tu '+A.length+' '+(A.length===1?'mecz':A.length%10>1&&A.length%10<5&&(A.length%100<12||A.length%100>14)?'mecze':'meczów')+'.':'Mecze pojawią się po ogłoszeniu terminarza.')+(n?' Już się zaczęło: '+n+', więc kuponu z takim meczem nie postawisz w całości.':'')+(kwZ?' Wcześniejszych meczów z tych dni ('+kwZ+') nie ma w pakiecie, bo zaczęły się przed jego startem.':'')+'</div>'}
"""

# Zamazane dni przed pakietem i po nim: ZAM to sam terminarz (sport, dzien, godzina, druzyny, liga), bez typow i kursow.
ZAM_JS = r"""
const ZAM=__ZAM__.map(([sp,d,time,h,a,l,tbc])=>({sp,d,time,h,a,l,tbc,src:[],z:1})).filter(m=>!kwM(m));
ALL=()=>[...(sport==='b'?BK:M).filter(kwM),...ZAM.filter(m=>m.sp===(sport==='b'?'b':'f'))];
const zTak='<div class="zlk"><b>🔒 Poza Twoim pakietem</b><span>Twój kod obejmuje mecze: __DNI__.</span></div>';
const zNogi=n=>'<div class="cout">'+Array(n).fill('<div class="leg"><div><small>Drużyna – Drużyna</small><span>Typ jest zakryty</span></div><em><b>0,00</b>00%</em></div>').join('')+'</div>';
const zKupon=(A,t)=>`<h3 class="sec">${t}</h3>${zTak}<div class="zbl" aria-hidden="true"><div class="pick" style="grid-template-columns:repeat(${A.length},minmax(0,1fr))">${A.map(k=>`<div class="zb"><span class="sk">00%</span><small>kurs</small><b>${k}</b></div>`).join('')}</div>${zNogi(3)}</div>`;
const z0={days,list,detail,dayCard,bonus};
days=function(){z0.days();$('days').querySelectorAll('button').forEach(b=>{if(!kwD.includes(b.dataset.k)){b.classList.add('zday');b.querySelector('span').insertAdjacentHTML('beforeend','<i class="zk" aria-label="Poza pakietem">🔒</i>')}})};
list=function(){const g=z0.list();$('list').querySelectorAll('.match').forEach(b=>{if(g[b.dataset.i].z){b.querySelector('.pct').innerHTML='<div class="zbl" aria-hidden="true"><b>00%</b><br>00%</div>';b.querySelector('.cta').innerHTML='🔒 Poza Twoim pakietem<span>›</span>'}});return g};
const zDet=f=>function(m){f(m);if(m&&m.z){const c=$('detail').querySelector('.soonc');c.className='card';c.innerHTML=zKupon(TM.map(x=>x<2?pl(x.toFixed(2)):x),'Kupon meczu i analiza')}};
detail=zDet(z0.detail);
dayCard=function(){if(G.length&&G.every(m=>m.z)){$('dayc').hidden=false;$('dayc').innerHTML=zKupon(TD,'Kupon dnia')}else z0.dayCard()};
bonus=function(){z0.bonus();const c=[...$('bonus').querySelectorAll('.card')].find(x=>x.textContent.includes('najbliższej aktualizacji')),h='<div class="card">'+zKupon(TAS,'Tasiemki z innych dni')+'</div>';if(c)c.outerHTML=h;else $('bonus').insertAdjacentHTML('beforeend',h)};
"""
ZAM_CSS = """<style>
.zbl{filter:blur(7px);user-select:none;-webkit-user-select:none;pointer-events:none}
.zb{position:relative;text-align:center;padding:10px 6px;border-radius:14px;border:1px solid var(--line);background:var(--soft)}.zb small,.zb span{display:block}
.zlk{margin:4px 0 14px;padding:12px 14px;border-radius:14px;background:linear-gradient(90deg,#7c3aed33,#2563eb33);border:1px solid #8b5cf666;font-size:14px}.zlk b{display:block;font-size:15px}
.zday{opacity:.62}.zday .zk{display:block;font-style:normal;font-size:10px;line-height:1}
</style>
"""


def dni_tekst(kw):
    a, b = (datetime.fromtimestamp(x / 1000, ZoneInfo('Europe/Warsaw')) for x in (kw[0], kw[1] - 1))
    M = 'stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia'.split()
    dni = '%d %s' % (b.day, M[b.month - 1])
    if a.date() != b.date():
        dni = ('%d' % a.day if a.month == b.month else '%d %s' % (a.day, M[a.month - 1])) + (' i ' if (b.date() - a.date()).days == 1 else '–') + dni
    return dni


def add_locked(s, full, kw, dni=None):
    import importlib.util, os
    sp = importlib.util.spec_from_file_location('tasiemki', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py'))
    t = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(t)
    tz = ZoneInfo('Europe/Warsaw')
    A = t.run_js(full, datetime.now(tz), ";print('@@'+JSON.stringify([...M,...BK].map(m=>[m.sp||'f',m.d,m.time,m.h,m.a,m.l,m.tbc||0])))")
    js = ZAM_JS.strip().replace('__ZAM__', json.dumps(A, ensure_ascii=False, separators=(',', ':'))).replace('__DNI__', dni or dni_tekst(kw))
    for x, y in (('const ALL=()=>', 'let ALL=()=>'),
                 ('kwCut(DAYS,d=>kwD.includes(key(d)));', ''),
                 ('\nconst first=DAYS.find(d=>d>=now&&M.some(m=>m.d===key(d)))||DAYS[0];', '\nconst first=DAYS.find(d=>d>=now&&kwD.includes(key(d)))||DAYS.find(d=>key(d)===kw0)||DAYS[0];'),
                 ('\nstart({});kwInfo();', '\n' + js + '\nstart({});kwInfo();'),
                 ('</head>', ZAM_CSS + '</head>')):
        assert s.count(x) == 1, (x[:60], s.count(x))
        s = s.replace(x, y)
    return s


def kick(d, t):
    return datetime.fromisoformat(d + 'T' + t).replace(tzinfo=ZoneInfo('Europe/Warsaw')).timestamp() * 1000


def rozloz(s):
    """Listy meczow w pliku: [(sport, poczatek, koniec, [((dzien, godzina) albo None, tekst)])] i pierwszy mecz kazdego dnia."""
    segs, first = [], {}
    for sp, start, end, el in (('f', 'const M=[', '\nconst NOTE=', r"\n \{d:'([\d-]+)',time:'([\d:]+)'"), ('b', 'const BK=[', '\nconst BNOTE=', r"\n b\('([\d-]+)','([\d:]+)'")):
        a = s.index(start) + len(start)
        b = s.rindex(']', a, s.index(end, a))
        at = [m.start() for m in re.finditer(el + r'|\n \.\.\.\[', s[a:b])] + [b - a]
        assert not s[a:a + at[0]].strip(), s[a:a + at[0]][:80]
        items = []
        for x, y in zip(at, at[1:]):
            txt = s[a + x:a + y].rstrip().rstrip(',')
            m = re.match(el, txt)
            if m:
                items.append((m.groups(), txt))
                first[sp + m[1]] = min(first.get(sp + m[1], 9e15), kick(m[1], m[2]))
            else:  # sam terminarz zapisany skrotem ...[[godzina,...]].map(...): zostaje, a odsiewa go filtr w przegladarce
                assert 'an:' not in txt and '.map(' in txt, txt[:80]
                items.append((None, txt))
                d0 = re.search(r"d:'([\d-]+)'", txt)  # jeden dzien dla calej listy albo data przy kazdym meczu
                pary = [(d0[1], t) for t in re.findall(r"\['(\d\d:\d\d)'", txt)] if d0 else re.findall(r"\['([\d-]{10})','(\d\d:\d\d)'", txt)
                assert pary, txt[:80]
                for d, t in pary:
                    first[sp + d] = min(first.get(sp + d, 9e15), kick(d, t))
        segs.append((sp, a, b, items))
    return segs, first


def strip_window(s, kw, stare=True, dod=()):
    """Usuwa z pliku mecze, oferte, kupony i tasiemki spoza okna (stare, rozliczone zostaja do statystyk).
    Te same zasady ma serwer/worker.js (funkcja zloz): zmieniaj oba miejsca naraz."""
    tz = ZoneInfo('Europe/Warsaw')
    inn = lambda x: kw[0] <= x < kw[1]
    segs, first = rozloz(s)
    for d, t in dod:  # mecze z innych lig (WLA.X), ktorych nie ma w liscie M
        first['f' + d] = min(first.get('f' + d, 9e15), kick(d, t))
    days = set()
    full = lambda k: inn(first.get(k, 0))
    good = lambda sp, d, t: inn(kick(d, t)) or full(sp + d)
    for sp, a, b, items in segs:
        days |= {k[0] for k, _ in items if k and good(sp, *k)}
    days |= {k[1:] for k in first if full(k)}
    day0 = datetime.fromtimestamp(kw[0] / 1000, tz).strftime('%Y-%m-%d')
    kd0 = min(days or {day0})
    cut = [k for sp, _, _, items in segs for k, _ in items if k and not good(sp, *k) and kick(*k) < kw[0]]
    for sp, a, b, items in reversed(segs):
        s = s[:a] + ','.join(x for k, x in items if not k or good(sp, *k) or (stare and k[0] < kd0 and k[0] < day0)) + s[b:]
    for name, f in (('TX=', lambda x: inn(kick(x[1], x[2])) or x[1] in days),
                    ('TASH=', lambda T: all(inn(min(kick(l[1], l[2]) for l in L)) for L in T['t'].values())),
                    ('BETS=', lambda b: full(b['sp'] + b['d']) or b['d'] < kd0)):
        a = s.index(name + '[') + len(name)
        v, n = json.JSONDecoder().raw_decode(s[a:])
        s = s[:a] + json.dumps([x for x in v if f(x)], ensure_ascii=False, separators=(',', ':')) + s[a + n:]
    # pierwszy mecz dnia moze byc wyciety, wiec zapamietujemy prawdziwy poczatek kazdego dnia
    return s, first, cut


def add_window(s, kw, first=None, cut=()):
    s = re.sub(r'/\*LAM\*/.*?/\*LAMEND\*/', '/*LAM*/const LAM=[];/*LAMEND*/', s, flags=re.S)  # łamaki są z różnych dni, więc w pakietach ich nie ma
    js = KW_JS.strip().replace('__KW__', kw)
    if first is not None:
        a = 'kwG={};'
        assert js.count(a) == 1
        js = js.replace(a, 'kwG=%s;' % json.dumps({k: int(v) for k, v in first.items()}))
        js = re.sub(r'const kwZ=.*', 'const kwZ=[...%s,...[...M,...BK].filter(m=>!kwM(m)&&kick(m)<KW[0]).map(m=>[m.d])].filter(x=>kwD.includes(x[0])).length;' % (cut if isinstance(cut, str) else json.dumps(cut, separators=(',', ':'))).replace('\\', r'\\'), js)
    for a, b in (("||DAYS[1];\nlet sel", "||DAYS[0];\nlet sel"), ("const first=DAYS.find", js + "\nconst first=DAYS.find"),
                 ('  <div class="info" id="info">', '  <div class="info" id="kd"></div>\n  <div class="info" id="info">'),
                 ("  if(!A.length){$('dayc').innerHTML=", "  if(G.length&&!kwFull((G[0].sp||'f')+G[0].d)){$('dayc').innerHTML='<h3 class=\"sec\">Kupon dnia</h3><p class=\"miss\">Kupon z tego dnia zaczął się przed startem Twojego pakietu, więc go nie ma. Pojedyncze mecze i ich analizy masz niżej.</p>';return}\n  if(!A.length){$('dayc').innerHTML="),
                 ("window.claude?.hot?.ready?window.claude.hot.ready(start):start(window.claude?.hot?.data??{});",
                  "start({});kwInfo();setInterval(kwInfo,30000);if(!M.some(m=>m.d===key(sel))&&BK.some(m=>m.d===key(sel)))document.querySelector('.sports [data-sp=\"b\"]').click();")):
        assert s.count(a) == 1, (a[:60], s.count(a))
        s = s.replace(a, b)
    return s


def dane(s, n):
    return json.JSONDecoder().raw_decode(s[s.index(n) + len(n):])[0]


def wspolne(s, zakres=None):
    """Dni z WSPD (tryb Ja ma te same mecze i kupony co tryb Claude): zwykly kod dostaje z WLA tylko te mecze, a ich wyniki trafiaja do FIN.
    zakres (pierwszy, ostatni dzien): kod z zakladka Claude, wszystkie te dni, a mecze bez analizy Claude'a zostaja bez analizy"""
    D, W = dane(s, 'const WSPD='), dane(s, 'const WLA=')
    jest = lambda q, v: zakres[0] <= q[:10] <= zakres[1] if zakres else q[:10] in D['b' if 'wlk' in v else 'f']
    A = {q: v for q, v in W['A'].items() if jest(q, v)}
    X = [{y: v[y] for y in ('d', 'time', 'l', 'h', 'a')} for q, v in W['X'].items() if jest(q, {})]
    F = {q: v for q, v in W['F'].items() if jest(q, {})}
    zw = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    if F:
        s, n = re.subn(r'(/\*FIN\*/const FINASOF="[^"]*",FIN=\{)', lambda m: m[1] + zw(F)[1:-1] + ',', s); assert n == 1
    if A or X:
        i = s.index('/*WLA*/'); i = s.rindex('/*ADM*/', 0, i)
        s = s[:i] + '/*WSP*/{const W=%s;W.X.forEach(wzM);for(const m of [...M,...BK]){const w=W.A[m.d+"|"+m.h+"|"+m.a];if(!m.an)continue;if(w)wzA(m,w);else if(%d){m.an=null;m.note="Do tego meczu nie ma analizy."}}}/*WSPEND*/\n' % (zw({'A': A, 'X': X}), bool(zakres)) + s[i:]
    return s.replace('Mecz dodany w trybie Claude. ', '')


def sporty(s, kw):
    """Hokej z dniami z okna (dzien liczy sie, gdy jego pierwszy mecz jest w oknie). Bez NFL (usuniety na prosbe wlasciciela, 30.12.2026), tenisa, statystyk i balansu."""
    m = re.search(r'/\*HOK\*/(.*?)/\*HOKEND\*/', s, re.S); h = m[1]; O = dane(h, 'const SPO='); X = O['x']; J = {'kiedy': O['kiedy'], 'ten': [], 'nfl': [], 'kup': [], 'x': {'m': [], 'k': [], 'l': {}, 'kiedy': X['kiedy']}}
    t = lambda x: datetime.fromisoformat(x['start']).timestamp() * 1000
    for g, kup in (('nhl', 'kuph'),):
        W = [x for x in X['m'] if x['g'] == g]; pierw = {}
        for x in W + O[g]: pierw[x['start'][:10]] = min(pierw.get(x['start'][:10], 9e15), t(x))
        D = {d for d, v in pierw.items() if kw[0] <= v < kw[1]}; M = [x for x in W if x['start'][:10] in D]; J[g] = [x for x in O[g] if x['start'][:10] in D]
        J[kup] = [k for k in O[kup] if set(k['ids']) <= {x['id'] for x in J[g]}]; J['x']['m'] += M; J['x']['k'] += [x for x in X['k'] if x['g'] == g and x['d'] in D]
        for x in M + J[g]: J['x']['l'].update({n: X['l'][n] for n in (x['h'], x['a']) if n in X['l']})
    h, n = re.subn(r'/\*SPO\*/.*?/\*SPOEND\*/', lambda _: 'const SPO=%s;' % json.dumps(J, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'), h, flags=re.S); assert n == 1
    for a, b in (("L=SPX.M.filter(m=>m.g===g),days=DAYS;", "L=SPX.M.filter(m=>m.g===g),days=[];"), ("z=stxTypy([g],'a'),", ''),
                 (" liczy się do statystyk, ale nie do balansu.</b> ${N.o} Nasze typy: ${z.length?`weszło <b>${z.filter(b=>b.h).length} z ${z.length}</b>`:'jeszcze brak wyników'}.", '.</b> ${N.o}'),
                 ('Liczy się do statystyk, ale nie do balansu.', ''), ("(L.find(m=>m.k0>NOWT())||{d:key(now)}).d", "(L.find(m=>m.k0>NOWT())||L[L.length-1]||{d:key(now)}).d")):
        assert h.count(a) == 1, (h.count(a), a[:60]); h = h.replace(a, b)
    return h + """
document.querySelector('.sports').classList.add('pelne');
for(const [k,n] of [['nhl','🏒 Hokej']])if(SPX.M.some(m=>m.g===k)){$('bonusbtn').insertAdjacentHTML('beforebegin',`<button id="${k}btn" class="spbtn" aria-pressed="false">${n}</button>`);
  $('lamaki').insertAdjacentHTML('afterend',`<main id="${k}" class="spm" hidden></main>`);EXT[k]=k+'btn';EXTF[k]=()=>nowe(k);$(k+'btn').addEventListener('click',()=>extra(k))}
for(const i of ['bonusbtn','lambtn','calbtn'])$(i).style.display='none';
dayLegs=(A,t)=>{const b=BETS.find(b=>b.sp===(A[0].sp||'f')&&b.d===A[0].d&&b.k===t);return b?betL(b):[]};
{const c0=dayCoupon;dayCoupon=(A,t)=>dayLegs(A,t).length?c0(A,t):`<p class="miss">${A.some(m=>kick(m)<=NOWT())?'Na ten dzień nie było kuponu z tym kursem.':'Na razie nie ma kuponu z tym kursem: z tych meczów nie da się ułożyć takiego, który by się opłacał. Sprawdzimy jeszcze raz przy aktualizacji.'}</p>`}
// po zmianie sportu otwiera sie dzien z najblizszymi meczami, a gdy takich nie ma, ostatni z historii
{let ls=sport;const r0=render;render=function(o){if(sport!==ls){ls=sport;const X=(sport==='b'?BK:M).filter(kwM).map(m=>[m.d,kick(m)>NOWT()]).sort(),d=(X.find(x=>x[1])||(X.some(x=>x[0]===key(sel))?0:X[X.length-1])||[])[0];if(d)sel=pdt(d)}r0(o)}}
{const dt=d=>+d.slice(8)+' '+MG[+d.slice(5,7)-1],T=[[M,'piłka nożna'],[BK,'koszykówka'],[SPX.M.filter(m=>m.g==='nhl'),'hokej']].map(([A,n])=>{const q=A.filter(m=>m.g||kwM(m)).map(m=>m.d).sort().pop();return q&&n+' z '+dt(q)}).filter(Boolean),od=[...M,...BK].filter(kwM).map(m=>m.d).sort()[0];
kwInfo=function(){$('kd').innerHTML='<span>🎟️</span><div><b>Kod działa do __DO__.</b> W środku: '+T.join(', ')+', razem z kuponami, i historia od '+dt(od)+'.</div>'}}
"""


def jak_claude(s, zrodlo):
    """Kod na dobe ma pokazywac dokladnie to, co zakladka Claude: kupony dnia tylko z WLA (bez nich komunikat, nic z trybu Ja) i skutecznosc trybu Claude, jako „2 z 2”, nie „100%”"""
    import importlib.util, os
    sp = importlib.util.spec_from_file_location('tasiemki', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py'))
    t = importlib.util.module_from_spec(sp); sp.loader.exec_module(t)
    S = t.run_js(zrodlo, datetime.now(ZoneInfo('Europe/Warsaw')), """;tryb(false);finW();print('@@'+JSON.stringify({s:settle(),d:Object.fromEntries(['f','b'].map(g=>[g,[...new Set([...M,...BK].filter(m=>m.an&&fin(m)&&(m.sp||'f')===g).map(m=>+m.d.slice(8)+'.'+m.d.slice(5,7)))].join(', ')]))}))""")
    B = [{k: b[k] for k in ('typ', 'sp', 'd', 'k', 'mp', 'L')} for b in dane(zrodlo, 'const WLA=')['B'] if b['typ'] == 'd']; zw = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    s, n = re.subn(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', lambda _: '/*BET*/const BETS=%s;/*BETEND*/' % zw(B), s, flags=re.S); assert n == 1
    for a, b in (('function settle(){const S={};', 'const WSK=%s,WSD=%s;function settle(){return WSK;const S={};' % (zw(S['s']), zw(S['d']))),
                 ("return x&&x[1]?Math.round(x[0]/x[1]*100)+'%':SK.w", "return x&&x[1]?x[0]+' z '+x[1]:SK.w"),
                 ('<span class="sk">%</span>skuteczność kuponów dnia z tym kursem ${SPN()}, liczona osobno dla każdego kursu ze wszystkich rozliczonych dni', 'Nad kursem: ile kuponów dnia z tym kursem weszło ${SPN()}, ze wszystkich rozliczonych dni'),
                 ("' ('+[...new Set([...M,...BK].filter(m=>m.an&&fin(m)&&(m.sp||'f')===sport&&m.d>=odZ()).map(m=>+m.d.slice(8)+'.'+m.d.slice(5,7)))].join(', ')+')'", "' ('+WSD[sport]+')'"),
                 ("""<span class="sk">%</span>skuteczność ${id==='d'?'kuponów dnia':'kuponów meczu'} z tym kursem ${SPN()}, liczona osobno dla każdego kursu ze wszystkich rozliczonych meczów""", "Nad kursem: ile ${id==='d'?'kuponów dnia':'kuponów meczu'} z tym kursem weszło ${SPN()}, ze wszystkich rozliczonych meczów")):
        assert s.count(a) == 1, (s.count(a), a[:80]); s = s.replace(a, b)
    return s


def bez_balansu(s, wsp=True, zakres=None):
    if wsp:
        s = wspolne(s, zakres)
    s, n = re.subn(r'/\*ADM\*/.*?/\*ADMEND\*/', '', s, flags=re.S)

    # kupony dnia zostaja te same co w pelnej wersji, ale bez stawek, dat postawienia i tasiemek
    def bets(m):
        b = [{k: x[k] for k in ('typ', 'sp', 'd', 'k', 'mp', 'L')} for x in json.loads(m.group(1)) if x['typ'] == 'd']
        return '/*BET*/const BETS=%s;/*BETEND*/' % json.dumps(b, ensure_ascii=False, separators=(',', ':'))
    s, nb = re.subn(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', bets, s, flags=re.S)
    return s, n, nb


def klient(s):
    s, n, nb = bez_balansu(s, False)
    assert (n, nb) == (3, 1), (n, nb)
    assert not any(x in s for x in ('stabtn', 'const STA=', 'EXTF.staty', '#staty', 'const SPO=', 'spbtn"', 'nhlbtn', 'SPO.', 'Hokej NHL', 'const WLA=', 'sztosTryb', 'trybbtn')), 'Statystyki i inne sporty sa tylko na pelny kod'
    return s


def main():
    src, dst, do = sys.argv[1:4]
    kd = None; zamk = hok = False
    if do.startswith('okno:'):
        kd, do = do[5:], (sys.argv[4:] + ['2100-01-01'])[0]
        zamk, hok = len(sys.argv) > 4, sys.argv[5:] == ['claude']
    end = datetime.fromisoformat(do).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
    d = '%d.%02d' % (end.day, end.month)
    if 'T' in do:
        d += end.strftime(', %H:%M')
    else:
        end += timedelta(days=1)
    ms = int(end.timestamp() * 1000)
    s = zrodlo = open(src, encoding='utf-8').read()
    if hok:
        x0, ile = kd.split('/')[:2]; x0 = datetime.fromisoformat(x0)
        zakres = (x0.strftime('%Y-%m-%d'), (x0 + timedelta(days=int(ile), minutes=-1)).strftime('%Y-%m-%d'))
    s, n, nb = bez_balansu(s, zakres=zakres if hok else None)
    if hok:
        s = jak_claude(s, zrodlo)
    if kd == '__KW__':  # symulacja: okno wstawia panel
        s = add_window(s, kd)
    elif kd:
        t0, ile, *zam = kd.split('/')
        if zam not in ([], ['zamazane']):
            sys.exit('Po liczbie dni moze byc tylko /zamazane')
        full = s
        t0 = datetime.fromisoformat(t0).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
        kw = [int(x.timestamp() * 1000) for x in (t0, t0 + timedelta(days=int(ile)))]
        s, first, cut = strip_window(s, kw, not hok, [(x['d'], x['time']) for x in dane(zrodlo, 'const WLA=')['X'].values()] if hok else ())
        s = add_window(s, json.dumps(kw, separators=(',', ':')), first, cut)
        if zam:
            s = add_locked(s, full, kw)
        if hok:
            a = '\nstart({});kwInfo();'; assert s.count(a) == 1; s = s.replace(a, '\n' + sporty(zrodlo, kw).replace('__DO__', d) + a[1:])
    lock = ("<script>\n{const KON=%d;if(Date.now()>=KON){document.body.innerHTML='<main style=\"display:block;max-width:420px;margin:20vh auto;padding:24px;text-align:center\">"
            "<h1 style=\"font-size:26px;margin-bottom:10px\">Dostęp wygasł</h1><p>Ten kod działał do %s.</p></main>';throw new Error('Dostęp wygasł')}"
            "setInterval(()=>{if(Date.now()>=KON)location.reload()},30000);\n") % (ms, d if 'T' in do else d + ' włącznie')
    s, nl = (s, 1) if kd and not zamk else re.subn(r'<script>\s*\{', lambda m: lock, s, count=1)
    a = "'Kursy i terminarz z '+UPD"
    nu = s.count(a)
    if not kd or zamk:
        s = s.replace(a, a + "+' · dostęp do %s'" % d)
    bad = [w for w in ('Mój balans', 'BAL0', 'balbtn', 'STK=', '"typ":"t"', 'saldo.py', 'betR', 'const WLA=', 'sztosTryb', 'trybbtn', 'stabtn', 'const STA=', 'nflbtn', 'tenbtn') if w in s] + re.findall(r'"st":\s*[\d.]+', s)[:1]  # "st":[…] to przewidywane statystyki, liczba to stawka
    if (n, nb, nl, nu) != (3, 1, 1, 1) or bad:
        sys.exit('Blad wersji klienta: %s %s' % ((n, nb, nl, nu), bad))
    open(dst, 'w', encoding='utf-8').write(s)
    print('OK: %s (%s)' % (dst, 'mecze od ' + kd if kd else 'dostep do ' + d))


if __name__ == '__main__':
    main()
