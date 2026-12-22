"""Baut ein Video: Stimme -> Timing -> Frames (SVG->PNG) -> Ton -> MP4.

python build.py <episode_modul> <ausgabeordner> [--tts piper|gemini|none] [--frames 0,100,...]
"""
import argparse, importlib, json, math, os, re, shutil, subprocess, sys, wave
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from gfx import W, H, FPS, GOLD, ease_out, ease_in_out, clamp, subtitle, ball

TRANS = 0.55
LEAD = 0.15   # Pause vor jedem Satz
TAIL = 0.3   # Pause nach jedem Satz
SR = 24000

EP = None
TIMELINE = None
ORIG = []
HEARD = []     # was Whisper im fertigen Ton gehört hat (für die Endkontrolle)


# ---------------- Stimme ----------------
def tts_piper(text, path, model):
    from piper import PiperVoice
    voice = PiperVoice.load(model)
    with wave.open(path, "wb") as wf:
        try:
            from piper import SynthesisConfig
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=0.9))
        except ImportError:
            voice.synthesize(text, wf, length_scale=0.9)


GEMINI_MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
GEMINI_VOICE = os.environ.get("GEMINI_VOICE", "Orus")
STYLE = os.environ.get("TTS_STYLE") or ("Read the following German text aloud as a native German football documentary narrator: "
         "energetic, gripping, fast-paced but clear, perfect German pronunciation of player names. "
         "Do not read this instruction.\n\n")


def tts_gemini(text, path):
    import base64, time, urllib.request, urllib.error
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": STYLE + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEMINI_VOICE}}}}}
    last = None
    for model in GEMINI_MODELS:
        for attempt in range(5):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
                data = json.load(urllib.request.urlopen(req, timeout=300))
                try:
                    pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                except (KeyError, IndexError):
                    last = f"{model}: keine Audiodaten ({json.dumps(data)[:300]})"
                    print("Gemini-TTS leer:", last)
                    time.sleep(15)
                    continue
                with wave.open(path, "wb") as wf:
                    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes(pcm)
                print("Stimme:", model, GEMINI_VOICE)
                return
            except urllib.error.HTTPError as e:
                last = f"{model}: {e.code} {e.read()[:300]}"
                print("Gemini-Fehler", last)
                if e.code in (400, 404):
                    break
                time.sleep(20 * (attempt + 1))
    raise RuntimeError(last)


def whisper_words(path):
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8")
    x = read_wav(path, trim=False)
    x16 = np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)), x).astype(np.float32)
    segs, _ = m.transcribe(x16, language=os.environ.get("WHISPER_LANG", "de"), word_timestamps=True)
    return [(w.start, w.end, w.word.strip()) for s in segs for w in s.words]


def norm(w):
    return re.sub(r"[^a-zäöüß0-9]", "", w.lower())


def read_wav(path, trim=True):
    with wave.open(path) as wf:
        sr, n, ch = wf.getframerate(), wf.getnframes(), wf.getnchannels()
        x = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    if ch > 1:
        x = x.reshape(-1, ch).mean(1)
    if sr != SR:
        idx = np.arange(0, len(x), sr / SR)
        x = np.interp(idx, np.arange(len(x)), x)
    # Stille an den Rändern kürzen
    nz = np.where(np.abs(x) > 0.01)[0]
    if trim and len(nz):
        x = x[max(0, nz[0] - 200): nz[-1] + 400]
    return x


def tempo(path, factor):
    if abs(factor - 1) < 0.01:
        return
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-filter:a", f"atempo={factor:.3f}", path + ".t.wav"], check=True)
    os.replace(path + ".t.wav", path)


