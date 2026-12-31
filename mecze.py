#!/usr/bin/env python3
"""Sztos: próba „kupony meczu” na niby (29.12.2026, pomysł właściciela). 8 meczów po 4 kupony (kurs 1,30, 1,50, 2 i 5) z trybu Claude.

  python3 mecze.py ../index.html           # przy aktualizacji, po wyniki.py i wlasne.py: rozlicz i pokaż wynik (też po podatku 12% od stawki)
  python3 mecze.py ../index.html --zapisz '2026-12-29|Hull City|Leeds United' ...   # zapisz kupony z podanych meczów

Zapisany kupon się nie zmienia. Nie wchodzi do balansu. Kursy z jednego meczu są mnożone; Bet Builder Superbetu zwykle liczy je inaczej.
Plik: ../mecze-kupony.json
"""
import json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); PLIK = os.path.join(HERE, '..', 'mecze-kupony.json')
JS = """;{const Z=%s,C=%s,N=[];tryb(false);finW();const A=[...M,...BK],id=m=>m.d+'|'+m.h.trim()+'|'+m.a;
for(const k of Z){const m=A.find(x=>id(x)===k);if(m&&m.an&&m.mk&&!fin(m)&&kick(m)>NOWT())for(const T of TM){const L=bestCoupon(mGroups(m),T);N.push({id:k+'|'+T,m:k,sp:m.sp||'f',time:m.time,k:T,L:L.map(l=>[l.t,l.o,l.p])})}}
print('@@'+JSON.stringify({N,W:C.map(c=>{const m=A.find(x=>id(x)===c.m);if(!m||!fin(m))return null;const L=c.L.map(l=>({t:l[0],o:l[1],p:l[2],x:m})),w=cst(L);return w===null?null:[w,L.reduce((a,l)=>a*legO(l),1)]})}))}"""


def main():
    import tasiemki
    now = datetime.now(ZoneInfo('Europe/Warsaw')); B = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else []
    Z = sys.argv[3:] if '--zapisz' in sys.argv else []; O = [c for c in B if 'r' not in c]
    R = tasiemki.run_js(open(sys.argv[1], encoding='utf-8').read(), now, JS % (json.dumps(Z), json.dumps(O)))
    for c, w in zip(O, R['W']):
        if w: c['r'], c['o'] = w
    ma = {c['id'] for c in B}
    for c in R['N']:
        if c['id'] not in ma: c['kiedy'] = now.strftime('%d.%m, %H:%M'); B.append(c)
    json.dump(B, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    od = '2027-01-02' if now.strftime('%Y-%m-%d') >= '2027-01-02' else ''   # od 2.01.2027 statystyki od zera
    for T in (1.3, 1.5, 2, 5):
        z = [c for c in B if c['k'] == T and c['id'][:10] >= od]; r = [c for c in z if 'r' in c]; w = sum(c['r'] * c['o'] for c in r)
        print('kurs %s: zapisane %d, rozliczone %d, weszło %d, zwrot ze 100 zł: %s, po podatku %s' % (T, len(z), len(r), sum(c['r'] for c in r), '%.0f' % (100 * w / len(r)) if r else '-', '%.0f' % (88 * w / len(r)) if r else '-'))
    return B


if __name__ == '__main__': main()
