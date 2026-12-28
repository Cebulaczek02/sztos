#!/usr/bin/env python3
"""Sztos: prognoza pogody na stadionie w czasie meczu (Open-Meteo, bez klucza). Używa go pilka.py.

Sprawdzone 28.12.2026 na 12 872 meczach pięciu lig z lat 2019-2026 (pogoda dobowa z NASA POWER):
- silny wiatr (średnio w ciągu doby od 8 m/s, czyli 29 km/h; 872 mecze): padało 2,68 gola zamiast 2,85 z kursów, a ponad 2,5 gola było w 49,5% meczów zamiast 53,5%
  (mniej w 7 z 8 sezonów i we wszystkich 5 ligach, ok. 3 odchylenia). Z ok. 30 porównań jedno takie może wyjść przypadkiem, dlatego szans nie zmieniamy, a „poniżej 2,5 gola” sprawdza nasze.py;
- deszcz od 10 mm: gole bez różnicy, kartek ok. 4% więcej (2 odchylenia, niepewne);
- mróz i upał: kartek ok. 5% mniej, poza tym nic pewnego. Rożne i celne strzały: pogoda nie poprawiała prognoz.
"""
import json, time, urllib.request
from datetime import date

WIATR = 29  # km/h, średnia z doby
DACH = {'Schalke 04', 'Fortuna Dusseldorf', 'Ein Frankfurt', 'Lille'}
_T = (
     "Arsenal 51.56 -.11|Aston Villa 52.51 -1.88|Bournemouth 50.74 -1.84|Brentford 51.49 -.29|Brighton 50.86 -.08|Burnley 53.79 -2.23|Chelsea 51.48 -.19|Coventry 52.45 -1.5|Crystal Palace 51.4 -.09|"
     "Everton 53.43 -2.98|Fulham 51.47 -.22|Hull 53.75 -.37|Ipswich 52.05 1.14|Leeds 53.78 -1.57|Leicester 52.62 -1.14|Liverpool 53.43 -2.96|Luton 51.88 -.43|Man City 53.48 -2.2|"
     "Man United 53.46 -2.29|Newcastle 54.98 -1.62|Norwich 52.62 1.31|Nott'm Forest 52.94 -1.13|Sheffield United 53.37 -1.47|Southampton 50.91 -1.39|Sunderland 54.91 -1.39|Tottenham 51.6 -.07|Watford 51.65 -.4|"
     "West Brom 52.51 -1.96|West Ham 51.54 -.02|Wolves 52.59 -2.13|Alaves 42.84 -2.69|Almeria 36.84 -2.44|Ath Bilbao 43.26 -2.95|Ath Madrid 40.44 -3.6|Barcelona 41.38 2.12|Betis 37.36 -5.98|"
     "Cadiz 36.5 -6.27|Celta 42.21 -8.74|Eibar 43.18 -2.48|Elche 38.27 -.66|Espanol 41.35 2.08|Getafe 40.33 -3.71|Girona 41.96 2.83|Granada 37.15 -3.6|Huesca 42.13 -.42|"
     "La Coruna 43.37 -8.42|Las Palmas 28.1 -15.46|Leganes 40.34 -3.76|Levante 39.49 -.36|Malaga 36.73 -4.43|Mallorca 39.59 2.63|Osasuna 42.8 -1.64|Oviedo 43.36 -5.87|Real Madrid 40.45 -3.69|"
     "Santander 43.48 -3.79|Sevilla 37.38 -5.97|Sociedad 43.3 -1.97|Valencia 39.47 -.36|Valladolid 41.64 -4.76|Vallecano 40.39 -3.66|Villarreal 39.94 -.1|Atalanta 45.71 9.68|Benevento 41.12 14.78|"
     "Bologna 44.49 11.31|Brescia 45.57 10.24|Cagliari 39.2 9.14|Como 45.81 9.07|Cremonese 45.14 10.03|Crotone 39.08 17.12|Empoli 43.73 10.95|Fiorentina 43.78 11.28|Frosinone 41.64 13.32|"
     "Genoa 44.42 8.95|Inter 45.48 9.12|Juventus 45.11 7.64|Lazio 41.93 12.45|Lecce 40.37 18.21|Milan 45.48 9.12|Monza 45.58 9.31|Napoli 40.83 14.19|Parma 44.79 10.34|"
     "Pisa 43.73 10.4|Roma 41.93 12.45|Salernitana 40.65 14.82|Sampdoria 44.42 8.95|Sassuolo 44.71 10.65|Spal 44.84 11.61|Spezia 44.1 9.81|Torino 45.04 7.65|Udinese 46.08 13.2|"
     "Venezia 45.43 12.36|Verona 45.44 10.97|Augsburg 48.32 10.89|Bayern Munich 48.22 11.62|Bielefeld 52.03 8.52|Bochum 51.49 7.24|Darmstadt 49.86 8.67|Dortmund 51.49 7.45|Ein Frankfurt 50.07 8.65|"
     "Elversberg 49.32 7.12|FC Koln 50.93 6.87|Fortuna Dusseldorf 51.26 6.73|Freiburg 48.02 7.83|Greuther Furth 49.49 11|Hamburg 53.59 9.9|Heidenheim 48.67 10.14|Hertha 52.51 13.24|Hoffenheim 49.24 8.89|"
     "Holstein Kiel 54.35 10.12|Leverkusen 51.04 7|M'gladbach 51.17 6.39|Mainz 49.98 8.22|Paderborn 51.73 8.71|RB Leipzig 51.35 12.35|Schalke 04 51.55 7.07|St Pauli 53.55 9.97|Stuttgart 48.79 9.23|"
     "Union Berlin 52.46 13.57|Werder Bremen 53.07 8.84|Wolfsburg 52.43 10.8|Ajaccio 41.93 8.78|Amiens 49.89 2.26|Angers 47.46 -.53|Auxerre 47.79 3.59|Bordeaux 44.9 -.56|Brest 48.4 -4.46|"
     "Clermont 45.82 3.12|Dijon 47.32 5.07|Le Havre 49.5 .17|Le Mans 47.96 .22|Lens 50.43 2.81|Lille 50.61 3.13|Lorient 47.75 -3.37|Lyon 45.77 4.98|Marseille 43.27 5.4|"
     "Metz 49.11 6.16|Monaco 43.73 7.42|Montpellier 43.62 3.81|Nantes 47.26 -1.52|Nice 43.7 7.19|Nimes 43.82 4.36|Paris FC 48.84 2.25|Paris SG 48.84 2.25|Reims 49.25 4.02|"
     "Rennes 48.11 -1.71|St Etienne 45.46 4.39|Strasbourg 48.56 7.75|Toulouse 43.58 1.43|Troyes 48.31 4.1")