def make_voice(segs, out, mode, model):
    """-> clips (je Segment) und Wortzeiten je Segment (relativ zum Clip)."""
    texts = [sp or sub for sub, sp in segs]
    if mode == "none":
        clips = [np.zeros(int(SR * max(2.5, len(x) / 15.5))) for x in texts]
        return clips, [None] * len(segs)
    full = f"{out}/voice_full.wav"
    if mode == "gemini":
        try:
            tts_gemini(" ".join(texts), full)
        except Exception as e:
            if os.environ.get("ALLOW_PIPER", "0") != "1":
                raise SystemExit(f"Gemini-Stimme fehlgeschlagen ({e}) – kein Video mit Ersatzstimme.")
            print("Gemini-TTS fehlgeschlagen, nehme Piper:", e)
            mode = "piper"
    if mode == "piper":
        parts = []
        for i, x in enumerate(texts):
            pth = f"{out}/voice_{i:02d}.wav"
            tts_piper(x, pth, model)
            parts.append(read_wav(pth))
            parts.append(np.zeros(int(SR * 0.3)))
        y = np.concatenate(parts)
        with wave.open(full, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
            wf.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    dur = len(read_wav(full, trim=False)) / SR
    target = float(os.environ.get("VOICE_MAX", "74"))
    if dur > target:
        tempo(full, min(1.15, dur / target))
    audio = read_wav(full, trim=False)
    # Wortzeiten per Whisper und Zuordnung zum Skript
    ww = whisper_words(full)
    HEARD.extend(w[2] for w in ww)
    import difflib
    script = [(si, w) for si, x in enumerate(texts) for w in x.split()]
    a = [norm(w) for _, w in script]
    b = [norm(w[2]) for w in ww]
    times = [None] * len(script)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            times[blk.a + k] = ww[blk.b + k][:2]
    # Lücken interpolieren
    known = [i for i, x in enumerate(times) if x]
    for i in range(len(times)):
        if times[i] is None:
            lo = max([k for k in known if k < i], default=None)
            hi = min([k for k in known if k > i], default=None)
            t0 = times[lo][1] if lo is not None else 0.0
            t1 = times[hi][0] if hi is not None else len(audio) / SR
            nl = (i - (lo if lo is not None else -1))
            nn = ((hi if hi is not None else len(times)) - (lo if lo is not None else -1))
            x = t0 + (t1 - t0) * nl / nn
            times[i] = (x, x + 0.2)
    # Schnittpunkte zwischen den Sätzen: leiseste Stelle zwischen Wortende und nächstem Wortanfang
    # (Whisper setzt Wortanfänge oft zu spät -> sonst wird die erste Silbe abgeschnitten)
    env = np.convolve(np.abs(audio), np.ones(int(SR * 0.02)) / int(SR * 0.02), mode="same")

    def cut_between(a_end, b_start):
        lo, hi = int(max(0.0, a_end - 0.05) * SR), int(max(a_end, b_start - 0.02) * SR)
        if hi - lo < int(SR * 0.04):
            return max(0.0, min(a_end, b_start - 0.25))
        seg = env[lo:hi]
        quiet = np.where(seg <= seg.min() + 0.002)[0]
        want = (b_start - 0.28) * SR - lo           # möglichst kurz vor dem nächsten Wort, aber in der Stille
        return (lo + int(quiet[np.argmin(np.abs(quiet - want))])) / SR

    first = [min(i for i, (s_, _) in enumerate(script) if s_ == si) for si in range(len(segs))]
    last = [max(i for i, (s_, _) in enumerate(script) if s_ == si) for si in range(len(segs))]
    loud = np.where(env > 0.008)[0]
    onset = max(0.0, loud[0] / SR - 0.12) if len(loud) else 0.0
    bounds = [min(onset, times[first[0]][0] - 0.3) if times[first[0]][0] > 0.3 else 0.0]
    bounds[0] = max(0.0, min(bounds[0], onset))
    for si in range(1, len(segs)):
        bounds.append(cut_between(times[last[si - 1]][1], times[first[si]][0]))
    bounds.append(len(audio) / SR)
    for si in range(1, len(bounds)):
        bounds[si] = max(bounds[si], bounds[si - 1] + 0.3)
    clips, wts = [], []
    for si in range(len(segs)):
        st, en = bounds[si], min(bounds[si + 1], len(audio) / SR)
        c = audio[int(st * SR):int(en * SR)].copy()
        f = min(len(c), int(SR * 0.006))          # Mini-Ein-/Ausblenden gegen Knackser, ohne Silben zu fressen
        if f > 1:
            c[:f] *= np.linspace(0, 1, f); c[-f:] *= np.linspace(1, 0, f)
        if si == 0:                                # Puffer am Videoanfang (AAC-Vorlauf, TikTok-Autoplay)
            c = np.concatenate([np.zeros(int(SR * 0.35)), c])
            st -= 0.35
        clips.append(c)
        idx = [i for i, (s_, _) in enumerate(script) if s_ == si]
        wts.append([(times[i][0] - st, times[i][1] - st) for i in idx])
    return clips, wts


# ---------------- Timeline ----------------
def build_timeline(clips, segs, wts):
    tl, t = [], 0.0
    for i, (c, (sub, sp)) in enumerate(zip(clips, segs)):
        dur = len(c) / SR
        length = LEAD + dur + TAIL + getattr(EP, "EXTRA", {}).get(ORIG[i] if ORIG else i, 0)
        words = sub.split()
        weights = [len(w) + 2 for w in words]
        tot = sum(weights)
        wt, acc = [], 0
        spw = wts[i]
        for j, (w, k) in enumerate(zip(words, weights)):
            if spw:
                kk = min(len(spw) - 1, round(j * len(spw) / len(words)))
                wt.append((t + LEAD + spw[kk][0], t + LEAD + spw[kk][1], w))
                continue
            s0 = t + LEAD + dur * acc / tot
            acc += k
            wt.append((s0, t + LEAD + dur * acc / tot, w))
        tl.append(dict(start=t, length=length, voice_at=t + LEAD, voice_dur=dur, words=wt, orig=ORIG[i]))
        t += length
    return tl, t


def scene_at(t):
    for i, sc in enumerate(TIMELINE):
        if t < sc["start"] + sc["length"] or i == len(TIMELINE) - 1:
            return i
    return len(TIMELINE) - 1


def draw_scene(i, t):
    sc = TIMELINE[i]
    pre = TRANS if i > 0 else 0
    lt = t - sc["start"] + pre
    return EP.SCENES[sc["orig"]](max(0.0, lt), sc["length"] + pre, f"s{sc['orig']}x")


def frame_svg(fi):
    t = fi / FPS
    i = scene_at(t)
    sc = TIMELINE[i]
    body = draw_scene(i, t)
    end = sc["start"] + sc["length"]
    if i + 1 < len(TIMELINE) and t > end - TRANS:
        u = ease_in_out((t - (end - TRANS)) / TRANS)
        nxt = draw_scene(i + 1, t)
        kind = EP.WIPES[i % len(EP.WIPES)]
        if kind == "circle":
            r = u * 1300
            body += (f'<clipPath id="wp"><circle cx="540" cy="900" r="{r:.0f}"/></clipPath><g clip-path="url(#wp)">{nxt}</g>'
                     f'<circle cx="540" cy="900" r="{r:.0f}" fill="none" stroke="{GOLD}" stroke-width="22"/>')
        elif kind == "slide":
            body = (f'<g transform="translate({-u*W:.0f} 0)">{body}</g>'
                    f'<g transform="translate({(1-u)*W:.0f} 0)">{nxt}</g>'
                    f'<rect x="{(1-u)*W - 14:.0f}" y="0" width="28" height="{H}" fill="{GOLD}"/>')
        elif kind == "flash":
            body = nxt if u > 0.5 else body
            body += f'<rect width="{W}" height="{H}" fill="#fff" opacity="{max(0.0, 1 - abs(u - 0.5) * 2.2):.2f}"/>'
        else:  # ball rollt durchs Bild (Logo-Übergang)
            x = -200 + u * (W + 400)
            body += (f'<clipPath id="wp"><rect x="0" y="0" width="{max(0, x):.0f}" height="{H}"/></clipPath>'
                     f'<g clip-path="url(#wp)">{nxt}</g>'
                     f'<rect x="{x-24:.0f}" y="0" width="24" height="{H}" fill="{GOLD}"/>'
                     + ball(x, 900, 170, u * 720, "wb"))
    words = [w for s in TIMELINE for w in s["words"]]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'{body}{subtitle(words, t)}</svg>')


