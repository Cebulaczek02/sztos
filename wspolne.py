"""Sztos: klon kuponów dnia z trybu Claude do trybu Ja w dniach z WSPD (wyjątek na polecenie właściciela, 30.12.2026).

  python3 -I wspolne.py ../index.html      (sam uruchamia go też wlasne.py po ułożeniu kuponów)

Dni i sporty są w stałej WSPD w aplikacji. Analizy i kupony meczu z tych dni tryb Ja bierze sam z WLA (funkcja tryb), a zwykłe kody
dokłada make_client.py. Tu kopiowane są typy kuponów dnia do /*BET*/, ze stawką liczoną z balansu Ja. Kuponu, w którym choć jeden mecz
(stary albo nowy) już się zaczął, skrypt nie rusza. Gdy Claude nie ma kuponu, w trybie Ja zostaje dotychczasowy.
Żeby wyjątek wyłączyć: WSPD={"f":[],"b":[]}.
"""
import importlib.util, json, os, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

PL = ZoneInfo('Europe/Warsaw')
RX = re.compile(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', re.S)


def tas():
    sp = importlib.util.spec_from_file_location('tas', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasiemki.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def dane(s, n): return json.JSONDecoder().raw_decode(s[s.index(n) + len(n):])[0]


def main(p):
    s = open(p, encoding='utf-8').read(); D = dane(s, 'const WSPD='); now = datetime.now(PL); m = RX.search(s); B = json.loads(m[1])
    start = lambda b: min(datetime.fromisoformat(l[1] + 'T' + l[2]).replace(tzinfo=PL) for l in b['L'])
    ja = {(b['sp'], b['d'], b['k']): b for b in B if b['typ'] == 'd'}; Z = []
    for w in dane(s, 'const WLA=')['B']:
        q = (w['sp'], w['d'], w['k']); b = ja.get(q)
        if w['typ'] != 'd' or w['d'] not in D[w['sp']] or b and b['L'] == w['L'] or start(w) <= now or b and start(b) <= now: continue
        Z.append((q, b, w))
    if not Z: print('Wspólne dni: bez zmian'); return
    for q, b, w in Z:
        if b: B.remove(b)
    zap = lambda: s[:m.start()] + '/*BET*/const BETS=%s;/*BETEND*/' % json.dumps(B, ensure_ascii=False, separators=(',', ':')) + s[m.end():]
    st = tas().run_js(zap(), now, ";{const S=bal();print('@@'+JSON.stringify({st:%s.map(w=>S.stake(betL(w),w.k)),free:S.B-S.play}))}" % json.dumps([w for _, _, w in Z]))
    if sum(st['st']) > st['free']: sys.exit('Wspólne dni: za mało wolnych środków w trybie Ja')
    for (q, b, w), k in zip(Z, st['st']):
        B.append({**{x: w[x] for x in ('id', 'typ', 'sp', 'd', 'k')}, 'st': k, 'mp': w['mp'], 'L': w['L'], 'kiedy': now.strftime('%d.%m, %H:%M'), 'kl': 1}); o = 1
        for l in w['L']: o *= l[7]
        print('KLON Claude → Ja: %s, kurs %.2f, stawka %s zł (było: %s)' % (w['id'], o, k, '%d typów za %s zł' % (len(b['L']), b['st']) if b else 'brak'))
    open(p, 'w', encoding='utf-8').write(zap())


if __name__ == '__main__': main(sys.argv[1])
