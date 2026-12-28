# Was essen wir?

**Die Antwort auf die tägliche Frage: ein paar Kacheln antippen, Gerichte gegeneinander antreten lassen, Einkaufsliste an Home Assistant schicken.**

Selbst gehosteter Essensplaner auf Deutsch, gemacht fürs Handy. Ein Docker-Container, keine Cloud nötig.

*Self-hosted German meal picker: answer four questions, let dishes duel, push the shopping list to Home Assistant.*

| Fragen | Duell | Auswahl | Einkaufsliste |
|---|---|---|---|
| ![Frage nach der Zeit](docs/fragen.png) | ![Zwei Gerichte im Duell](docs/duell.png) | ![Ausgewählte Gerichte](docs/auswahl.png) | ![Einkaufsliste zum Abhaken](docs/einkauf.png) |

## Was es kann

- **Fragerunde:** Zeit, Art, Richtung, Zutaten. Danach treten Gerichte im Duell an.
- **Saison:** Kalender für Deutschland, wahlweise egal, bevorzugt oder nur saisonal.
- **Einkaufsliste:** rechnet Mengen mehrerer Gerichte zusammen, merkt sich Grundzutaten und schickt den Rest an eine To-do-Liste in Home Assistant.
- **Lernt mit:** „Nie wieder“ sortiert Gerichte aus und sperrt auf Wunsch die Zutat.
- **Rezepte:** 172 eingebaute, dazu das freie [Wikibooks-Kochbuch](https://de.wikibooks.org/wiki/Kochbuch) beim ersten Start, Import per Link und eigene Rezepte.
- **Kleinkind-Hinweise** zu jedem Rezept.
- **KI, wenn du willst:** neue Ideen über jede OpenAI-kompatible Schnittstelle, auch Ollama. Standardmäßig aus.

## Starten

Du brauchst Docker mit Compose.

```
git clone https://github.com/HausJW/was-essen-wir.git
cd was-essen-wir
cp .env.example .env
docker compose up -d
```

Dann `http://SERVER-IP:8088` öffnen. Ohne Home Assistant läuft alles, die Einkaufsliste wird dann nur angezeigt.

Lieber selbst bauen: `docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build`

## Home Assistant verbinden

1. In Home Assistant: Profil → Sicherheit → Langlebige Zugriffstoken → Token erstellen.
2. In der `.env` `HA_URL` (mit IP-Adresse), `HA_TOKEN` und `HA_LISTE` eintragen.
3. `docker compose up -d`
4. In der App: Rezepte → „Verbindung prüfen“, dann „Testeintrag senden“.

## Einstellungen in der `.env`

| Name | Bedeutung |
|---|---|
| `HA_URL`, `HA_TOKEN`, `HA_LISTE` | Adresse, Token und To-do-Liste in Home Assistant |
| `KI_URL`, `KI_KEY`, `KI_MODELL` | OpenAI-kompatible Schnittstelle, leer = aus |
| `WIKIBOOKS` | `an` oder `aus`: Kochbuch beim ersten Start laden |

## Auf dem Handy

- **iPhone:** in Safari öffnen, Teilen, „Zum Home-Bildschirm“. Startet ohne Browserleiste.
- **Android:** in Chrome öffnen, Menü, „Zum Startbildschirm hinzufügen“. Ohne HTTPS bleibt die Adressleiste sichtbar.

## Wichtig

- **Keine Anmeldung:** Wer die Adresse erreicht, kann alles ändern. Nur im Heimnetz betreiben, nicht per Portfreigabe ins Internet stellen.
- **Rezepte ungetestet:** Code und eingebaute Rezepte sind mit KI-Unterstützung entstanden, die Rezepte wurden nicht nachgekocht. Fleisch, Fisch und Ei immer durchgaren.
- **Kleinkind-Hinweise** sind automatisch erzeugt und können Allergien oder andere Risiken übersehen.
- **Importierte Rezepte** gehören ihren Urhebern und sind für den privaten Gebrauch gedacht. Bitte nicht in dieses Repo einreichen.

## Daten sichern

```
docker compose stop
docker run --rm -v essensplaner_essensplaner-daten:/d -v "$PWD":/b alpine tar czf /b/sicherung.tgz -C /d .
docker compose start
```

## Mitmachen

Fehler und Ideen gern als Issue. Eigene, selbst geschriebene Rezepte passen als Zeile in `app/seed2.txt`:

`Name|Minuten|Art|Richtung|Zutaten mit ;|Schritte mit /`

Art: `D` deftig, `L` leicht, `C` cremig, `S` scharf, `U` Suppe, `O` Ofen. Richtung: `d` deutsch, `i` italienisch, `a` asiatisch, `o` orientalisch, `m` mexikanisch, `g` mediterran, `f` französisch, `x` international. Mengen für 4 Portionen.

Tests: `pip install -r requirements.txt -r requirements-dev.txt && pytest`

## Lizenz

Code und eingebaute Rezepte: [MIT](LICENSE). Schriften Figtree und Gabarito: SIL Open Font License, siehe [lizenzen](lizenzen). Rezepte aus Wikibooks werden erst beim Betrieb geladen und stehen unter CC BY-SA, die App zeigt die Quelle am Rezept.
