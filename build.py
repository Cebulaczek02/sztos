#!/usr/bin/env python3
"""Sztos: szyfrowanie aplikacji PIN-em (tylko biblioteka standardowa Pythona).

Uzycie (PIN podawany w zmiennej srodowiskowej SZTOS_PIN, nigdy w plikach repozytorium):
  SZTOS_PIN=....... python3 build.py encrypt app.html index.html
  SZTOS_PIN=....... python3 build.py decrypt index.html app.html

Plik app.html to odszyfrowana aplikacja. NIE wolno go commitowac: repozytorium jest publiczne.
Szyfr: PBKDF2-SHA256 (600 000 iteracji) -> klucz; strumien HMAC-SHA256 w trybie licznika;
uwierzytelnienie HMAC-SHA256 (Encrypt-then-MAC); tresc kompresowana zlib przed szyfrowaniem.
"""
import base64, hashlib, hmac, json, os, re, sys, zlib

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


def encrypt(pt, pin):
    salt = os.urandom(16)
    ek, mk = keys(pin, salt)
    z = zlib.compress(pt, 9)
    ct = xor(z, stream(ek, len(z)))
    tag = hmac.new(mk, salt + ct, hashlib.sha256).digest()
    return {'v': 1, 'it': ITER, 's': base64.b64encode(salt).decode(), 'c': base64.b64encode(ct).decode(), 't': base64.b64encode(tag).decode()}


def decrypt(p, pin):
    salt, ct, tag = (base64.b64decode(p[k]) for k in ('s', 'c', 't'))
    ek, mk = keys(pin, salt)
    if not hmac.compare_digest(hmac.new(mk, salt + ct, hashlib.sha256).digest(), tag):
        sys.exit('Zly PIN albo uszkodzony plik.')
    return zlib.decompress(xor(ct, stream(ek, len(ct))))


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ('encrypt', 'decrypt'):
        sys.exit(__doc__)
    pin = os.environ.get('SZTOS_PIN', '')
    if not re.fullmatch(r'\d{7}', pin):
        sys.exit('Ustaw SZTOS_PIN na 7 cyfr.')
    src, dst = sys.argv[2], sys.argv[3]
    if sys.argv[1] == 'encrypt':
        payload = json.dumps(encrypt(open(src, 'rb').read(), pin))
        gate = open(GATE, encoding='utf-8').read()
        open(dst, 'w', encoding='utf-8').write(gate.replace('__PAYLOAD__', payload))
    else:
        html = open(src, encoding='utf-8').read()
        m = re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)
        open(dst, 'wb').write(decrypt(json.loads(m.group(1)), pin))
    print('OK:', dst)


if __name__ == '__main__':
    main()
