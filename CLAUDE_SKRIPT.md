# Claude schreibt Skript + Faktenprüfung

Claude (geplante Aufgabe) schreibt für jeden Termin das Skript selbst und belegt jede Aussage mit einem wörtlichen
Zitat aus Wikipedia, gleicht die Kernfakten mit einer zweiten Quelle ab und sieht sich das fertige Video an, BEVOR es
eingeplant wird. Gemini macht nur noch die Stimme. **Ohne geprüftes Skript und ohne Endkontrolle kein Video** – lieber fällt
ein Termin aus, als dass ein Fehler online geht. (Bis 22.12.2026 sprang Gemini ein; daher kamen die meisten Fehler.)

| Kanal | `<ch>` | Termine (Berlin) | Video-Workflow | Regeln für das Skript |
|---|---|---|---|---|
| @footyinfos | `footy` | 12:00, 19:00 | `daily.yml` | `PROMPT` in `auto/plan.py` (Punkte 2–4 + JSON-Format) |
| @dailycheckout180 | `darts` | 11:00, 18:00 | `darts.yml` | `STYLE`, `SCENE_DOC`, `JSON_DOC` in `darts/darts_plan.py`, dazu die Aufgabe des Modus (s. u.) |

Repo: `janniklas2501-coder/footyinfos-bot`, Branch `main`. Alles auf Deutsch melden.

## Ablauf

1. **Repo holen:** `git clone --depth 1 https://github.com/janniklas2501-coder/footyinfos-bot && cd footyinfos-bot`
   (Commits als `-c user.name=footyinfos-bot -c user.email=bot@users.noreply.github.com`).
2. **Termin + Thema:** `python3 auto/queued.py <ch> --next`
   - `taken: true` → Termin schon belegt: nichts tun, kurz melden, Ende.
   - `plan_ready: true` → Skript liegt schon da: weiter mit Schritt 7.
   - Merke `key`, `topic`, `mode`, `refs`, `limits`.
3. **Quellen holen** (Claude erreicht Wikipedia nicht direkt, deshalb über GitHub):
   - **footy:** Mit WebSearch die genauen Titel der Wikipedia-Artikel zum Spiel finden: eigener Spielartikel, sonst
     Turnier-/Saisonartikel mit Abschnitt (`de:Titel#Abschnitt`). Möglichst 1 deutscher + 1 englischer Artikel, z. B.
     `de:Fußball-Weltmeisterschaft 2014/Finale|en:2014 FIFA World Cup final`.
     **Immer zusätzlich die Spielbox als Wikitext** – nur dort stehen Aufstellung, Rückennummern, Trikotfarben, Torminuten und
     das Elfmeterschießen (deutsch sogar mit „hält gegen“ / „Pfosten“ / „drüber“ / „vorbei“ und Zwischenstand = echte Reihenfolge):
     `raw:de:<Artikel>#<Abschnitt>` und `raw:en:<Artikel>#<Abschnitt>`, z. B.
     `de:Fußball-Europameisterschaft 2016/Finalrunde#Deutschland – Italien|raw:en:UEFA Euro 2016 knockout stage#Germany vs Italy|raw:de:Fußball-Europameisterschaft 2016/Finalrunde#Deutschland – Italien`.
     Was die Animation nicht exakt kann (z. B. Elfmeter „vorbei“ – es gibt nur `over`), nicht animieren (nicht in `from`/`to`), nur erzählen.
   - **darts:** `refs` aus Schritt 2 nehmen (leer lassen geht auch).
   - Starten: `gh api -X POST repos/janniklas2501-coder/footyinfos-bot/actions/workflows/quellen.yml/dispatches -f ref=main -f 'inputs[channel]=<ch>' -f 'inputs[refs]=<refs>'`
   - Warten bis fertig (`gh run list -R janniklas2501-coder/footyinfos-bot -w quellen.yml -L 1`, ca. 1 Minute), dann `git pull`.
   - Datei `queue/<ch>/<key>.quellen.txt` lesen. Zu dünn (Spiel kaum beschrieben) → weitere Artikel holen (Schritt wiederholen).
4. **Regeln lesen** (siehe Tabelle). Darts je nach `mode`:
   - `preview` / `versus`: Aufgabe aus `preview_plan()` (Vergleich bei `VS:`).
   - `drama`: Aufgabe aus `drama_plan()` – dramatischstes schon gespieltes WM-Match, nicht in `already_covered`;
     `topic` = `"Match: Spieler1 – Spieler2 (Runde)"`. Ergebnis, Runde, Averages NUR aus der Zeile genau dieses Matches.
   - Formate (`guess`, `truefalse`, `top3`, `whatif`): `task` aus der `--next`-Ausgabe; `topic` genau wie ausgegeben.
