"""Optional local-only speech adapters. Model paths come from operator settings."""

from pathlib import Path
from .interaction import InteractionError


def transcribe(folder, seconds):
    path = Path(folder).expanduser()
    if not path.is_dir():
        raise InteractionError("Select a local faster-whisper directory.")
    try:
        import sounddevice as sd
        from faster_whisper import WhisperModel
    except ImportError:
        raise InteractionError("Install the arabic speech extra.") from None
    model = WhisperModel(str(path.resolve()), device="cpu", compute_type="int8", local_files_only=True)
    audio = sd.rec(seconds * 16000, samplerate=16000, channels=1, dtype="float32", blocking=True)
    segments, _ = model.transcribe(audio[:, 0], language="ar", beam_size=3, vad_filter=True)
    result = " ".join(s.text.strip() for s in segments).strip()
    if not result:
        raise InteractionError("No speech recognized.")
    return result[:2048]


def speak(path, text):
    voice = Path(path).expanduser()
    if not voice.is_file() or not Path(str(voice) + ".json").is_file():
        raise InteractionError("Select a local Piper .onnx file and matching .onnx.json.")
    try:
        import sounddevice as sd
        from piper import PiperVoice
    except ImportError:
        raise InteractionError("Install the arabic speech extra.") from None
    model = PiperVoice.load(str(voice.resolve()))
    with sd.RawOutputStream(samplerate=model.config.sample_rate, channels=1, dtype="int16") as stream:
        for chunk in model.synthesize(text):
            stream.write(chunk.audio_int16_bytes)
    return "Speech finished."
