# Agüero source and render review — 4–5 December 2026

Review of the corrected existing plan; no new script generation.
The independent reference lives in auto/references/manchester-city-qpr-2012-05-13.json.
Automated historical status is deliberately "partial": it covers structured
events, not every sentence, kit detail or reconstructed coordinate.

Primary sources consulted:

- [Premier League match record](https://www.premierleague.com/en/match/360841/manchester-city-vs-queens-park-rangers/stats):
  goal order, scorers, minutes and assists; Barton red at 55. The indexed match
  record supplied the events. The dynamic lineup was not available in the reader.
- [City replay description](https://www.mancity.com/citytv/city-plus/full-match-replays/archive/city-v-qpr-premier-league-full-match-archive):
  five added minutes, Džeko header, Agüero–Balotelli return pass and low finish.
- [City report from 13 May 2012](https://www.mancity.com/news/first-team/match-report/2012/may/city-v-qpr-may-13-2012):
  title on goal difference, first league title since 1968, crowd emotions.
- [City slow-motion article](https://www.mancity.com/citytv/mens/premier-league-title-anniversary-2011-12-aguero-winner-slow-motion-63724955):
  winning shot at 93 minutes 20 seconds.
- [Premier League retrospective](https://www.premierleague.com/en/news/59706):
  title-race context and sequence of reversals.
- [United official match listing](https://www.manutd.com/en/mutv/videos/detail/sunderland-0-man-utd-1-extended-highlights-premier-league-2011-12):
  Sunderland 0 United 1 on 13 May 2012.
- [UEFA City–Porto 2011/12 lineup](https://www.uefa.com/uefaeuropaleague/match/2007436--man-city-vs-porto/):
  same-season City squad numbers 10 Džeko, 21 Silva, 16 Agüero, 45 Balotelli.
  This corroborates the numbers but is not the QPR match sheet.

| Scene | Factual basis and limits |
| --- | --- |
| 1 Hook | Two added-time goals, final 3:2: league record and City replay. |
| 2 Matchup | Date, Etihad and teams: league record. "Aufsteiger" omitted because a primary promotion source was not obtained in this review. |
| 3 Mission | Equal points, goal difference, victory needed: league retrospective and City report. |
| 4 Goal list | Zabaleta 39, Cissé 48, Mackie 66; Barton between the latter two: league record. |
| 5 Added time | Five minutes, two goals needed and despair: City replay/report. Crowd drawings are illustrative. |
| 6 Džeko | Silva assist, header equaliser 1:2 → 2:2: league record and City replay. Coordinates are schematic. |
| 7 United | Official United listing confirms the away 1:0. No exact final-whistle timestamp relative to Džeko is claimed. |
| 8 Agüero | City replay and league assist record: Agüero → Balotelli → Agüero; right-foot low finish. Unverified defender name/number omitted. |
| 9 Winner | City slow-motion article: 93:20. Final 3:2 follows from verified goal order. |
| 10 Two goals | "Rund zwei Minuten" is approximate, not an exact interval. |
| 11 Trophy | City report and league retrospective: first PL title and first English league title since 1968. |
| 12 Outro | Audience question; 93:20 as above. |

Goal scenes carry a visible schematic-reconstruction label. Positions, distances,
goal coordinates, appearance and generic defenders are illustrations, not tracking
data. Text descriptions linking to footage were not treated as inspected footage.

Local visual follow-up corrected the "ab"/"aber" cue, scoreboard timing at the full
ball's goal-plane crossing, the facts-card hold, full team names, and overlapping
Džeko/Kenny marker labels. The 75.233333-second silent preview was explicitly not
approved for publication; it is superseded by the spoken-MP4 review below.

Release gate: ffprobe on the actual final MP4 must show container and stream
durations <=80.000 seconds. Inspect every scene, subtitles, signs, animation and
the first scoreboard frame after the ball crosses the goal line. Only then verify
the exact Buffer post, channel and 2026-12-05 11:00 UTC due time before an in-place
replacement. Do not delete the existing post ahead of a verified replacement.


## Final spoken MP4 review — 5 December 2026

The approved implementation is commit de44bd828ef66e4ab322d9ddcbb24936a18c5349.
The final two winner-label offsets are in a5d75de73bbdbc3b7b611c0d6a5ee9175cf9b015;
no narration, match event, actor identity or scene order changed in that follow-up.
All 23 tests passed in [Actions run 47491865589](https://github.com/janniklas2501-coder/footyinfos-bot/actions/runs/47491865589)
and again locally after the label follow-up. This includes the actual planner
entry with a candidate lacking its own topic, coherent wrong scorer/minute,
render-entry rejection before TTS, first-goal-line-frame score regression, and
real 81-second MP4 rejection.

The Actions run generated the intended Gemini 3.1 Flash TTS Orus voice with
fallback disabled. The final images were rendered locally with the same
build.frame_svg / episode_auto / episode_istanbul renderer, the verified
repository Montserrat font, and native librsvg 2.60 via render_document.
The existing final timeline and original AAC soundtrack were reused; content
was not regenerated. AAC-packet and decoded-PCM hashes both match the original
spoken Actions output exactly.

Actual final MP4: 1080x1920, H.264, 30 fps, AAC, 12,419,982 bytes.
ffprobe: container 70.997000 s, video 70.966667 s, audio 70.997000 s.
A full ffmpeg decode completed without errors. The strict 80.000-second gate
passes. SHA-256: 4e5a916fc3715d959a499608f9bd73df09a12efd0e75a641a11388f02a74d4de.

Visual review used 142 decoded MP4 frames at exact half-second intervals across
all twelve scenes, enlarged label frames, and nine consecutive frames around
each goal. Zero-based frame 1098 (36.600000 s) shows 1:2; frame 1099
(36.633333 s) shows 2:2. Frame 1457 (48.566667 s) shows 2:2;
frame 1458 (48.600000 s), the first frame after the full projected ball crosses
the goal plane, shows 3:2 and 93:20. Names, subtitle layout, schematic label,
goal signs, animation, full team names, mission card and outro were inspected.
Dzeko/Kenny and Aguero/Balotelli marker labels are separated.

Local ASR of the actual soundtrack corroborates the narrative sequence and
winner time/score. Its name recognition is imperfect; it is supplementary
and does not certify phonetic pronunciation. Historical automation remains
explicitly partial with the source limits above.

Buffer has not been edited, deleted, duplicated or rescheduled. Its exact live
post/channel/due-time verification and safe in-place replacement remain pending
Buffer authentication. This review does not certify a Buffer replacement.
