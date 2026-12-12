import os
import requests
from dotenv import load_dotenv

load_dotenv()

BASE = "https://api.vachana.ai"
KEY = os.getenv("GNANI_API_KEY", "")
HEADERS = {"X-API-Key-ID": KEY}


def _check(r):
    if not r.ok:
        raise RuntimeError(f"Gnani API error {r.status_code}: {r.text[:300]}")


def transcribe(audio_path, language_code="indic-auto"):
    with open(audio_path, "rb") as f:
        r = requests.post(
            f"{BASE}/stt/v3",
            headers=HEADERS,
            files={"audio_file": (os.path.basename(audio_path), f)},
            data={
                "model": "prisma-v3.0",
                "language_code": language_code,
                "format": "transcribe",
            },
            timeout=60,
        )
    _check(r)
    body = r.json()
    return body.get("transcript", ""), body.get("detected_language_code", "hi-IN")


def speak(text, language="hi-IN", voice="Shivani"):
    r = requests.post(
        f"{BASE}/api/v1/tts/inference",
        headers={**HEADERS, "Content-Type": "application/json"},
        json={
            "text": text,
            "voice": voice,
            "model": "timbre-v3.0",
            "language": language,
            "speed": 1.0,
            "audio_config": {
                "sample_rate": 24000,
                "num_channels": 1,
                "sample_width": 2,
                "encoding": "linear_pcm",
                "container": "wav",
            },
        },
        timeout=60,
    )
    _check(r)
    return r.content


def ask_llm(system_prompt, user_text):
    r = requests.post(
        f"{BASE}/v1/chat/completions",
        headers=HEADERS,
        json={
            "model": "evon-v3.5",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            "reasoning_effort": "none",
            "max_tokens": 400,
        },
        timeout=60,
    )
    _check(r)
    return r.json()["choices"][0]["message"]["content"]