5. **Skript schreiben** → `queue/<ch>/<key>.json`, genau im JSON-Format der Regeln, plus:
   - `"topic"`: genau aus Schritt 2 (bei drama wie oben).
   - `"mode"` (nur darts): der Modus aus Schritt 2.
   - `"factcheck"`: Liste mit **einem Eintrag pro Tatsachenbehauptung** – aus Titel, Caption, jedem Segment-Text und
     jedem Namen/jeder Zahl in den Grafiken (Ergebnis, Minute, Torschütze, Average, Jahr, Runde …):
     `{"seg": 3, "claim": "…", "quote": "wörtliches Zitat aus der Quellen-Datei, 8–30 Wörter, Zeichen für Zeichen kopiert", "source": "URL"}`
     (footy mind. 6, darts mind. 3 Einträge). `seg` = Segmentnummer ab 1, `"title"` oder `"caption"`, auch als Liste (`[1, "title"]`).
     **Jedes Segment (außer outro), der Titel und die Caption brauchen mindestens einen Eintrag.**
   - `"no_facts"`: Segmentnummern ganz ohne Tatsachenbehauptung und ohne Zahl (reine Stimmung/Frage). Sparsam verwenden –
     „Italien dominiert“ oder „Rom presst aggressiv“ IST eine Behauptung und braucht einen Beleg.
   - `"crosscheck"`: Kernfakten per WebSearch mit einer Quelle AUSSERHALB von Wikipedia abgleichen (Verband, kicker, Sky, BBC, ESPN,
     Sporting Life …): `{"claim": "…", "url": "https://…", "found": "was dort steht, in eigenen Worten"}` (footy mind. 3: Ergebnis,
     alle Torschützen + Minuten, bei Elfmeterschießen ALLE Schützen; darts mind. 2: Ergebnis + Runde, wichtigste Zahl).
     Widersprechen sich die Quellen → Fakt weglassen.
   - **Fakten NUR aus der Quellen-Datei**, nicht aus eigenem Wissen – auch wenn du es „weißt“. Was dort nicht steht, fliegt raus.
     Keine erfundenen Zitate oder Anekdoten. Superlative („erster“, „Rekord“, „jüngster“) nur, wenn die Quelle genau das sagt.
   - Erlaubt ohne Beleg (reine Grafik, keine Behauptung): Spielzug-Koordinaten in `play`, Haut/Haare der Comicfiguren,
     Emojis, die Abstimmungsfrage. Trikot-, Hosen- und Stutzenfarben stehen meist in der Spielbox – von dort nehmen, nicht schätzen.
   - Rückennummern NUR aus der Aufstellung in den Quellen. Nicht belegt → Szene ohne diesen Spieler oder nur im Text erzählen.
   - Jede Zahl ab 2 Ziffern in Titel, Caption und `text` muss so in den Quellen stehen.
   - **Länge (footy):** Das Video darf höchstens 80 s lang sein. Animationen kosten zusätzlich Zeit: mit Elfmeterschießen
     oder vielen `goal_replay`-Szenen nur ca. 145–155 Wörter und höchstens ~7 animierte Elfmeter. (EM 2016 DEU–ITA:
     175 Wörter + 10 animierte Elfmeter = 89 s → abgelehnt; 146 Wörter + 7 = 75 s → ok.
     Faustregel: 0,42 s pro Wort + 0,45 s pro Segment + 1,6 s je Elfmeter-Szene, Ziel ≤ 76 s.)
6. **Prüfen:** `python3 auto/queued.py <ch> --check queue/<ch>/<key>.json` – Fehler beheben, bis „OK“. Eine Regel nie durch
   passend gemachte Einträge austricksen: fehlt der Beleg, fliegt der Fakt raus.
   Danach **zweiter Durchgang mit frischem Blick**: Skript Satz für Satz lesen, als wolltest du einen Fehler finden, und jede Aussage
   neu in den Quellen suchen. Checkliste „Häufige Fehler“ unten abhaken.
7. **Hochladen:** `git add queue && git commit -m "Skript <key> von Claude [skip ci]" && git pull --rebase && git push`
8. **Video bauen (noch nicht posten):** `<workflow>` = `daily.yml` (footy) / `darts.yml` (darts)
   - `gh api -X POST repos/janniklas2501-coder/footyinfos-bot/actions/workflows/<workflow>/dispatches -f ref=main -f 'inputs[dry_run]=false' -f 'inputs[review]=true'`
   - Vorher prüfen (`gh run list … -w <workflow> -L 3`), ob schon einer läuft – dann nur beobachten.
   - Alle 30 s `gh run view <id> -R janniklas2501-coder/footyinfos-bot --json status,conclusion` (max. 40 Min).
   - Fehlgeschlagen → Log lesen (`gh run view <id> … --log-failed`), Ursache im Skript beheben, neu bauen.
