#!/usr/bin/env python3
"""Sztos: szyfrowanie aplikacji PIN-em (tylko biblioteka standardowa Pythona).

Uzycie (PIN-y podawane w zmiennych srodowiskowych, nigdy w plikach repozytorium):
  SZTOS_PIN=...... python3 build.py encrypt app.html index.html
  SZTOS_PIN=...... SZTOS_DEMO_PIN=...... python3 build.py encrypt app.html index.html demo.html
    (drugi PIN otwiera wersje podgladu z make_demo.py)
  ... SZTOS_KLIENT_PIN=...... SZTOS_KLIENT_DO=RRRR-MM-DD python3 build.py encrypt app.html index.html demo.html klient.html
    (trzeci PIN: wersja dla klienta z make_client.py; po dniu SZTOS_KLIENT_DO nie trafia juz do pliku)
  SZTOS_PIN=...... python3 build.py decrypt index.html app.html

Plik app.html to odszyfrowana aplikacja. NIE wolno go commitowac: repozytorium jest publiczne.
Szyfr: PBKDF2-SHA256 (600 000 iteracji) -> klucz; strumien HMAC-SHA256 w trybie licznika;
uwierzytelnienie HMAC-SHA256 (Encrypt-then-MAC); tresc kompresowana zlib przed szyfrowaniem.
"""
import base64, hashlib, hmac, json, os, re, sys, zlib
from datetime import datetime
from zoneinfo import ZoneInfo

ITER = 600000
GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gate.html')


def keys(pin, salt):
    k = hashlib.pbkdf2_hmac('sha256', pin.encode(), salt, ITER, 64)
    return k[:32], k[32:]


def stream(key, n):
    out = bytearray()
    c = 0
    while len(out) < n:
        out += hmac.new(key, c.to_bytes(8, 'big'), hashlib.sha256).digest()
        c += 1
    return bytes(out[:n])


def xor(a, b):
    return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big')


def seal(pt, pin, salt):
    ek, mk = keys(pin, salt)
    z = zlib.compress(pt, 9)
    ct = xor(z, stream(ek, len(z)))
    tag = hmac.new(mk, salt + ct, hashlib.sha256).digest()
    return {'c': base64.b64encode(ct).decode(), 't': base64.b64encode(tag).decode()}


def encrypt(items):
    """items: lista (tresc, pin). Wspolna sol: przegladarka liczy PBKDF2 raz i sprawdza kazdy wpis."""
    salt = os.urandom(16)
    return {'v': 2, 'it': ITER, 's': base64.b64encode(salt).decode(), 'x': [seal(pt, pin, salt) for pt, pin in items]}


def decrypt(p, pin):
    salt = base64.b64decode(p['s'])
    ek, mk = keys(pin, salt)
    for it in p['x']:
        ct, tag = base64.b64decode(it['c']), base64.b64decode(it['t'])
        if hmac.compare_digest(hmac.new(mk, salt + ct, hashlib.sha256).digest(), tag):
            return zlib.decompress(xor(ct, stream(ek, len(ct))))
    sys.exit('Zly PIN albo uszkodzony plik.')


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in ('encrypt', 'decrypt'):
        sys.exit(__doc__)
    pin = os.environ.get('SZTOS_PIN', '')
    if not re.fullmatch(r'\d{6}', pin):
        sys.exit('Ustaw SZTOS_PIN na 6 cyfr.')
    src, dst = sys.argv[2], sys.argv[3]
    if sys.argv[1] == 'encrypt':
        items = [(open(src, 'rb').read(), pin)]
        if len(sys.argv) >= 5:
            dpin = os.environ.get('SZTOS_DEMO_PIN', '')
            if not re.fullmatch(r'\d{6}', dpin) or dpin == pin:
                sys.exit('Ustaw SZTOS_DEMO_PIN na 6 cyfr, inny niz SZTOS_PIN.')
            items.append((open(sys.argv[4], 'rb').read(), dpin))
        if len(sys.argv) >= 6:
            kpin, do = os.environ.get('SZTOS_KLIENT_PIN', ''), os.environ.get('SZTOS_KLIENT_DO', '')
            if not re.fullmatch(r'\d{6}', kpin) or kpin in (pin, dpin):
                sys.exit('Ustaw SZTOS_KLIENT_PIN na 6 cyfr, inny niz pozostale.')
            if not re.fullmatch(r'\d{4}-\d\d-\d\d', do):
                sys.exit('Ustaw SZTOS_KLIENT_DO, np. 2026-12-27.')
            if datetime.now(ZoneInfo('Europe/Warsaw')).strftime('%Y-%m-%d') <= do:
                items.append((open(sys.argv[5], 'rb').read(), kpin))
            else:
                print('Dostep klienta wygasl', do, '- PIN klienta pominiety')
        zajete = {pin} | ({dpin} if len(sys.argv) >= 5 else set()) | ({kpin} if len(sys.argv) >= 6 else set())
        # dodatkowe kody: SZTOS_EXTRA_PIN i SZTOS_EXTRA_DO=RRRR-MM-DDTGG:MM, kolejne pliki: SZTOS_EXTRA2_PIN, SZTOS_EXTRA2_DO itd.
        for i, plik in enumerate(sys.argv[6:], 1):
            n = 'SZTOS_EXTRA' + (str(i) if i > 1 else '')
            xpin, xdo = os.environ.get(n + '_PIN', ''), os.environ.get(n + '_DO', '')
            if not re.fullmatch(r'\d{6}', xpin) or xpin in zajete:
                sys.exit('Ustaw %s_PIN na 6 cyfr, inny niz pozostale.' % n)
            if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d', xdo):
                sys.exit('Ustaw %s_DO, np. 2026-12-24T03:30.' % n)
            zajete.add(xpin)
            if datetime.now(ZoneInfo('Europe/Warsaw')).strftime('%Y-%m-%dT%H:%M') < xdo:
                items.append((open(plik, 'rb').read(), xpin))
            else:
                print('Dodatkowy kod', i, 'wygasl', xdo, '- pominiety')
        payload = json.dumps(encrypt(items))
        gate = open(GATE, encoding='utf-8').read()
        serwer = json.load(open(os.path.join(os.path.dirname(GATE), 'oferta.json'), encoding='utf-8'))['serwer']
        if serwer and not re.fullmatch(r'https://[a-z0-9.-]+', serwer):
            sys.exit('Zly adres serwera w oferta.json')
        open(dst, 'w', encoding='utf-8').write(gate.replace('__SERWER__', serwer).replace('__PAYLOAD__', payload))
    else:
        html = open(src, encoding='utf-8').read()
        m = re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)
        open(dst, 'wb').write(decrypt(json.loads(m.group(1)), pin))
    print('OK:', dst)


if __name__ == '__main__':
    main()
