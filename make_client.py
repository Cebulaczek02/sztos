#!/usr/bin/env python3
"""Sztos: wersja dla klienta. Wszystkie analizy, kupony i tasiemki, bez wirtualnego balansu i stawek.

Uzycie: python3 -I make_client.py app.html klient.html 2026-12-27
Zamiast dnia mozna podac dokladna chwile, np. 2026-12-24T03:30 (kod na 24 godziny).
Pakiet na mecze z wybranego czasu: python3 -I make_client.py app.html klient.html okno:2026-12-24T18:00/3   (od kiedy / ile dni)
  Klient widzi mecze, kupony i tasiemki tylko z tego czasu; reszty nie ma w pliku. Dostep sie potem nie zamyka.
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


def strip_window(s, kw):
    """Usuwa z pliku mecze, oferte, kupony i tasiemki spoza okna (stare, rozliczone zostaja do statystyk)."""
    tz = ZoneInfo('Europe/Warsaw')
    kick = lambda d, t: datetime.fromisoformat(d + 'T' + t).replace(tzinfo=tz).timestamp() * 1000
    inn = lambda x: kw[0] <= x < kw[1]
    segs, first, days = [], {}, set()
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
    full = lambda k: inn(first.get(k, 0))
    good = lambda sp, d, t: inn(kick(d, t)) or full(sp + d)
    for sp, a, b, items in segs:
        days |= {k[0] for k, _ in items if k and good(sp, *k)}
    days |= {k[1:] for k in first if full(k)}
    day0 = datetime.fromtimestamp(kw[0] / 1000, tz).strftime('%Y-%m-%d')
    kd0 = min(days or {day0})
    cut = [k for sp, _, _, items in segs for k, _ in items if k and not good(sp, *k) and kick(*k) < kw[0]]
    for sp, a, b, items in reversed(segs):
        s = s[:a] + ','.join(x for k, x in items if not k or good(sp, *k) or (k[0] < kd0 and k[0] < day0)) + s[b:]
    for name, f in (('TX=', lambda x: inn(kick(x[1], x[2])) or x[1] in days),
                    ('TASH=', lambda T: all(inn(min(kick(l[1], l[2]) for l in L)) for L in T['t'].values())),
                    ('BETS=', lambda b: full(b['sp'] + b['d']) or b['d'] < kd0)):
        a = s.index(name + '[') + len(name)
        v, n = json.JSONDecoder().raw_decode(s[a:])
        s = s[:a] + json.dumps([x for x in v if f(x)], ensure_ascii=False, separators=(',', ':')) + s[a + n:]
    # pierwszy mecz dnia moze byc wyciety, wiec zapamietujemy prawdziwy poczatek kazdego dnia
    return s, first, cut


def add_window(s, kw, first=None, cut=()):
    js = KW_JS.strip().replace('__KW__', kw)
    if first is not None:
        a = 'kwG={};'
        assert js.count(a) == 1
        js = js.replace(a, 'kwG=%s;' % json.dumps({k: int(v) for k, v in first.items()}))
        js = re.sub(r'const kwZ=.*', 'const kwZ=[...%s,...[...M,...BK].filter(m=>!kwM(m)&&kick(m)<KW[0]).map(m=>[m.d])].filter(x=>kwD.includes(x[0])).length;' % json.dumps(cut), js)
    for a, b in (("||DAYS[1];\nlet sel", "||DAYS[0];\nlet sel"), ("const first=DAYS.find", js + "\nconst first=DAYS.find"),
                 ('  <div class="info" id="info">', '  <div class="info" id="kd"></div>\n  <div class="info" id="info">'),
                 ("  if(!A.length){$('dayc').innerHTML=", "  if(G.length&&!kwFull((G[0].sp||'f')+G[0].d)){$('dayc').innerHTML='<h3 class=\"sec\">Kupon dnia</h3><p class=\"miss\">Kupon z tego dnia zaczął się przed startem Twojego pakietu, więc go nie ma. Pojedyncze mecze i ich analizy masz niżej.</p>';return}\n  if(!A.length){$('dayc').innerHTML="),
                 ("window.claude?.hot?.ready?window.claude.hot.ready(start):start(window.claude?.hot?.data??{});",
                  "start({});kwInfo();setInterval(kwInfo,30000);if(!M.some(m=>m.d===key(sel))&&BK.some(m=>m.d===key(sel)))document.querySelector('.sports [data-sp=\"b\"]').click();")):
        assert s.count(a) == 1, (a[:60], s.count(a))
        s = s.replace(a, b)
    return s


def main():
    src, dst, do = sys.argv[1:4]
    kd = None
    if do.startswith('okno:'):
        kd, do = do[5:], '2100-01-01'
    end = datetime.fromisoformat(do).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
    d = '%d.%02d' % (end.day, end.month)
    if 'T' in do:
        d += end.strftime(', %H:%M')
    else:
        end += timedelta(days=1)
    ms = int(end.timestamp() * 1000)
    s = open(src, encoding='utf-8').read()
    s, n = re.subn(r'/\*ADM\*/.*?/\*ADMEND\*/', '', s, flags=re.S)

    # kupony dnia zostaja te same co w pelnej wersji, ale bez stawek, dat postawienia i tasiemek
    def bets(m):
        b = [{k: x[k] for k in ('typ', 'sp', 'd', 'k', 'mp', 'L')} for x in json.loads(m.group(1)) if x['typ'] == 'd']
        return '/*BET*/const BETS=%s;/*BETEND*/' % json.dumps(b, ensure_ascii=False, separators=(',', ':'))
    s, nb = re.subn(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', bets, s, flags=re.S)
    if kd == '__KW__':  # symulacja: okno wstawia panel
        s = add_window(s, kd)
    elif kd:
        t0, ile = kd.split('/')
        t0 = datetime.fromisoformat(t0).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
        kw = [int(x.timestamp() * 1000) for x in (t0, t0 + timedelta(days=int(ile)))]
        s, first, cut = strip_window(s, kw)
        s = add_window(s, json.dumps(kw), first, cut)
    lock = ("<script>\n{const KON=%d;if(Date.now()>=KON){document.body.innerHTML='<main style=\"display:block;max-width:420px;margin:20vh auto;padding:24px;text-align:center\">"
            "<h1 style=\"font-size:26px;margin-bottom:10px\">Dostęp wygasł</h1><p>Ten kod działał do %s.</p></main>';throw new Error('Dostęp wygasł')}"
            "setInterval(()=>{if(Date.now()>=KON)location.reload()},30000);\n") % (ms, d if 'T' in do else d + ' włącznie')
    s, nl = (s, 1) if kd else re.subn(r'<script>\s*\{', lambda m: lock, s, count=1)
    a = "'Kursy i terminarz z '+UPD"
    nu = s.count(a)
    if not kd:
        s = s.replace(a, a + "+' · dostęp do %s'" % d)
    bad = [w for w in ('Mój balans', 'BAL0', 'balbtn', 'STK=', '"st":', '"typ":"t"', 'saldo.py', 'betR') if w in s]
    if (n, nb, nl, nu) != (3, 1, 1, 1) or bad:
        sys.exit('Blad wersji klienta: %s %s' % ((n, nb, nl, nu), bad))
    open(dst, 'w', encoding='utf-8').write(s)
    print('OK: %s (%s)' % (dst, 'mecze od ' + kd + ' dni' if kd else 'dostep do ' + d))


if __name__ == '__main__':
    main()
