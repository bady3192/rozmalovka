"""Генерує озвучення фраз розмальовки у voice/.

Запускається в GitHub Actions (див. .github/workflows/voice.yml).
- Piper (безкоштовно, без ключа): український багатоголосий голос, кожен диктор у своїй папці.
- Azure Neural TTS (необовʼязково): якщо в репозиторії задано секрети AZURE_TTS_KEY і AZURE_TTS_REGION.
Результат: voice/<id>/<номер фрази>.mp3 і voice/index.json.
"""
import json, os, pathlib, subprocess, urllib.request, wave
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
PHRASES = json.loads((ROOT / "tools/phrases.json").read_text(encoding="utf-8"))
OUT = ROOT / "voice"
REV = "r3"          # змінюйте при перегенерації, щоб планшети не брали старі файли з кешу
LEAD_MS = 700       # тиша на початку кожної фрази, мс
import shutil
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(exist_ok=True)
voices = []

def to_mp3(wav, mp3):
    # Початок не обрізаємо: планшет «прокидається» ~0,2–0,3 с і ковтає перші звуки,
    # тому додаємо тишу на початку. Обрізаємо лише тишу в кінці.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", f"areverse,silenceremove=start_periods=1:start_threshold=-60dB,areverse,adelay={LEAD_MS}:all=1,apad=pad_dur=0.1",
                    "-ac", "1", "-ar", "24000", "-b:a", "48k", str(mp3)], check=True)

# ---- Piper ----
PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/uk/uk_UA/ukrainian_tts/medium/uk_UA-ukrainian_tts-medium"
NAMES = {"lada": "Лада", "mykyta": "Микита", "tetiana": "Тетяна"}
try:
    from piper import PiperVoice, SynthesisConfig
    model, cfg = pathlib.Path("/tmp/uk.onnx"), pathlib.Path("/tmp/uk.onnx.json")
    for url, dst in ((PIPER_BASE + ".onnx", model), (PIPER_BASE + ".onnx.json", cfg)):
        if not dst.exists():
            urllib.request.urlretrieve(url, dst)
    voice = PiperVoice.load(str(model), config_path=str(cfg))
    spk = json.loads(cfg.read_text(encoding="utf-8")).get("speaker_id_map") or {"default": 0}
    for name, sid in spk.items():
        vid = "piper-" + name
        d = OUT / vid
        d.mkdir(exist_ok=True)
        for i, text in enumerate(PHRASES):
            wav = pathlib.Path("/tmp/p.wav")
            with wave.open(str(wav), "wb") as w:
                voice.synthesize_wav(text, w, syn_config=SynthesisConfig(speaker_id=sid, length_scale=1.15))
            to_mp3(wav, d / f"{i}-{REV}.mp3")
        voices.append({"id": vid, "name": NAMES.get(name, name)})
        for probe in ("Червоний", "— Червоний", "... Червоний"):
            with wave.open("/tmp/probe.wav", "wb") as w:
                voice.synthesize_wav(probe, w, syn_config=SynthesisConfig(speaker_id=sid, length_scale=1.15))
            with wave.open("/tmp/probe.wav", "rb") as w:
                fr = w.readframes(w.getnframes()); sr = w.getframerate()
            import array
            a = array.array("h", fr); th = 600
            first = next((i for i, x in enumerate(a) if abs(x) > th), 0)
            last = len(a) - next((i for i, x in enumerate(reversed(a)) if abs(x) > th), 0)
            print(f"PROBE {name} {probe!r}: voiced {(last-first)/sr:.3f}s start {first/sr:.3f}s")
        print("piper", name, "ok")
except Exception as e:  # не зупиняємо всю генерацію
    print("Piper failed:", e)

# ---- Azure (необовʼязково) ----
key, region = os.environ.get("AZURE_TTS_KEY"), os.environ.get("AZURE_TTS_REGION")
if key and region:
    for az, nice in (("uk-UA-PolinaNeural", "Поліна"), ("uk-UA-OstapNeural", "Остап")):
        vid = "azure-" + nice.lower()
        d = OUT / vid
        d.mkdir(exist_ok=True)
        try:
            for i, text in enumerate(PHRASES):
                ssml = (f"<speak version='1.0' xml:lang='uk-UA'><voice name='{az}'><prosody rate='-8%' pitch='+5%'>"
                        f"{escape(text)}</prosody></voice></speak>")
                req = urllib.request.Request(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode(),
                    headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                             "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3", "User-Agent": "rozmalovka"})
                raw = pathlib.Path("/tmp/a.mp3")
                raw.write_bytes(urllib.request.urlopen(req).read())
                to_mp3(raw, d / f"{i}-{REV}.mp3")
            voices.insert(0, {"id": vid, "name": nice})
            print("azure", nice, "ok")
        except Exception as e:
            print("Azure failed:", e)

(OUT / "index.json").write_text(json.dumps({"rev": REV, "phrases": PHRASES, "voices": voices}, ensure_ascii=False, indent=1), encoding="utf-8")
print("voices:", [v["id"] for v in voices])
