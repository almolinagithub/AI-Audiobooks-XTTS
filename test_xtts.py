from TTS.api import TTS

tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")

tts.tts_to_file(
    text="Ciao. Questo è un test del nuovo sistema audiobook XTTS.",
    speaker_wav="speaker.wav",
    language="it",
    file_path="test.wav"
)

print("Audio creato")