def render_frame(args):
    fi, out = args
    path = f"{out}/frames/{fi:05d}.png"
    subprocess.run(["rsvg-convert", "-o", path], input=frame_svg(fi).encode(), check=True)
    return fi


# ---------------- Endkontrolle: Prüfbogen + gehörter Text ----------------
def review_sheets(out, total):
    """pruefbogen_1.jpg …: pro Segment mehrere Bilder (Elfmeter/Tore dichter), dazu pruefung.txt mit Soll-Text und gehörtem Ton."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    types = [s.get("scene", {}).get("type", "") for s in getattr(EP, "PLAN", {}).get("segments", [])]
    shots = []
    for i, sc in enumerate(TIMELINE):
        typ = types[sc["orig"]] if sc["orig"] < len(types) else ""
        step = 1.0 if typ in ("shootout", "goal_replay") else 1.8
        n = max(2, min(10, round(sc["length"] / step)))
        for k in range(n):
            shots.append((i + 1, typ, sc["start"] + 0.15 + (sc["length"] - TRANS - 0.2) * (k + 0.5) / n))
        if typ in ("shootout", "goal_replay", "facts", "duel", "versus", "stat"):   # Endstand der Szene
            shots.append((i + 1, typ, sc["start"] + sc["length"] - TRANS - 0.05))
    w, h, cols, per = 300, 533, 6, 18
    for pg in range(0, len(shots), per):
        part = shots[pg: pg + per]
        rows = (len(part) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (w + 6), rows * (h + 32)), "#222222")
        d = ImageDraw.Draw(sheet)
        for k, (seg, typ, t) in enumerate(part):
            x, y = (k % cols) * (w + 6) + 3, (k // cols) * (h + 32)
            d.text((x + 2, y + 4), f"{seg} {typ} {t:.1f}s", fill="#ffffff", font=font)
            fp = f"{out}/frames/{max(0, min(int(t * FPS), int(total * FPS) - 1)):05d}.png"
            if os.path.exists(fp):
                sheet.paste(Image.open(fp).convert("RGB").resize((w, h)), (x, y + 30))
        sheet.save(f"{out}/pruefbogen_{pg // per + 1}.jpg", quality=86)
    with open(f"{out}/pruefung.txt", "w", encoding="utf-8") as f:
        f.write(f"Länge: {total:.1f} s\n\nSOLL (Segmente, Text im Bild | gesprochen):\n")
        for i, (sub, sp) in enumerate(EP.SEGMENTS, 1):
            f.write(f"{i}. {sub}" + (f" | {sp}" if sp and sp != sub else "") + "\n")
        f.write("\nGEHÖRT (Spracherkennung des fertigen Tons, Namen oft ungenau):\n" + " ".join(HEARD) + "\n")


# ---------------- Ton ----------------
def lowpass(x, cutoff):
    from scipy.signal import butter, lfilter
    b, a = butter(2, cutoff / (SR / 2))
    return lfilter(b, a, x)


def make_audio(clips, total, out, cheers):
    n = int(total * SR) + SR
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    voice = np.zeros(n)
    for sc, c in zip(TIMELINE, clips):
        a = int(sc["voice_at"] * SR)
        voice[a:a + len(c)] += c
    if np.abs(voice).max() > 0:
        voice = voice / np.abs(voice).max() * 0.9
    crowd = lowpass(rng.standard_normal(n), 700)
    crowd /= np.abs(crowd).max()
    env = 0.35 + 0.08 * np.sin(2 * np.pi * 0.21 * t)
    for c in cheers:
        env += 1.6 * np.exp(-((t - c - 0.9) / 1.0) ** 2) * (t > c - 0.2)
    sfx = crowd * env
    # Ducking: ~25 dB unter der Stimme, sonst etwas lauter
    venv = np.convolve(np.abs(voice), np.ones(2400) / 2400, mode="same")
    duck = np.where(venv > 0.01, 0.056, 0.16)
    duck = np.convolve(duck, np.ones(4800) / 4800, mode="same")
    crowd_lvl = float(getattr(EP, "CROWD", 0.0))   # Standard: kein Hintergrund-Rauschen, nur die Stimme (Episode kann CROWD > 0 setzen)
    mix = voice + sfx / max(1e-6, np.abs(sfx).max()) * duck * crowd_lvl
    mix = np.clip(mix, -1, 1)[: int(total * SR)]
    with wave.open(f"{out}/mix.wav", "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())


def main():
    global EP, TIMELINE
    ap = argparse.ArgumentParser()
    ap.add_argument("episode"); ap.add_argument("out")
    ap.add_argument("--tts", default="none"); ap.add_argument("--model", default="voices/de_DE-thorsten-high.onnx")
    ap.add_argument("--frames", default=""); ap.add_argument("--segments", default=""); ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    EP = importlib.import_module(a.episode)
    validation = None
    if hasattr(EP, "PLAN"):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "auto"))
        from validate_history import validate_plan
        validation = validate_plan(EP.PLAN)  # Reject before TTS, frames or any output.
        print("Historical coverage:", validation["historical"]["status"],
              validation["historical"]["reference"])
    os.makedirs(f"{a.out}/frames", exist_ok=True)
    if validation is not None:
        with open(f"{a.out}/validation.json", "w", encoding="utf-8") as f:
            json.dump(validation, f, ensure_ascii=False, indent=2)
    global ORIG
    ORIG = [int(x) for x in a.segments.split(",")] if a.segments else list(range(len(EP.SEGMENTS)))
    EP.SEGMENTS = [EP.SEGMENTS[i] for i in ORIG]
    clips, wts = make_voice(EP.SEGMENTS, a.out, a.tts, a.model)
    TIMELINE, total = build_timeline(clips, EP.SEGMENTS, wts)
    set_wt(EP, TIMELINE)
    print(f"Länge: {total:.1f} s")
    if validation is not None and total > 80 and not a.frames:      # gleich abbrechen statt erst nach dem Rendern
        raise SystemExit(f"::error::Video wäre {total:.0f} s lang (max. 80) – Text um ca. {int((total - 76) / 0.42) + 1} Wörter kürzen.")
    frames = [int(x) for x in a.frames.split(",")] if a.frames else list(range(int(total * FPS)))
    with Pool(a.workers, initializer=_init, initargs=(a.episode, TIMELINE)) as pool:
        for _ in pool.imap_unordered(render_frame, [(f, a.out) for f in frames], chunksize=6):
            pass
    if a.frames:
        return
    # Jubel-Zeitpunkte: Tore + Parade
    cheers = [sc["start"] + 0.3 for sc in TIMELINE if sc["orig"] in getattr(EP, "CHEERS", ())]
    make_audio(clips, total, a.out, cheers)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{a.out}/frames/%05d.png",
                    "-i", f"{a.out}/mix.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{a.out}/video.mp4"], check=True)
    if validation is not None:
        from validate_video import check_duration
        measured = check_duration(f"{a.out}/video.mp4")
        validation["video"] = dict(status="passed", duration_seconds=measured, maximum_seconds=80)
        with open(f"{a.out}/validation.json", "w", encoding="utf-8") as f:
            json.dump(validation, f, ensure_ascii=False, indent=2)
    json.dump(TIMELINE, open(f"{a.out}/timeline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    pick = [int(total * FPS * k / 12) + 15 for k in range(12)]
    try:
        from PIL import Image
        sheet = Image.new("RGB", (6 * 276, 2 * 486), "#222222")
        for k, f in enumerate(pick):
            fp = f"{a.out}/frames/{min(f, int(total*FPS)-1):05d}.png"
            if os.path.exists(fp):
                im = Image.open(fp).convert("RGB").resize((270, 480))
                sheet.paste(im, ((k % 6) * 276 + 3, (k // 6) * 486 + 3))
        sheet.save(f"{a.out}/kontaktbogen.png")
    except Exception as e:
        print("Kontaktbogen fehlgeschlagen:", e)
    try:
        review_sheets(a.out, total)
    except Exception as e:
        print("::warning::Prüfbogen fehlgeschlagen:", e)
    json.dump(dict(length=total, title=EP.TITLE, hashtags=EP.HASHTAGS, sources=EP.SOURCES,
                   text=" ".join(s for s, _ in EP.SEGMENTS)), open(f"{a.out}/meta.json", "w"), ensure_ascii=False, indent=1)
    shutil.rmtree(f"{a.out}/frames")


def set_wt(ep, tl):
    if hasattr(ep, "WT"):
        for i, sc in enumerate(tl):
            pre = TRANS if i > 0 else 0
            ep.WT[sc["orig"]] = [(w[0] - sc["start"] + pre, w[2]) for w in sc["words"]]


def _init(ep, tl):
    global EP, TIMELINE
    EP = importlib.import_module(ep)
    TIMELINE = tl
    set_wt(EP, tl)


if __name__ == "__main__":
    main()
