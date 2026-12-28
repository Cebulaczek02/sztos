#!/usr/bin/env python3
"""Sztos: ile punktów kosztuje NBA brak zawodnika. Nic nie zmienia w aplikacji, tylko wypisuje.

  python3 -I braki.py            # mecze NBA z najbliższych 36 godzin

Dla każdego nieobecnego (ESPN: Out) i niepewnego liczy jego średnie punkty na mecz drużyny z ostatnich 10 meczów. Kto dawno nie gra, ma mało, bo siła drużyny już to uwzględnia.
Wynik testu na 3842 meczach z lat 2023-2026 (28.12.2026): brak zawodnika rzucającego 20 pkt to dla drużyny ok. 2,5 pkt gorszy wynik.
 - nasz własny model z brakami mylił się mniej (błąd szansy 0,595 zamiast 0,605), ale kurs tuż przed meczem i tak był lepszy (0,580);
 - do kursu tuż przed meczem braki nic nie dodają, do linii otwarcia dodają trochę (błąd 13,98 zamiast 14,07 pkt), a linia szła potem w przewidywaną stronę w 468 z 594 meczów z ważnymi brakami.
 - test znał prawdziwe nieobecności, więc na żywo zysk będzie mniejszy.
Wniosek: szans nie poprawiamy z góry. Patrzymy na NOWE wiadomości (oznaczone NOWE = nie było ich przy poprzednim uruchomieniu): jeśli kurs jeszcze na nie nie zareagował, to jest okazja. Oficjalny raport PDF ma pierwszeństwo.
"""
import importlib.util, json, os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); PLIK = os.path.join(HERE, '..', 'kursy', 'kontuzje.json'); PL = ZoneInfo('Europe/Warsaw'); WAGA = .128
sp = importlib.util.spec_from_file_location('sklady', os.path.join(HERE, 'sklady.py')); sk = importlib.util.module_from_spec(sp); sp.loader.exec_module(sk)
B = 'basketball/nba/'


def box(i):
    o = {}
    for t in sk.get(B + 'summary?event=' + i).get('boxscore', {}).get('players', []):
        n = t['statistics'][0]['names']; o[t['team']['displayName']] = {a['athlete']['displayName']: float(dict(zip(n, a.get('stats') or [])).get('PTS') or 0) for a in t['statistics'][0]['athletes'] if a.get('stats')}
    return o


def main(zapis=True):
    """Zwraca {(gospodarz, gość): [(strata pewna, strata niepewnych, [nazwiska]) obu drużyn]}"""
    wyn = {}
    now = datetime.now(PL); czas = lambda e: datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(PL)
    with ThreadPoolExecutor(8) as ex: E = {e['id']: e for l in ex.map(lambda x: sk.get(B + 'scoreboard?limit=100&dates=' + (now + timedelta(days=x)).strftime('%Y%m%d'))['events'], range(-28, 3)) for e in l}
    dr = lambda e: [next(c['team']['displayName'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == w) for w in ('home', 'away')]
    W = sorted((e for e in E.values() if timedelta(0) < czas(e) - now < timedelta(hours=36)), key=czas)
    if not W: print('NBA: brak meczów w ciągu 36 godzin.'); return wyn
    P = {t: sorted((e for e in E.values() if t in dr(e) and e['status']['type'].get('completed') and (e.get('season') or {}).get('type') != 1), key=czas)[-10:] for e in W for t in dr(e)}
    ids = sorted({e['id'] for l in P.values() for e in l})
    with ThreadPoolExecutor(8) as ex: X = dict(zip(ids, ex.map(box, ids)))
    st = json.load(open(PLIK, encoding='utf-8')) if os.path.exists(PLIK) else None; nowe = dict(st or {})
    I = {t['displayName']: [(z['athlete']['displayName'], z['status']) for z in t['injuries']] for t in sk.get(B + 'injuries')['injuries']}
    for e in W:
        R = []; print('\n🏀 %s %s – %s' % (czas(e).strftime('%d.%m %H:%M'), *dr(e)))
        for t in dr(e):
            pt = defaultdict(float)
            for g in P[t]:
                for z, p in X[g['id']].get(t, {}).items(): pt[z] += p / len(P[t])
            L = [(pt.get(z, 0), z, s) for z, s in I.get(t, [])]; pun = lambda s: WAGA * sum(p for p, _, x in L if (x == 'Out') == s)
            op = ['%s%s (%s, %.0f pkt)' % ('NOWE ' if st is not None and st.get(t + '|' + z) != s else '', z, 'nie gra' if s == 'Out' else 'niepewny', p) for p, z, s in sorted(L, reverse=True) if p >= 4]
            print('  %s: %s → strata ok. %.1f pkt%s' % (t, ', '.join(op) or 'bez ważnych braków', pun(True), ', a bez niepewnych dodatkowo %.1f' % pun(False) if pun(False) >= .5 else '')); R.append(pun(True)); wyn.setdefault(tuple(dr(e)), []).append((pun(True), pun(False), [z for p, z, s in sorted(L, reverse=True) if s == 'Out' and p >= 8]))
            for k in [k for k in nowe if k.startswith(t + '|')]: del nowe[k]
            nowe.update({t + '|' + z: s for _, z, s in L})
        print('  Razem braki przesuwają mecz o %.1f pkt na korzyść: %s' % (abs(R[1] - R[0]), dr(e)[0 if R[1] > R[0] else 1]))
    if not zapis: return wyn
    os.makedirs(os.path.dirname(PLIK), exist_ok=True); json.dump(nowe, open(PLIK, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


if __name__ == '__main__': main()
