#!/usr/bin/env python3
"""Sztos: strona z ofertą (oferta.html), regulamin.html i prywatnosc.html.

Użycie z folderu repozytorium: python3 -I oferta.py ../index.html
Dane sprzedawcy i linki Tpay: oferta.json (wszystko stamtąd jest publiczne; NIGDY nie wpisuj tam haseł ani kluczy API).
Płatność działa dopiero przy "wlaczone": true i komplecie danych. Uruchamiaj przy każdej aktualizacji, bo strona liczy mecze w pakiecie.
"""
import datetime, html, importlib.util, json, os, re, sys
G = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location('t', G + '/tasiemki.py'); t = importlib.util.module_from_spec(sp); sp.loader.exec_module(t)
O = json.load(open(G + '/oferta.json', encoding='utf-8'))
brak = [k for k in ('sprzedawca', 'adres', 'mail', 'telefon') if not O[k].strip()] + ['link ' + k for k in ('1', '3', '30') if not re.fullmatch(r'https://([a-z0-9-]+\.)*tpay\.com/\S+', O['linki'][k])]
if O['wlaczone'] and brak:
    sys.exit('Nie włączam płatności, brakuje: ' + ', '.join(brak))
r = t.run_js(open(sys.argv[1], encoding='utf-8').read(), datetime.datetime.now(datetime.timezone.utc), r'''
;{const g={};for(const m of [...M,...BK])if(m.an&&m.mk){const k=(m.sp||'f')+m.d;(g[k]=g[k]||[]).push(m)}
print('@@'+JSON.stringify({m:[...M,...BK].map(m=>[m.sp||'f',m.d,kick(m)]),k:Object.fromEntries(Object.entries(g).map(([k,A])=>[k,TD.filter(x=>dayLegs(A,x).length).length]))}))}''')
E = lambda k: html.escape(O[k].strip()) or '[do uzupełnienia]'
kontakt = 'Sprzedawca: %s, %s<br>E-mail: %s · Telefon: %s' % tuple(E(k) for k in ('sprzedawca', 'adres', 'mail', 'telefon')) if O['sprzedawca'] or O['mail'] else 'Dane sprzedawcy i kontakt pojawią się przed startem sprzedaży.'
js = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def put(src, dst, pary):
    s = open(G + '/' + src, encoding='utf-8').read()
    for a, b in pary:
        assert a in s, a
        s = s.replace(a, b)
    assert not re.search(r'@[A-Z]+@', s)
    open(G + '/' + dst, 'w', encoding='utf-8').write(s)


put('oferta-szablon.html', 'oferta.html', [('@OFERTA@', js({'mail': O['mail'], 'linki': O['linki']}) if O['wlaczone'] else 'null'), ('@DANE@', js(r)), ('@KONTAKT@', kontakt)])
dok = open(G + '/dokumenty.html', encoding='utf-8').read()
szkic = '' if O['wlaczone'] else '<p class="szkic"><b>Szkic.</b> Sprzedaż jeszcze nie ruszyła. Dokument czeka na dane sprzedawcy i sprawdzenie przez prawnika.</p>'
glowa, *czesci = re.split(r'<!--(REGULAMIN|PRYWATNOSC)-->', dok)
for nazwa, tresc in zip(czesci[::2], czesci[1::2]):
    tyt = re.search(r'<h1>(.*?)</h1>', tresc)[1]
    s = glowa.replace('@TYTUL@', tyt) + tresc.replace('</h1>', '</h1>' + szkic, 1) + '</main></body></html>\n'
    for k in ('sprzedawca', 'adres', 'mail', 'telefon'):
        s = s.replace('@' + k.upper() + '@', E(k))
    assert not re.search(r'@[A-Z]+@', s)
    open(G + '/' + nazwa.lower() + '.html', 'w', encoding='utf-8').write(s)
print('OK oferta.html, regulamin.html, prywatnosc.html;', 'PŁATNOŚĆ WŁĄCZONA' if O['wlaczone'] else 'płatność wyłączona, brakuje: ' + (', '.join(brak) or 'niczego'))
