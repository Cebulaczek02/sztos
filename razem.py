#!/usr/bin/env python3
"""Sztos: ile razem warte są typy z JEDNEGO meczu (Bet Builder). Liczy je na rozegranych meczach z podobnymi kursami, a nie przez mnożenie.

  python3 -I razem.py <kurs 1> <kurs X> <kurs 2> <kurs ponad 2,5> <kurs poniżej 2,5> <kurs kuponu> "typ" "typ" ...

Typy: 1, X, 2, 1X, X2, 12, "gole >1.5", "gole <3.5", "gole1 >0.5", "gole2 <1.5", "rozne >8.5", "rozne1 <4.5", "rozne2 <6.5", "celne1 <3.5", "celne2 <5.5", "celne >7.5", "kartki >3.5", "kartki1 >1.5", "obie", "nie obie" (1 = gospodarze, 2 = goście).

Wniosek z 29.12.2026: kupon z 5 typów z Hull – Leeds za 5,00 siada naprawdę ok. 1 na 10 (uczciwy kurs ok. 10), a z 4 typów z Casa Pia za 4,50 ok. 1 na 7. Dlatego przed dodaniem Bet Buildera na Superbecie zawsze to policz, podaj uczciwy kurs i bierz najwyżej 2-3 typy z jednego meczu.
"""
import csv, glob, os, re, sys

FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kursy', 'fd', 'mmz4281_*_*.csv')


def kurs(r, *k):
    for x in k:
        try: v = float(r.get(x) or 0)
        except ValueError: continue
        if 1 < v < 40: return v


def mecze():
    out = []
    for p in sorted(glob.glob(FD)):
        for r in csv.DictReader(open(p, encoding='utf-8-sig', errors='replace')):
            o = [kurs(r, 'Avg' + x, 'B365' + x) for x in 'HDA']; g = [kurs(r, 'Avg' + x, 'B365' + x) for x in ('>2.5', '<2.5')]
            if not all(o) or not all(g): continue
            try: q = {n: (int(float(r[a])) + z(r, a2), int(float(r[b])) + z(r, b2)) for n, a, b, a2, b2 in (('gole', 'FTHG', 'FTAG', '', ''), ('rozne', 'HC', 'AC', '', ''), ('celne', 'HST', 'AST', '', ''), ('kartki', 'HY', 'AY', 'HR', 'AR'))}
            except (KeyError, ValueError, TypeError): continue
            t = sum(1 / x for x in o); out.append((1 / o[0] / t, 1 / o[2] / t, g[1] / sum(g), q))
    return out


z = lambda r, k: int(float(r[k])) if k else 0


def typ(t):
    t = t.strip().lower().replace(',', '.')
    W = {'1': lambda h, a: h > a, 'x': lambda h, a: h == a, '2': lambda h, a: h < a, '1x': lambda h, a: h >= a, 'x2': lambda h, a: h <= a, '12': lambda h, a: h != a, 'obie': lambda h, a: h > 0 and a > 0, 'nie obie': lambda h, a: not (h and a)}
    if t in W: return lambda q: W[t](*q['gole'])
    m = re.match(r'(gole|rozne|celne|kartki)([12]?) ?([<>]) ?([\d.]+)$', t)
    if not m: sys.exit('Nie znam typu: ' + t)
    x = float(m[4]); w = (lambda v: sum(v)) if not m[2] else (lambda v: v[int(m[2]) - 1])
    return lambda q: (w(q[m[1]]) > x) == (m[3] == '>')


def main():
    h, d, a, o, u, k = (float(x.replace(',', '.')) for x in sys.argv[1:7]); T = [(t, typ(t)) for t in sys.argv[7:]]; s = 1 / h + 1 / d + 1 / a; c = (1 / h / s, 1 / a / s, u / (o + u)); M = mecze()
    for r in (.05, .06, .07, .09):
        V = [q for *w, q in M if all(abs(x - y) < r for x, y in zip(w, c))]
        if len(V) >= 200: break
    il = 1
    for t, f in T: p = sum(map(f, V)) / len(V); il *= p; print('  %-16s %3.0f%%' % (t, 100 * p))
    p = sum(all(f(q) for _, f in T) for q in V) / len(V)
    print('Podobnych meczów %d. Razem siada %.0f na 100 (z mnożenia %.0f). Uczciwy kurs ok. %s, bukmacher daje %.2f.' % (len(V), 100 * p, 100 * il, '%.2f' % (1 / p) if p else 'brak', k))
    print('Ze 100 zł wraca średnio %.0f zł, po podatku %.0f zł. %s' % (100 * p * k, 88 * p * k, 'SŁABO PŁATNE: powiedz to i nie polecaj.' if p * k < .85 else 'Cena normalna jak na bukmachera.' if p * k < 1 else 'Cena dobra, sprawdź jeszcze raz dane.') + (' Za dużo typów z jednego meczu (najwyżej 3).' if len(T) > 3 else ''))


if __name__ == '__main__': main()
