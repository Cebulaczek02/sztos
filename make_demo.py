#!/usr/bin/env python3
"""Sztos: wersja podgladu (demo) bez prawdziwych analiz.

Uzycie: python3 make_demo.py app.html demo.html

Z aplikacji usuwa tresc analiz (obiekty an:{...}, notatki, celne strzaly, kursy Superbet)
i wstawia w ich miejsce wypelniacz. Dzieki temu kod podgladu nie daje dostepu do analiz,
nawet po zdjeciu rozmycia w przegladarce. Mecze, godziny, herby i tabele zostaja.
"""
import re, sys

FILL = "'Treść dostępna po wpisaniu pełnego kodu.'"
AN_F = ("{ph:34,pd:33,pa:33,psrc:" + FILL + ",s:[1,1],"
        "st:[['Gole',1.3,1.3],['Rzuty rożne',5,5],['Strzały celne',4,4],['Faule',11,11],['Kartki',2,2]],"
        "mh:'4-3-3',ma:'4-3-3',sc:['—','—'],ctx:[" + ",".join([FILL] * 3) + "],"
        "inj:[[" + FILL + "," + FILL + "],[" + FILL + "," + FILL + "]],h2h:" + FILL + ",text:[" + FILL + "," + FILL + "],src:[]}")
AN_B = ("{ph:50,psrc:" + FILL + ",s:[110,110],ctx:[" + ",".join([FILL] * 3) + "],"
        "inj:[[" + FILL + "],[" + FILL + "]],text:[" + FILL + "," + FILL + "],src:[]}")


def match_end(s, i):
    """i wskazuje na '{' albo '['; zwraca indeks za pasujacym nawiasem (pomija napisy)."""
    depth, q, j = 0, None, i
    while j < len(s):
        c = s[j]
        if q:
            if c == '\\':
                j += 2
                continue
            if c == q:
                q = None
        elif c in '\'"`':
            q = c
        elif c in '{[':
            depth += 1
        elif c in '}]':
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    raise ValueError('niedomkniety nawias')


def replace_objs(s, start_marker, end_marker, key, repl):
    a = s.index(start_marker)
    b = s.index(end_marker, a)
    seg, out, i, n = s[a:b], [], 0, 0
    while True:
        k = seg.find(key, i)
        if k < 0:
            break
        o = k + len(key) - 1
        e = match_end(seg, o)
        out.append(seg[i:k] + key[:-1] + repl)
        i, n = e, n + 1
    out.append(seg[i:])
    return s[:a] + ''.join(out) + s[b:], n


def replace_const(s, name, repl):
    k = s.index('const ' + name + '=')
    o = k + len('const ' + name + '=')
    e = match_end(s, o)
    return s[:o] + repl + s[e:]


def main():
    src, dst = sys.argv[1], sys.argv[2]
    s = open(src, encoding='utf-8').read()
    s, nf = replace_objs(s, 'const M=', '\nconst NOTE=', 'an:{', AN_F)
    s, nb = replace_objs(s, 'const BK=', '\nconst BNOTE=', 'an:{', AN_B)
    # uzasadnienia "bez analizy" i celne strzaly/kursy
    a = s.index('const BK=')
    b = s.index('\nconst BNOTE=', a)
    s = s[:a] + re.sub(r"note:'(?:[^'\\]|\\.)*'", 'note:' + FILL, s[a:b]) + s[b:]
    sot = s[s.index('const SOT='):]
    keys = re.findall(r"\n '([^']+\|[^']+)':\[", sot[:match_end(sot, len('const SOT='))])
    s = replace_const(s, 'SOT', '{' + ','.join(
        "'%s':[['Zawodnik 1','h',1,%s,[]],['Zawodnik 2','a',1,%s,[]]]" % (k, FILL, FILL) for k in keys) + '}')
    s = replace_const(s, 'SB', '{}')
    s = re.sub(r'/\*TX\*/.*?/\*TXEND\*/', lambda m: "/*TX*/const TXASOF='',TX=[];/*TXEND*/", s, flags=re.S)
    s = re.sub(r'/\*TAS\*/.*?/\*TASEND\*/', lambda m: '/*TAS*/const TASH=[],TRES={};/*TASEND*/', s, flags=re.S)
    s = re.sub(r'/\*LAM\*/.*?/\*LAMEND\*/', '/*LAM*/const LAM=[];/*LAMEND*/', s, flags=re.S)
    s = re.sub(r'/\*SPO\*/.*?/\*SPOEND\*/', '/*SPO*/const SPO={"nfl":[],"kup":[],"ten":[]};/*SPOEND*/', s, flags=re.S)
    s = re.sub(r'/\*BET\*/.*?/\*BETEND\*/', lambda m: '/*BET*/const BETS=[];/*BETEND*/', s, flags=re.S)
    s, na = re.subn(r'/\*ADM\*/.*?/\*ADMEND\*/', '', s, flags=re.S)  # balans tylko na pelny kod
    if na != 3 or any(x in s for x in ('balbtn"', 'stabtn', 'const STA=', 'EXTF.staty', '#staty')):
        sys.exit('Balans nie zostal wyciety z wersji podgladu')
    s = s.replace('</head>', DEMO_CSS + '</head>', 1)
    s = s.replace('<script>', DEMO_JS + '<script>', 1)
    open(dst, 'w', encoding='utf-8').write(s)
    print('OK: %s (podmienione analizy: pilka %d, kosz %d, celne strzaly: %d meczow)' % (dst, nf, nb, len(keys)))


DEMO_CSS = """<style>
html.demo .match .pct,html.demo .match .mbar,
html.demo #dayc>*:not(h3),html.demo #bonus .card>*:not(h3),
html.demo #detail .card>*:not(h3),
html.demo #detail .hero .score,html.demo #detail .hero .prob,html.demo #detail .hero .plab,html.demo #detail .hero .psrc{filter:blur(7px);user-select:none;pointer-events:none}
html.demo #detail .card>h3 .badge,html.demo #dayc>h3 .badge{display:none}
.demobar{max-width:1000px;margin:14px auto 0;padding:12px 16px;border-radius:16px;background:linear-gradient(90deg,#7c3aed33,#2563eb33);border:1px solid #8b5cf666;font-size:14px;line-height:1.45}
.demobar b{display:block;font-size:15px}
</style>
"""
DEMO_JS = """<script>document.documentElement.classList.add('demo');addEventListener('DOMContentLoaded',()=>{const i=document.getElementById('info');if(i)i.insertAdjacentHTML('beforebegin','<div class="demobar"><b>🔒 Tryb podglądu</b>Widzisz mecze i układ aplikacji. Analizy, typy i kupony są zakryte. Pełny dostęp po wpisaniu pełnego kodu.</div>')});</script>
"""

if __name__ == '__main__':
    main()
