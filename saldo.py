#!/usr/bin/env python3
"""Sztos: wirtualny balans. „Stawia” nowe kupony dnia i tasiemki (bez prawdziwych pieniędzy, bez łączenia z bukmacherem).

  python3 -I saldo.py ../index.html
  python3 -I saldo.py ../index.html --chwila 2026-12-23T00:45:00+01:00   # kupony opublikowane przed meczami, a dopisane później
  python3 -I saldo.py ../index.html --tasiemki 2026-12-22T11:01   # tylko wskazany starszy zestaw, z chwilą jego ułożenia

Stawia tylko kupony, w których żaden mecz się jeszcze nie zaczął, i na które starcza wolnych środków. Typy, kursy i stawka
zostają zamrożone w bloku /*BET*/. Balans liczy sama aplikacja (funkcja bal()).
"""
import importlib.util, json, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

_sp = importlib.util.spec_from_file_location('tas', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py'))
tas = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(tas)
RX = re.compile(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', re.S)
DUMP = r'''
;{const N=NOWT(),S=bal(),has=new Set(BETS.map(b=>b.id)),out=[],skip=[];let free=S.B-S.play;
const put=b=>{if(!b.L.length)return;if(b.st>free){skip.push(b.id+' (brak srodkow)');return}free-=b.st;out.push(b)};
const days={};for(const m of [...M,...BK])if(m.an&&m.mk){const k=(m.sp||'f')+'|'+m.d;(days[k]=days[k]||[]).push(m)}
const ONLY=__ONLY__;if(!ONLY)for(const [q,A] of Object.entries(days).sort((a,b)=>a[0].slice(2)<b[0].slice(2)?-1:1)){const [sp,d]=q.split('|');if(!A.every(m=>kick(m)>N)||sp==='f'&&Math.min(...A.map(kick))-N>ZAMH*36e5)continue;
  for(const k of TD){const id='d|'+q+'|'+k;if(has.has(id))continue;const L=dayLegs(A,k);
    put({id,typ:'d',sp,d,k,st:S.stake(L,k),mp:L.minP||0,L:L.map(l=>[l.x.sp||'f',l.x.d,l.x.time,l.x.l||'',l.x.h,l.x.a,l.t,l.o,Math.round(l.p*1000)/1000,l.sb?1:0])})}}
const NT=TASH.find(T=>!T.sw);for(const T of ONLY?TASH.filter(T=>T.id===ONLY):[...(NT?[NT]:[]),...TASH.filter(T=>T.sw)])for(const k of TAS){const id='t|'+T.id+'|'+k;if(has.has(id))continue;
  const L=T.t[k];if(!tasL(T)(k).every(l=>kick(l.x)>N)){skip.push(id+' (mecz juz sie zaczal)');continue}
  put({id,typ:'t',z:T.kiedy,...(T.sw?{sw:1}:{}),k,st:S.stake(tasL(T)(k)),mp:0,L})}
print('@@'+JSON.stringify({out,skip,B:S.B,play:S.play}))}
'''


def main():
    path = sys.argv[1]
    # karta „Dokładne liczby” dla analiz na najbliższe 2 dni; brak sieci nie może zatrzymać rozliczenia
    import subprocess
    from datetime import timedelta
    d = datetime.now(ZoneInfo('Europe/Warsaw'))
    try:
        r = subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'druzyny.py'), path, d.strftime('%Y-%m-%d'), (d + timedelta(days=2)).strftime('%Y-%m-%d'), '--wpisz'], capture_output=True, text=True, timeout=150)
        print(((r.stdout.strip().splitlines() or [''])[-1] + ' ' + r.stderr[-300:]).strip())
    except subprocess.TimeoutExpired:
        print('Dokładne liczby: przekroczony czas, zostają poprzednie')
    s = open(path, encoding='utf-8').read()
    m = RX.search(s)
    bets = json.loads(m.group(1))
    now = datetime.now(ZoneInfo('Europe/Warsaw'))
    if '--chwila' in sys.argv:
        now = datetime.fromisoformat(sys.argv[sys.argv.index('--chwila') + 1]).astimezone(ZoneInfo('Europe/Warsaw'))
    only = None
    if '--tasiemki' in sys.argv:
        only = sys.argv[sys.argv.index('--tasiemki') + 1]
        now = datetime.fromisoformat(only[:16]).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
    r = tas.run_js(s, now, DUMP.replace('__ONLY__', json.dumps(only)))
    for b in r['out']:
        b['kiedy'] = now.strftime('%d.%m, %H:%M')
        o = 1
        for l in b['L']:
            o *= l[7]
        print('STAWIAM', b['id'], 'stawka', b['st'], 'kurs', round(o, 2))
    for x in r['skip']:
        print('pomijam', x)
    bets += r['out']
    s = s[:m.start()] + '/*BET*/const BETS=%s;/*BETEND*/' % json.dumps(bets, ensure_ascii=False, separators=(',', ':')) + s[m.end():]
    open(path, 'w', encoding='utf-8').write(s)
    print('Balans %.2f zł, w grze %.2f zł, kuponów %d' % (r['B'], r['play'] + sum(b['st'] for b in r['out']), len(bets)))


if __name__ == '__main__':
    main()
