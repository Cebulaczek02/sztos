#!/usr/bin/env python3
"""Tryb OFF: co o kontuzjach pisze Sports Mole przed meczami z kuponów. Uruchom po `wlasne.py --proba`:
    python3 -I kontuzje.py
Wypisuje akapit „Team News” każdego meczu z ../kursy/kandydaci.json. Przeczytaj go i wpisz do ../kursy/kontuzje-off.json:
    "RRRR-MM-DD|gosp.|gość": {"h": [nie zagra], "a": [...], "hq": [niepewni], "aq": [...], "odrzuc": ["dokładna treść typu", ...], "kiedy": "28.12"}
Odrzucaj tylko typ na celne, gole albo wynik i tylko wtedy, gdy braki działają przeciwko niemu (test na 2015 meczach: na rożne składy nie wpływają)."""
import html, json, os, re, time, urllib.request
T = os.path.dirname(os.path.abspath(__file__)); K = os.path.join(T, '..', 'kursy'); B = 'https://www.sportsmole.co.uk'
g = lambda u: urllib.request.urlopen(urllib.request.Request(B + u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode('utf-8', 'replace')
INNE = {'Queens Park Rangers': 'qpr', 'Milton Keynes Dons': 'mk dons', 'Sporting Lizbona': 'sporting lisbon', 'Manchester United': 'man utd', 'Manchester City': 'man city', 'Sheffield United': 'sheff utd', 'Sheffield Wednesday': 'sheff weds', 'Tottenham': 'spurs', 'Nottingham Forest': 'nottm forest', 'Dundee United': 'dundee utd', 'Wolverhampton': 'wolves', 'CD Nacional': 'nacional'}
slowa = lambda x: {w for w in re.findall(r'[a-z]+', INNE.get(x, x).lower()) if w not in ('fc', 'city', 'town', 'united', 'cd', 'st', 'wanderers', 'albion', 'athletic')} or set(re.findall(r'[a-z]+', x.lower()))


def main():
    L = sorted(set(re.findall(r'href="(/[^"]*/preview/[^"]*_\d+\.html)"', g('/football/preview/'))))
    try: znane = json.load(open(os.path.join(K, 'kontuzje-off.json'), encoding='utf-8'))
    except OSError: znane = {}
    for k, typy in json.load(open(os.path.join(K, 'kandydaci.json'), encoding='utf-8')).items():
        d, h, a = k.split('|'); n = lambda u: re.sub(r'-prediction.*', '', u.split('/')[-1]).split('-vs-')
        u = next((u for u in L if '-vs-' in u and slowa(h) & set(n(u)[0].split('-')) and slowa(a) & set(n(u)[1].split('-'))), None)
        print('\n##', k, '(już wpisane)' if k in znane else '', '| typy:', '; '.join(typy))
        if not u: print('  brak zapowiedzi, sprawdź ręcznie'); continue
        time.sleep(1); t = re.sub(r'<(script|style).*?</\1>', '', g(u), flags=re.S); i = t.find('<h2>Team News</h2>')
        x = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t[i:]))) if i >= 0 else ''; print(' ', x.split('possible starting lineup')[0][:1500] or 'brak akapitu o składach', '\n ', B + u)


if __name__ == '__main__': main()