MIEJSCA = {n: (float(a), float(b)) for n, a, b in (x.rsplit(' ', 2) for x in _T.split('|'))}


def pogoda(druzyna, d, t):
    """{t: stopnie, r: deszcz w mm przez 2 h meczu, w: wiatr w meczu km/h, g: porywy, d: średni wiatr z doby} albo None"""
    if druzyna not in MIEJSCA or druzyna in DACH or not 0 <= (date.fromisoformat(d) - date.today()).days <= 7: return None
    for proba in (1, 2, 3):
      try:
        h = json.load(urllib.request.urlopen('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=temperature_2m,precipitation,wind_speed_10m,wind_gusts_10m&start_date=%s&end_date=%s&timezone=Europe%%2FWarsaw' % (*MIEJSCA[druzyna], d, d), timeout=15))['hourly']
        i = int(t[:2]); k = slice(i, i + 2)
        return {'t': round(h['temperature_2m'][i]), 'r': round(sum(h['precipitation'][k]), 1), 'w': round(max(h['wind_speed_10m'][k])), 'g': round(max(h['wind_gusts_10m'][k])), 'd': round(sum(h['wind_speed_10m']) / len(h['wind_speed_10m']))}
      except (OSError, ValueError, KeyError, IndexError, TypeError): time.sleep(proba)
    return None
