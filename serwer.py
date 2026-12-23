#!/usr/bin/env python3
"""Sztos: obsługa serwera kodów (serwer/worker.js na Cloudflare).

Użycie z folderu repozytorium:
  python3 -I serwer.py klucz                    tworzy ../serwer-klucz.txt (klucz ADMIN; NIGDY w repozytorium ani na czacie)
  python3 -I serwer.py wyslij ../index.html     wysyła na serwer aktualną aplikację (przy każdej aktualizacji)
  python3 -I serwer.py kod DNI [RRRR-MM-DD]     nadaje kod bez płatności (bez daty: od razu)
  python3 -I serwer.py lista | odblokuj KOD | wylacz KOD
Adres serwera: pole "serwer" w oferta.json.
"""
import hashlib, importlib.util, json, os, re, secrets, sys, urllib.request
G = os.path.dirname(os.path.abspath(__file__))
KLUCZ = os.path.join(os.path.dirname(G), 'serwer-klucz.txt')
Z = '\x00'


def modul(n):
    sp = importlib.util.spec_from_file_location(n, G + '/' + n + '.py')
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def przygotuj(plik):
    """Aplikacja klienta rozłożona na szablon i listy meczów, żeby serwer mógł wyciąć dowolny pakiet."""
    mk = modul('make_client')
    s = open(plik, encoding='utf-8').read()
    assert Z not in s
    klient = mk.klient(s)
    segs, first = mk.rozloz(klient)
    m = {'first': {k: int(v) for k, v in first.items()}}
    dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
    s = klient
    for sp, a, b, items in reversed(segs):
        n = 'M' if sp == 'f' else 'BK'
        m[n] = [{'sp': sp, 'd': k[0], 'g': k[1], 't': int(mk.kick(*k)), 'x': x} if k else {'x': x} for k, x in items]
        s = s[:a] + Z + n + Z + s[b:]
    for name, f in (('TX', lambda x: {'d': x[1], 't': int(mk.kick(x[1], x[2]))}),
                    ('TASH', lambda T: {'t': [int(min(mk.kick(l[1], l[2]) for l in L)) for L in T['t'].values()]}),
                    ('BETS', lambda b: {'sp': b['sp'], 'd': b['d']})):
        a = s.index(name + '=[') + len(name) + 1
        v, n = json.JSONDecoder().raw_decode(s[a:])
        m[name] = [{**f(x), 'x': dump(x)} for x in v]
        s = s[:a] + Z + name + Z + s[a + n:]
    s = mk.add_window(s, Z + 'KW' + Z, first, Z + 'CUT' + Z)
    s = mk.add_locked(s, klient, None, Z + 'DNI' + Z)
    cz = s.split(Z)
    assert sorted(cz[1::2]) == sorted(['M', 'BK', 'TX', 'TASH', 'BETS', 'KW', 'CUT', 'DNI']), cz[1::2]
    return cz, m


def paczki(cz, m, ile=250000):
    """Kawałki do bazy: 0 = spis i listy, dalej długie stałe teksty (limit wiersza D1 to 2 MB)."""
    duze, szablon = [], []
    for i, x in enumerate(cz):
        if i % 2 or len(x) < 2000:
            szablon.append(x)
            continue
        nr = []
        for j in range(0, len(x), ile):
            nr.append(len(duze))
            duze.append(x[j:j + ile])
        szablon.append(nr)
    return [json.dumps({'szablon': szablon, **m}, ensure_ascii=False, separators=(',', ':'))] + duze


def post(co, dane):
    adres = json.load(open(G + '/oferta.json', encoding='utf-8'))['serwer'].rstrip('/')
    if not re.fullmatch(r'https://[a-z0-9.-]+', adres):
        sys.exit('Wpisz adres serwera w oferta.json')
    r = urllib.request.Request(adres + '/admin/' + co, json.dumps(dane).encode(), {
        'Content-Type': 'application/json', 'User-Agent': 'sztos-serwer', 'Authorization': 'Bearer ' + open(KLUCZ).read().strip()})
    try:
        with urllib.request.urlopen(r, timeout=30) as o:
            return json.load(o)
    except urllib.error.HTTPError as e:
        sys.exit('Serwer odmówił (%s): %s' % (e.code, e.read().decode()[:300]))


def main():
    a = sys.argv[1:]
    if a == ['klucz']:
        if os.path.exists(KLUCZ):
            sys.exit('Klucz już jest w serwer-klucz.txt, nie zmieniam go.')
        with os.fdopen(os.open(KLUCZ, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as f:
            f.write(secrets.token_hex(32) + '\n')
        print('OK: klucz zapisany w serwer-klucz.txt')
    elif len(a) == 2 and a[0] == 'wyslij':
        p = paczki(*przygotuj(a[1]))
        w = hashlib.sha256('\n'.join(p).encode()).hexdigest()[:16]
        for i, x in enumerate(p):
            post('dane', {'wersja': w, 'nr': i, 'tresc': x})
        post('wersja', {'wersja': w, 'ile': len(p)})
        print('OK: serwer ma nową wersję', w)
    elif a and a[0] == 'kod' and len(a) in (2, 3):
        print(post('kod', {'dni': int(a[1]), 'start': a[2] if len(a) == 3 else 'od razu'}))
    elif a == ['lista']:
        for x in post('lista', {}):
            print(x)
    elif len(a) == 2 and a[0] in ('odblokuj', 'wylacz'):
        print(post(a[0], {'kod': a[1]}))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
