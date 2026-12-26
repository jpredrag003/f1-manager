# F1 Management Simulator

**F1 Management Simulator** (verzija `2.2.0`) je modularna Python aplikacija za simulaciju i upravljanje operacijama Formula 1 tima, dostupna kao Flask veb-aplikacija sa REST API-jem i interaktivnim dashboard-om, kao i kao interaktivni konzolni (`CLI`) simulator. Sistem obuhvata upravljanje postavom vozača, konfiguraciju bolida, odabir režima rada motora, proračun goriva visoke preciznosti (`Decimal`), simulaciju degradacije guma, praćenje vremenskih uslova uživo preko Open-Meteo servisa i simulaciju trke uz povlačenje istorijskih rekorda staza iz Jolpica-F1 (Ergast) API-ja ili lokalne CSV baze.

## Ključne funkcionalnosti

- **Dva režima rada:** Veb-aplikacija (`app.py`) sa pet sekcija (*Dashboard*, *Car Setup*, *Drivers*, *Race Strategy*, *Weather*) i CLI simulator (`interface.py`) sa menijem od 12 operacija i opcijom izlaza (`0`).
- **Upravljanje timom i bolidom:** Validirana i nepromenljiva (`frozen=True`, `slots=True`) konfiguracija bolida (motor, šasija, gume) i upravljanje postavom od 3 do 5 jedinstvenih vozača (poređenje bez obzira na velika i mala slova).
- **Inženjering i strategija:** Proračun goriva sa sigurnosnom rezervom (40 cifara `Decimal` preciznosti), simulacija kumulativnog trošenja guma za 5 smeša (`soft`, `medium`, `hard`, `intermediate`, `wet`), simulacija pit-stopa i linearne degradacije, kao i tri režima rada motora (`race`, `qualy`, `eco`).
- **Vremenski uslovi uživo:** Integracija sa Open-Meteo Geocoding i Forecast API-jem bez API ključa, sa ugrađenim koordinatama za F1 staze i *thread-safe* keširanjem u trajanju od 10 minuta (`600 s`).
- **Istorijski rekordi i simulacija trke:** Pretraga istorijskih najbržih krugova preko Jolpica-F1 API-ja (`https://api.jolpi.ca/ergast/f1`) uz automatski *fallback* na lokalni `records.csv`, kao i dodatni modul za parsiranje infoboksa sa Vikipedije (`modules/wikipedia.py`). Rezultati simulacije upisuju se atomično u `results.txt`.
- **Bezbednost i rukovanje greškama:** Konfigurabilni CORS, zaštitna HTTP zaglavlja (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy`), ograničenje veličine zahteva na 1 MB, `HttpOnly` i `SameSite=Lax` kolačići sesije i centralizovani JSON rukovaoci greškama (`400`, `404`, `405`, `413`, `500`).

## Struktura projekta

| Putanja | Opis |
| :--- | :--- |
| `app.py` | Flask veb-server, REST API rute, upravljanje sesijom, CORS i bezbednosna zaglavlja |
| `interface.py` | Konzolni (CLI) simulator sa menijem (opcije 1–12), logovanjem u `simulator.log` i lokalnim repozitorijumom za vreme |
| `modules/` | Jezgro poslovne logike (17 Python fajlova: 16 modula i `__init__.py`) |
| `templates/index.html` | HTML šablon za veb-interfejs (*F1 Management Simulator*) |
| `static/css/style.css` | Stilovi u tamnoj temi sa responzivnim rasporedom za desktop, tablet i mobilne uređaje |
| `static/js/` | Modularni ES6 JavaScript (`api.js`, `constants.js`, `script.js`, `strategy.js`, `weather.js`) |
| `tests/` | Automatizovani `pytest` testovi (17 test-fajlova: `api_test.py`, `interface_test.py` i 15 test-fajlova za module) |

## Tehnologije i zavisnosti

Projekat je pisan u Python-u (koristi moderne konstrukcije kao što su `from __future__ import annotations`, `X | Y` unije tipova, `dataclass(frozen=True, slots=True)`, `Protocol`, `TypedDict` i `Final`), uz HTML5, CSS3 i Vanilla ES6 module na frontend-u.

| Kategorija | Paketi / Servisi |
| :--- | :--- |
| **Eksterne Python biblioteke** | `flask`, `flask-cors` (pokretanje veb-aplikacije), `pytest` (pokretanje testova) |
| **Standardna Python biblioteka** | `csv`, `dataclasses`, `decimal`, `enum`, `functools`, `html.parser`, `json`, `logging`, `math`, `os`, `pathlib`, `random`, `re`, `tempfile`, `threading`, `time`, `types`, `typing`, `urllib` |
| **Eksterni API servisi** | Open-Meteo API (`geocoding-api.open-meteo.com`, `api.open-meteo.com`), Jolpica-F1 / Ergast API (`api.jolpi.ca/ergast/f1`), Wikipedia MediaWiki API (`en.wikipedia.org/w/api.php`) |

> **Napomena:** U dostupnom kodu nije priložen `requirements.txt` niti `pyproject.toml`, pa tačne verzije eksternih paketa nisu fiksirane u repozitorijumu.

## Instalacija i pokretanje

1. Klonirajte repozitorijum i uđite u direktorijum projekta:

   ```bash
   git clone <url-vaseg-repozitorijuma>
   cd <ime-direktorijuma>
   ```

2. Kreirajte i aktivirajte virtuelno okruženje:

   ```bash
   python -m venv .venv
   # Linux / macOS:
   source .venv/bin/activate
   # Windows (PowerShell):
   .venv\Scripts\Activate.ps1
   ```

3. Instalirajte neophodne pakete:

   ```bash
   pip install flask flask-cors pytest
   ```

4. Pokrenite veb-aplikaciju:

   ```bash
   python app.py
   ```

   Podrazumevano je aplikacija dostupna na adresi `http://127.0.0.1:5000`.

5. Pokrenite CLI simulator (alternativni način rada):

   ```bash
   python interface.py
   ```

## Konfiguracija okruženja (veb-aplikacija)

Ponašanje servera u `app.py` može se prilagoditi promenljivim okruženja:

| Promenljiva | Podrazumevana vrednost | Opis |
| :--- | :--- | :--- |
| `FLASK_SECRET_KEY` | razvojni ključ (uz upozorenje) | Tajni ključ za potpisivanje Flask sesija; obavezno postaviti u produkciji |
| `FLASK_HOST` | `127.0.0.1` | Host adresa na kojoj server sluša |
| `FLASK_PORT` | `5000` | Port servera |
| `FLASK_DEBUG` | `false` | Uključuje debug režim (`1`, `true`, `yes`, `on`) |
| `FLASK_COOKIE_SECURE` | `false` | Ako je `true`, kolačić sesije se šalje isključivo preko HTTPS-a |
| `CORS_ORIGINS` | `http://127.0.0.1:5000,http://localhost:5000` | Lista dozvoljenih origin-a odvojenih zarezom za `/api/*` rute |
| `LOG_LEVEL` | `INFO` | Nivo logovanja (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |

## Pregled REST API ruta

Sve API rute vraćaju JSON odgovor sa poljem `success` (`true` / `false`), a greške prate ujednačen format `{ "success": false, "message": "...", "status_code": <code> }`.

| Ruta | Metoda | Opis |
| :--- | :--- | :--- |
| `/` | `GET` | Vraća glavni veb-interfejs (`templates/index.html`) |
| `/api/health` | `GET` | Provera statusa aplikacije i verzije (`2.2.0`) |
| `/api/status` | `GET` | Trenutno stanje sesije (inicijalizacija, staza, država, vozači, bolid, režim motora, poslednja trka) |
| `/api/setup` | `POST` | Inicijalizuje trkački vikend (`country`, `track`) i briše keš vremenskih uslova |
| `/api/drivers` | `GET`, `POST` | Vraća ili ažurira listu od 3 do 5 jedinstvenih vozača (maks. 60 karaktera po imenu) |
| `/api/team/manage` | `POST` | Alternativna ruta za validaciju i zamenu postave vozača (3–5 jedinstvenih imena) |
| `/api/bolide` | `GET`, `POST` | Čita ili čuva konfiguraciju bolida (`engine`, `chassis`, `tires`) |
| `/api/engine` | `GET`, `POST` | Čita ili menja režim rada motora (`race`, `qualy`, `eco`) |
| `/api/fuel` | `GET`, `POST` | Vraća metapodatke o jedinicama ili računa potrošnju i rezervu goriva (`laps` 1–1000, `fuel_per_lap`, `capacity`, `reserve` 0–100%) |
| `/api/tires` | `GET`, `POST` | Vraća listu smeša ili simulira trošenje guma po krugovima (`compound`, `laps`, `base_wear_per_lap`, `track_factor`, `max_wear`) |
| `/api/weather` | `GET` | Dohvata trenutne vremenske uslove za aktivnu stazu preko Open-Meteo servisa (zahteva `/api/setup`, inače `409`) |
| `/api/race` | `GET`, `POST` | Vraća podatke za trku ili pokreće simulaciju na osnovu zadatih vremena krugova (`times`, `lap_times` ili `results`) |

Dozvoljene vrednosti za konfiguraciju bolida na `/api/bolide` su:
- `engine`: `V6 Hybrid`, `Mercedes`, `Ferrari`, `Renault`, `Honda`
- `chassis`: `Low Downforce`, `Balanced`, `High Downforce`
- `tires`: `soft`, `medium`, `hard`, `intermediate`, `wet`

Primer zahteva za inicijalizaciju sesije i proračun goriva:

```bash
curl -c cookies.txt -X POST [http://127.0.0.1:5000/api/setup](http://127.0.0.1:5000/api/setup) \
  -H "Content-Type: application/json" \
  -d '{"country": "Italy", "track": "Monza"}'

curl -b cookies.txt -X POST [http://127.0.0.1:5000/api/fuel](http://127.0.0.1:5000/api/fuel) \
  -H "Content-Type: application/json" \
  -d '{"laps": 53, "fuel_per_lap": 1.85, "capacity": 110, "reserve": 5}'
```

## Moduli sistema (`modules/`)

| Modul | Glavna uloga i ključne klase/funkcije |
| :--- | :--- |
| `bolide.py` | Validirana konfiguracija bolida (`BolideConfig`, `BolideManager`, `bolide`) |
| `box.py` | Simulacija pit-stopa i linearne degradacije (podrazumevano `0.08 s/krug`, maks. 1000 krugova) uz proveru numeričke konzistentnosti (`PitStopConfig`, `RaceStatistics`, `PitStopResult`, `simulate_pit_stop`, `problem`) |
| `competition.py` | Poređenje smeša guma tima i konkurencije (`common`, `exclusive`, `competition_only`) |
| `consumption.py` | Simulacija potrošnje goriva po vozaču u opsegu `1.0–10.0 L/100km` sa zamenljivim RNG interfejsom (`RandomGenerator`) |
| `driver_validation.py` | Zajednička funkcija `validate_driver_names()` za proveru nepraznih i jedinstvenih imena |
| `engine.py` | Enum `EngineMode` (`race`, `qualy`, `eco`), normalizacija unosa i opisi režima rada |
| `fastlap.py` | Simulacija i sortiran tabelarni prikaz najbržih krugova (`0.001–10000.0 s`) |
| `fuel.py` | `Decimal` proračun potrebnog i preostalog goriva, kao i manjka (`FuelResult.shortage`, `calculate_fuel`, `fuel`) |
| `live_weather.py` | `OpenMeteoClient`, lista koordinata za F1 staze i keširani `LiveWeatherService` (TTL `600 s`; timeout `12 s`) |
| `qualifying.py` | Unos i analiza kvalifikacionih krugova (najbrži, najsporiji, prosečan, sortirani i krugovi ispod `70.0 s`) |
| `race.py` | Simulacija trke, `JolpicaRaceRepository`, lokalni CSV `RaceRepository`, `FallbackRecordsProvider` i atomično čuvanje rezultata u `results.txt` |
| `team.py` | Interaktivno kreiranje i potvrda postave od 3 do 5 vozača (`manage_team`) |
| `tires.py` | Simulacija kumulativnog trošenja guma sa množiteljima: `soft` (`1.35`), `medium` (`1.0`), `hard` (`0.75`), `intermediate` (`1.15`), `wet` (`1.05`) |
| `weather.py` | Preporuka guma po ključnim rečima sa prioritetom bezbednosti (`rain > foggy > windy > cold > cloudy > sunny`) |
| `weather_reader.py` | Stroga JSON šema validacija za fajl sa podacima o vremenu (`WeatherData`, `read_weather`, `WeatherSchemaError`) |
| `wikipedia.py` | Dohvatanje i parsiranje rekorda kruga iz Vikipedija infoboks tabela pomoću `HTMLParser` (`WikipediaF1Repository`) |

> **Napomena:** `modules/__init__.py` eksplicitno izvozi 15 modula (`live_weather` se direktno uvozi iz `modules.live_weather` u `app.py`).

## Lokalni fajlovi sa podacima (CLI i fallback)

- `records.csv` — opcionalni lokalni izvor istorijskih rekorda staza (koristi se ako Jolpica-F1 API ne vrati rezultate). Očekivane kolone su: `track,grand_prix,time,driver,team,year`.
- `results.txt` — fajl u koji se nakon svake simulacije trke atomično upisuje formatirana tabela sa pozicijama, vozačima i vremenima.
- `simulator.log` — log fajl koji automatski kreira CLI aplikacija (`interface.py`).
- `weather.json` — u kodu postoje dva različita formata: CLI meni (`interface.py` → `modules/weather.py`) očekuje mapiranje kategorija na liste ključnih reči (npr. `{"rain": ["rain", "wet"], "sunny": ["sunny", "clear"]}`), dok samostalni modul `modules/weather_reader.py` očekuje JSON objekat sa poljima `city`, `temperature_c`, `condition` i opcionim `humidity_pct`.

## Pokretanje testova

Za pokretanje kompletnog skupa testova koristite `pytest`:

```bash
pytest
```

Testovi obuhvataju REST API rute i rukovaoce greškama (`tests/api_test.py`), ulaznu tačku CLI interfejsa (`tests/interface_test.py`) i 15 test-fajlova za module (`bolide_test.py`, `box_test.py`, `competition_test.py`, `consumption_test.py`, `driver_validation_test.py`, `engine_test.py`, `fastlap_test.py`, `fuel_test.py`, `qualifying_test.py`, `race_test.py`, `team_test.py`, `tires_test.py`, `weather_reader_test.py`, `weather_test.py`, `wikipedia_test.py`). Modul `modules/live_weather.py` trenutno nema zaseban test-fajl u `tests/`.

Za pokretanje pojedinačnog test fajla:

```bash
pytest tests/api_test.py -v
```

**Poznate napomene u testovima:**
- U `tests/interface_test.py` nalazi se slovna greška u imenu stub modula (`"modules.comptetition"` umesto `"modules.competition"`), što može uticati na izolovano učitavanje tog test-fajla.
- U `tests/box_test.py` postoji test koji proverava `OverflowError` za `math.fsum` sa ekstremnim vrednostima (`1e308`).

## Licenca i napomena

Ovaj projekat je razvijen kao edukativna i inženjerska aplikacija za simulaciju operacija Formula 1 tima. Podaci o vremenskim uslovima i istorijskim rezultatima preuzimaju se sa javnih servisa (Open-Meteo, Jolpica-F1/Ergast i Wikipedia) i zavise od njihove trenutne dostupnosti.
