"""Baut ein Video: Stimme -> Timing -> Frames (SVG->PNG) -> Ton -> MP4.

python build.py <episode_modul> <ausgabeordner> [--tts piper|gemini|none] [--frames 0,100,...]
"""
import argparse, importlib, json, math, os, re, shutil, subprocess, sys, wave
from multiprocessing import Pool
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from gfx import W, H, FPS, GOLD, ease_out, ease_in_out, clamp, subtitle, ball

TRANS = 0.55
LEAD = 0.25   # Pause vor jedem Satz
TAIL = 0.45   # Pause nach jedem Satz
SR = 24000

EP = None
TIMELINE = None


# ---------------- Stimme ----------------
def tts_piper(text, path, model):
    from piper import PiperVoice
    voice = PiperVoice.load(model)
    with wave.open(path, "wb") as wf:
        try:
            from piper import SynthesisConfig
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=1.06))
        except ImportError:
            voice.synthesize(text, wf, length_scale=1.06)


def tts_gemini(text, path):
    import base64, urllib.request
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": "Sprich wie ein packender, warmer deutscher Fußball-Doku-Erzähler, "
                                              "ruhig, mit Spannung, nicht zu schnell: " + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}}}}
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    data = json.load(urllib.request.urlopen(req, timeout=120))
    pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes(pcm)


def read_wav(path):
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
    if len(nz):
        x = x[max(0, nz[0] - 200): nz[-1] + 400]
    return x


def make_voice(segs, out, mode, model):
    clips = []
    for i, (sub, spoken) in enumerate(segs):
        path = f"{out}/voice_{i:02d}.wav"
        text = spoken or sub
        if mode == "piper":
            tts_piper(text, path, model)
        elif mode == "gemini":
            try:
                tts_gemini(text, path)
            except Exception as e:  # Ersatz
                print("Gemini-TTS fehlgeschlagen, nehme Piper:", e)
                tts_piper(text, path, model)
        if mode == "none":
            clips.append(np.zeros(int(SR * max(2.5, len(text) / 14.5))))
        else:
            clips.append(read_wav(path))
    return clips


# ---------------- Timeline ----------------
def build_timeline(clips, segs):
    tl, t = [], 0.0
    for i, (c, (sub, _)) in enumerate(zip(clips, segs)):
        dur = len(c) / SR
        length = LEAD + dur + TAIL
        words = sub.split()
        weights = [len(w) + 2 for w in words]
        tot = sum(weights)
        wt, acc = [], 0
        for w, k in zip(words, weights):
            s0 = t + LEAD + dur * acc / tot
            acc += k
            wt.append((s0, t + LEAD + dur * acc / tot, w))
        tl.append(dict(start=t, length=length, voice_at=t + LEAD, voice_dur=dur, words=wt))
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
    return EP.SCENES[i](max(0.0, lt), sc["length"] + pre, f"s{i}x")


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
    for sc in TIMELINE[1:]:  # Wisch-Geräusch
        w0 = sc["start"] - TRANS
        m = (t > w0) & (t < w0 + TRANS)
        u = (t[m] - w0) / TRANS
        sfx[m] += lowpass(rng.standard_normal(m.sum()), 2500) * np.sin(np.pi * u) * 1.2
    # Ducking: ~25 dB unter der Stimme, sonst etwas lauter
    venv = np.convolve(np.abs(voice), np.ones(2400) / 2400, mode="same")
    duck = np.where(venv > 0.01, 0.056, 0.16)
    duck = np.convolve(duck, np.ones(4800) / 4800, mode="same")
    mix = voice + sfx / max(1e-6, np.abs(sfx).max()) * duck
    mix = np.clip(mix, -1, 1)[: int(total * SR)]
    with wave.open(f"{out}/mix.wav", "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())


def main():
    global EP, TIMELINE
    ap = argparse.ArgumentParser()
    ap.add_argument("episode"); ap.add_argument("out")
    ap.add_argument("--tts", default="none"); ap.add_argument("--model", default="voices/de_DE-thorsten-high.onnx")
    ap.add_argument("--frames", default=""); ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    EP = importlib.import_module(a.episode)
    os.makedirs(f"{a.out}/frames", exist_ok=True)
    clips = make_voice(EP.SEGMENTS, a.out, a.tts, a.model)
    TIMELINE, total = build_timeline(clips, EP.SEGMENTS)
    print(f"Länge: {total:.1f} s")
    frames = [int(x) for x in a.frames.split(",")] if a.frames else list(range(int(total * FPS)))
    with Pool(a.workers, initializer=_init, initargs=(a.episode, TIMELINE)) as pool:
        for _ in pool.imap_unordered(render_frame, [(f, a.out) for f in frames], chunksize=6):
            pass
    if a.frames:
        return
    # Jubel-Zeitpunkte: Tore + Parade
    cheers = [TIMELINE[i]["start"] + 0.3 for i in (4, 5, 6, 9)]
    make_audio(clips, total, a.out, cheers)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{a.out}/frames/%05d.png",
                    "-i", f"{a.out}/mix.wav", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", f"{a.out}/video.mp4"], check=True)
    pick = [int(total * FPS * k / 12) + 15 for k in range(12)]
    subprocess.run(["montage"] + [f"{a.out}/frames/{f:05d}.png" for f in pick] +
                   ["-tile", "6x2", "-geometry", "270x480+6+6", "-background", "#222", f"{a.out}/kontaktbogen.png"], check=True)
    json.dump(dict(length=total, title=EP.TITLE, hashtags=EP.HASHTAGS, sources=EP.SOURCES,
                   text=" ".join(s for s, _ in EP.SEGMENTS)), open(f"{a.out}/meta.json", "w"), ensure_ascii=False, indent=1)
    shutil.rmtree(f"{a.out}/frames")


def _init(ep, tl):
    global EP, TIMELINE
    EP = importlib.import_module(ep)
    TIMELINE = tl


if __name__ == "__main__":
    main()
