#!/usr/bin/env python3
"""Sztos: wersja dla klienta. Wszystkie analizy, kupony i tasiemki, bez wirtualnego balansu i stawek.

Uzycie: python3 -I make_client.py app.html klient.html 2026-12-27
Zamiast dnia mozna podac dokladna chwile, np. 2026-12-24T03:30 (kod na 24 godziny).
Dostep konczy sie po podanym dniu (czas polski): aplikacja sie blokuje, a build.py przestaje dolaczac te wersje.
"""
import json, re, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def main():
    src, dst, do = sys.argv[1:4]
    end = datetime.fromisoformat(do).replace(tzinfo=ZoneInfo('Europe/Warsaw'))
    d = '%d.%02d' % (end.day, end.month)
    if 'T' in do:
        d += end.strftime(', %H:%M')
    else:
        end += timedelta(days=1)
    ms = int(end.timestamp() * 1000)
    s = open(src, encoding='utf-8').read()
    s, n = re.subn(r'/\*ADM\*/.*?/\*ADMEND\*/', '', s, flags=re.S)

    # kupony dnia zostaja te same co w pelnej wersji, ale bez stawek, dat postawienia i tasiemek
    def bets(m):
        b = [{k: x[k] for k in ('typ', 'sp', 'd', 'k', 'mp', 'L')} for x in json.loads(m.group(1)) if x['typ'] == 'd']
        return '/*BET*/const BETS=%s;/*BETEND*/' % json.dumps(b, ensure_ascii=False, separators=(',', ':'))
    s, nb = re.subn(r'/\*BET\*/const BETS=(\[.*?\]);/\*BETEND\*/', bets, s, flags=re.S)
    lock = ("<script>\n{const KON=%d;if(Date.now()>=KON){document.body.innerHTML='<main style=\"display:block;max-width:420px;margin:20vh auto;padding:24px;text-align:center\">"
            "<h1 style=\"font-size:26px;margin-bottom:10px\">Dostęp wygasł</h1><p>Ten kod działał do %s.</p></main>';throw new Error('Dostęp wygasł')}"
            "setInterval(()=>{if(Date.now()>=KON)location.reload()},30000);\n") % (ms, d if 'T' in do else d + ' włącznie')
    s, nl = re.subn(r'<script>\s*\{', lambda m: lock, s, count=1)
    a = "'Kursy i terminarz z '+UPD"
    nu = s.count(a)
    s = s.replace(a, a + "+' · dostęp do %s'" % d)
    bad = [w for w in ('Mój balans', 'BAL0', 'balbtn', 'STK=', '"st":', '"typ":"t"', 'saldo.py', 'betR') if w in s]
    if (n, nb, nl, nu) != (3, 1, 1, 1) or bad:
        sys.exit('Blad wersji klienta: %s %s' % ((n, nb, nl, nu), bad))
    open(dst, 'w', encoding='utf-8').write(s)
    print('OK: %s (dostep do %s)' % (dst, d))


if __name__ == '__main__':
    main()
