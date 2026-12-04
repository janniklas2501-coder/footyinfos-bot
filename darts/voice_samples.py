"""Stimmproben für Daily Checkout 180 erzeugen: python darts/voice_samples.py Fenrir Puck ..."""
import base64, json, os, subprocess, sys, time, urllib.request, urllib.error, wave

MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
STYLE = os.environ["TTS_STYLE"]
TEXT = ("One hundred and seventy to win – the Big Fish! Treble twenty … treble twenty … and the bullseye! "
        "Unbelievable! The Ally Pally is on its feet! What about you? Did you see that coming? Tell us in the comments!")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stimmen")


def tts(voice, path):
    body = {"contents": [{"parts": [{"text": STYLE + TEXT}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    for model in MODELS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                             data=json.dumps(body).encode(),
                                             headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
                data = json.load(urllib.request.urlopen(req, timeout=300))
                pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                with wave.open(path, "wb") as wf:
                    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes(pcm)
                return model
            except urllib.error.HTTPError as e:
                print(voice, model, e.code, e.read()[:200])
                if e.code in (400, 404):
                    break
                time.sleep(20 * (attempt + 1))
            except (KeyError, IndexError) as e:
                print(voice, model, "keine Audiodaten"); time.sleep(10)
    return None


os.makedirs(OUT, exist_ok=True)
for v in sys.argv[1:]:
    wav = f"{OUT}/{v}.wav"
    m = tts(v, wav)
    if m:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-b:a", "96k", f"{OUT}/stimme_{v}.mp3"], check=True)
        os.remove(wav)
        print("OK", v, m)
    time.sleep(8)
