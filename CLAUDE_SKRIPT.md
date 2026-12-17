# Claude schreibt Skript + Faktenprüfung

Claude (geplante Aufgabe) schreibt für jeden Termin das Skript selbst und belegt jede Aussage mit einem wörtlichen
Zitat aus Wikipedia. Gemini macht nur noch die Stimme. Liefert Claude nicht rechtzeitig, schreibt Gemini wie früher
(Ersatz-Zeitpläne in `daily.yml` / `darts.yml`).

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
     `{"claim": "…", "quote": "wörtliches Zitat aus der Quellen-Datei, 8–30 Wörter, Zeichen für Zeichen kopiert", "source": "URL"}`
     (footy mind. 6, darts mind. 3 Einträge).
   - **Fakten NUR aus der Quellen-Datei**, nicht aus eigenem Wissen – auch wenn du es „weißt“. Was dort nicht steht, fliegt raus.
     Keine erfundenen Zitate oder Anekdoten. Superlative („erster“, „Rekord“, „jüngster“) nur, wenn die Quelle genau das sagt.
   - Erlaubt ohne Beleg (reine Grafik, keine Behauptung): Spielzug-Koordinaten in `play`, Haut/Haare der Comicfiguren,
     Trikotfarben, Emojis, die Abstimmungsfrage.
   - Jede Zahl ab 2 Ziffern in Titel, Caption und `text` muss so in den Quellen stehen.
   - **Länge (footy):** Das Video darf höchstens 80 s lang sein. Animationen kosten zusätzlich Zeit: mit Elfmeterschießen
     oder vielen `goal_replay`-Szenen nur ca. 145–155 Wörter und höchstens ~7 animierte Elfmeter. (EM 2016 DEU–ITA:
     175 Wörter + 10 animierte Elfmeter = 89 s → abgelehnt; 146 Wörter + 7 = 75 s → ok.)
6. **Prüfen:** `python3 auto/queued.py <ch> --check queue/<ch>/<key>.json` – Fehler beheben, bis „OK“.
   Danach selbst noch einmal skeptisch jedes Segment gegen die Quellen lesen (Verwechslungen: wer gegen wen, Jahr, Runde,
   Torschütze, Reihenfolge Team A : Team B).
7. **Hochladen:** `git add queue && git commit -m "Skript <key> von Claude [skip ci]" && git pull --rebase && git push`
8. **Video-Lauf starten:**
   - footy: `gh api -X POST repos/janniklas2501-coder/footyinfos-bot/actions/workflows/daily.yml/dispatches -f ref=main -f 'inputs[dry_run]=false'`
   - darts: `gh api -X POST repos/janniklas2501-coder/footyinfos-bot/actions/workflows/darts.yml/dispatches -f ref=main -f 'inputs[dry_run]=false' -f 'inputs[mode]=' -f 'inputs[topic]='`
   - Vorher prüfen (`gh run list … -w <workflow> -L 3`), ob schon einer läuft – dann nur beobachten.
   - Alle 30 s `gh run view <id> -R janniklas2501-coder/footyinfos-bot --json status,conclusion` (max. 40 Min).
   - Im Log (`gh run view <id> -R janniklas2501-coder/footyinfos-bot --log`) prüfen: Zeile „Skript von Claude für …“
     (sonst hat Gemini übernommen – Grund steht als Warnung im Log), dazu `slot`, `length`, `buffer_id`.
   - Fehlgeschlagen → Ursache lesen, genau EINMAL neu starten. Das Skript bleibt in der Warteschlange.
9. **Melden** (SendUserMessage, 2–3 Zeilen): Thema, Termin, Länge, „Skript von Claude“ bzw. warum Gemini übernommen hat –
   oder die Fehlerursache in einfachen Worten.

## Zeitgrenze

Das Video muss spätestens **40 Minuten vor dem Termin** gestartet sein (Rendern dauert 7–15 Minuten, Buffer braucht
mind. 10 Minuten Vorlauf). Ist das Skript bis dahin nicht fertig: Video-Lauf trotzdem starten – dann schreibt Gemini.

## Technik

- `auto/queued.py` – Termin/Thema (`--next`), Quellen (`--sources`, läuft auf GitHub), Prüfung (`--check`), Übernahme im Video-Lauf.
- `.github/workflows/quellen.yml` – holt die Wikipedia-Texte in die Warteschlange.
- `queue/<ch>/` – Skripte + Quellen; der Video-Lauf räumt erledigte und alte Dateien selbst auf.