9. **Endkontrolle – das fertige Video ansehen:** `git pull`, dann in `review/<ch>/`:
   - ALLE `pruefbogen_*.jpg` mit Read öffnen (Bilder pro Segment mit Nummer und Sekunde) und gegen Skript + Quellen prüfen:
     Spielstand oben in jeder Szene, Namen, Rückennummern, Minute, Trikotfarben, richtiges Team schießt/jubelt,
     Elfmeter-Tafel (Haken/Kreuze und Zwischenstand nach jedem Schuss), Zahlen in Fakten-/Duell-Karten, nichts abgeschnitten,
     überlappt oder leer.
   - `pruefung.txt` lesen: fehlt im GEHÖRTEN Text ein Satz, ist eine Zahl falsch gesprochen oder etwas doppelt? (Falsch
     geschriebene Namen sind meist nur die Spracherkennung.)
   - Fehler gefunden → Skript korrigieren, ab Schritt 6 wiederholen (max. 2 neue Versuche).
10. **Freigeben:** Nur wenn alles stimmt, genau dieses Video einplanen (`<id>` steht in `review/<ch>/run_id.txt`):
    `gh api -X POST repos/janniklas2501-coder/footyinfos-bot/actions/workflows/<workflow>/dispatches -f ref=main -f 'inputs[dry_run]=false' -f 'inputs[publish_run]=<id>'`
    Im Log `slot`, `length`, `buffer_id` prüfen.
11. **Melden** (SendUserMessage, 2–4 Zeilen): Thema, Termin, Länge, „Fakten belegt + Video angesehen“, was die Endkontrolle ggf. korrigiert hat –
    oder warum es kein Video gibt.

## Häufige Fehler (alle schon passiert)

- **Elfmeterschießen unvollständig:** EM-Finale 2020 ohne Bonuccis Treffer → Tafel zeigte 2:2 statt 3:2. Immer ALLE Schützen in `kicks`,
  auch die nicht animierten, und Schuss für Schuss mitzählen.
- **Runde verwechselt:** „Dekker storms into round 2“ – das Spiel WAR die 2. Runde, er kam in Runde 3. Immer trennen: gespielte Runde / erreichte Runde.
- **Trikotfarben geschätzt:** England im EM-Finale 2020 mit dunklen Hosen (richtig: weiß).
- **Ausschmückung als Tatsache:** „presst aggressiv“, „bekommt kaum Luft“, „eiskalt“ – nur, wenn die Quelle den Spielverlauf so beschreibt.
- **Verschiedene Spiele/Jahre vermischt:** Hin-/Rückspiel, Gruppenphase/Finale, EM 2020 (gespielt 2021).
- **Text und Bild widersprechen sich:** gesprochenes „1:0“ für Team B, während die Tafel A : B = 0:1 zeigt → im Text sagen, WER führt.

## Zeitgrenze

Bauen dauert 5–15 Minuten, Buffer braucht mind. 15 Minuten Vorlauf. Die Freigabe (Schritt 10) muss **spätestens 25 Minuten vor dem
Termin** gestartet sein. Klappt das nicht: kein Video für diesen Termin, melden (mit PushNotification). Nie ungeprüft posten.

## Schon geplantes Video ersetzen

Fehler in einem Video, das schon in Buffer liegt: Skript mit gleichem `topic` für diesen `key` schreiben, `REPLACE=1 python3 auto/queued.py <ch> --check …`,
Schritt 8 und 10 zusätzlich mit `-f 'inputs[replace]=true'`. Der alte Post wird erst gelöscht, wenn das neue Video bei Buffer liegt.
Nur auf ausdrücklichen Wunsch des Nutzers.

## Technik

- `auto/queued.py` – Termin/Thema (`--next`), Quellen (`--sources`, läuft auf GitHub), Prüfung (`--check`), Übernahme im Video-Lauf.
- `auto/strict.py` – harte Regeln: Beleg pro Segment, Rückennummern/Minuten, Ergebnisse, Elfmeterschießen, zweite Quelle.
- `review/<ch>/` – Prüfbögen und gehörter Text des zuletzt gebauten Videos (Endkontrolle).
- `.github/workflows/quellen.yml` – holt die Wikipedia-Texte in die Warteschlange.
- `queue/<ch>/` – Skripte + Quellen; der Video-Lauf räumt erledigte und alte Dateien selbst auf.
