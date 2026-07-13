# Fixed set of counsellor personas. One is assigned at random
# to each user when their account is created (see signals.py),
# and stays with them for as long as the account exists.
#
# voice_model must match a voice available in your Piper
# --data-dir (both locally and on the production server) --
# see deploy/piper-tts.service for the download commands.

ASSISTANT_PERSONAS = [
    {
        "name": "Ivan",
        "voice_model": "en_US-ryan-medium",
    },
    {
        "name": "Maryanne",
        "voice_model": "en_US-amy-medium",
    },
    {
        "name": "Grace",
        "voice_model": "en_US-kristin-medium",
    },
]