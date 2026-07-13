from pathlib import Path
from uuid import uuid4

import requests

from django.conf import settings


# URL of the persistent Piper HTTP server.
#
# - In production (the VPS), this is the systemd-managed
#   piper-tts.service running at 127.0.0.1:5000, only
#   reachable from this same machine.
# - In local development, run the equivalent command by hand:
#     python -m piper.http_server -m en_US-amy-medium \
#         --data-dir <path to your existing models/piper folder>
#
# Override via settings.PIPER_TTS_URL if you ever need to point
# at a different host (e.g. Piper running on its own machine).
PIPER_TTS_URL = getattr(
    settings,
    "PIPER_TTS_URL",
    "http://127.0.0.1:5000",
)


def generate_speech(text, voice=None):
    """
    voice: optional Piper voice model name (e.g.
    "en_US-ryan-medium"). If omitted, Piper uses whichever
    voice it was started with (-m <VOICE>). The server caches
    each additional voice the first time it's requested, so
    passing a different voice per user does not require
    running multiple server processes.
    """

    audio_dir = (
        Path(settings.BASE_DIR)
        / "media"
        / "audio"
    )

    audio_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = f"{uuid4()}.wav"

    output_file = (
        audio_dir
        / filename
    )

    payload = {"text": text}

    if voice:
        payload["voice"] = voice

    # A network call to an already-running, already-warm
    # Piper process -- no subprocess spawn, no reloading the
    # voice model on every request.
    response = requests.post(
        PIPER_TTS_URL,
        json=payload,
        timeout=30,
    )

    response.raise_for_status()

    output_file.write_bytes(
        response.content
    )

    return (
        f"/media/audio/{filename}"
    )