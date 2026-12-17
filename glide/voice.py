"""Offline streaming ASR. Only the explicit install step connects to Hugging Face."""

from collections import deque
from hashlib import sha256
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from queue import Empty, Queue, Full

import httpx
import numpy as np

from .actions import Problem
from .echo import DATA

BASE = "https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-en-2023-06-26/resolve/672fbf1b30579d6585301139bb363f42a0ad4a24/"
FILES = {
    "encoder": "563fde436d16cf7607cf408cd6b30909819d03162652ef389c2450ced3f45ac1",
    "decoder": "98da299f471e38bb4e1a8df579b8cc9122d6039576a77e357b3c60f17dd83b02",
    "joiner": "d944208d660d67c8d72cd2acaeac971fa5ceb8c80e76c1968148846fedd6e297",
    "tokens": "49e3c2646595fd907228b3c6787069658f67b17377c60aeb8619c4551b2316fb",
}
WHISPER = "https://huggingface.co/csukuangfj/sherpa-onnx-whisper-tiny.en/resolve/d026532c022fa99fd789d6b32446a1df7b6bfc43/"
SILERO = "https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/"
VAD = "silero_vad.onnx"
VAD_HASH = "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f"
WHISPER_FILES = {
    "tiny.en-encoder.int8.onnx": "0ce578b827c94a961aacb8fa14b02f096504b337e5c94be37c36238cbe3e8bc6",
    "tiny.en-decoder.int8.onnx": "06c0e6ff6348d427e51839219d1c886c18cfdf411e629e33f5e1679bff9c1527",
    "tiny.en-tokens.txt": "306cd27f03c1a714eca7108e03d66b7dc042abe8c258b44c199a7ed9838dd930",
}


def paths():
    return {
        key: DATA
        / "voice"
        / ("tokens.txt" if key == "tokens" else f"{key}-epoch-99-avg-1-chunk-16-left-128.int8.onnx")
        for key in FILES
    }


def available():
    return all(path.is_file() for path in paths().values())


def upgraded():
    return all((DATA / "voice" / name).is_file() for name in (*WHISPER_FILES, VAD))


def valid(path, checksum):
    with path.open("rb") as src:
        h = sha256()
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest() == checksum


def install(progress, stop):
    downloads = [(BASE, path, FILES[key]) for key, path in paths().items()]
    downloads.append((SILERO, DATA / "voice" / VAD, VAD_HASH))
    downloads.extend(
        (WHISPER, DATA / "voice" / name, checksum) for name, checksum in WHISPER_FILES.items()
    )
    for base, path, checksum in downloads:
        if path.is_file() and valid(path, checksum):
            continue
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as dest:
            temp = Path(dest.name)
            try:
                with httpx.stream(
                    "GET", base + path.name, follow_redirects=True, timeout=60, trust_env=False
                ) as response:
                    response.raise_for_status()
                    for block in response.iter_bytes(1024 * 1024):
                        if stop.is_set():
                            return
                        dest.write(block)
                        progress(f"{path.name.split('-')[0]}   ·   {dest.tell() / 1e6:.1f} MB")
                dest.close()
                if not valid(temp, checksum):
                    raise Problem("Voice file checksum failed. Retry the download.")
                temp.replace(path)
            finally:
                dest.close()
                temp.unlink(missing_ok=True)


# The recogniser hears "hey" as hay, haig and worse, but gets "glide" right. So the phrase is
# "glide" as the first or second word of an utterance, whatever the word before it was.
WAKE = re.compile(r"^(?:o k |\w+,? )?(?:glide|glyde)\b[ ,.!?]*")


def wake(text):
    """Return the command that follows the wake phrase, or None when it was not said."""
    match = WAKE.search(text.lower())
    return None if not match else text[match.end() :].strip()


def load():
    import sherpa_onnx

    files = paths()
    if not all(valid(path, FILES[key]) for key, path in files.items()):
        raise Problem("Repair the voice download in Settings.")
    streaming = sherpa_onnx.OnlineRecognizer.from_transducer(
        **{k: str(p) for k, p in files.items()},
        num_threads=1,
        enable_endpoint_detection=True,
        rule2_min_trailing_silence=0.48,
        rule3_min_utterance_length=25,
    )
    if not upgraded():
        return streaming, None
    folder = DATA / "voice"
    if not valid(folder / VAD, VAD_HASH) or not all(
        valid(folder / name, digest) for name, digest in WHISPER_FILES.items()
    ):
        raise Problem("Repair the voice download in Settings.")
    final = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(folder / "tiny.en-encoder.int8.onnx"),
        decoder=str(folder / "tiny.en-decoder.int8.onnx"),
        tokens=str(folder / "tiny.en-tokens.txt"),
        num_threads=2,
    )
    return streaming, final


class Decoder:
    def __init__(self, models, emit):
        self.recognizer, self.final = models
        self.stream = self.recognizer.create_stream()
        self.emit = emit
        self.previous = ""
        self.vad = None
        if self.final:
            import sherpa_onnx

            config = sherpa_onnx.VadModelConfig(
                silero_vad=sherpa_onnx.SileroVadModelConfig(
                    model=str(DATA / "voice" / VAD),
                    min_silence_duration=0.30,
                    min_speech_duration=0.12,
                )
            )
            self.vad = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=30)
            self.chunks = deque()
            self.buffered = 0
            self.received = 0

    def resolve(self, text, samples):
        # Keep streaming stop commands immediate. A second local pass over just this
        # utterance recognises names the streaming model often spells phonetically.
        if text in ("stop", "cancel", "stop glide"):
            return text
        stream = self.final.create_stream()
        stream.accept_waveform(16000, np.pad(samples, (0, 8000)))
        self.final.decode_stream(stream)
        words = stream.result.text.strip().lower().rstrip(".!?")
        if not words or words.startswith(("[", "(")):
            return text
        repeated = re.fullmatch(r"(.{2,50}?)(?:[. ,]+\1)+", words)
        if repeated:
            words = repeated[1]
        elif re.search(r"\b(.{2,50}?)\b(?:[. ,]+\1\b){2}", words):
            return text
        # The streaming model often hears the wake phrase better than Whisper.
        if wake(words) is None:
            match = re.match(r"^(?:hey,? )?clyde\b[ ,.!?]*", words)
            if match and wake(text) is None:
                # Silero can finish before the streaming recogniser catches up.
                self.stream.accept_waveform(16000, np.zeros(9600, np.float32))
                while self.recognizer.is_ready(self.stream):
                    self.recognizer.decode_stream(self.stream)
                text = self.recognizer.get_result(self.stream).strip().lower()
            if wake(text) is not None:
                return ("glide " + words[match.end() :]).strip() if match else text
        return words

    def feed(self, samples, rate):
        if self.vad:
            if rate != 16000:
                samples = np.interp(
                    np.arange(0, len(samples), rate / 16000), np.arange(len(samples)), samples
                ).astype(np.float32)
            # Phone packets can span more than one speech boundary.
            for offset in range(0, len(samples), 800):
                self.segment(samples[offset : offset + 800])
        else:
            self.partial(samples, rate)

    def segment(self, samples):
        self.partial(samples, 16000)
        self.chunks.append(samples)
        self.received += len(samples)
        self.buffered += len(samples)
        self.vad.accept_waveform(samples)
        if not self.vad.empty():
            # Include the quarter-second before detection so short names keep
            # their initial consonants. Never include the preceding request.
            start = self.vad.front.start - 4000
            self.vad.pop()
            offset = max(0, start - (self.received - self.buffered))
            words = self.resolve(self.previous, np.concatenate(self.chunks)[offset:])
            if words:
                self.emit(words, True)
            self.chunks.clear()
            self.buffered = 0
            self.stream = self.recognizer.create_stream()
            self.previous = ""
        # Retain a short lead-in while waiting, with a hard cap during speech.
        limit = 25 * 16000 if self.vad.is_speech_detected() else 12000
        while self.buffered > limit:
            self.buffered -= len(self.chunks.popleft())

    def partial(self, samples, rate):
        self.stream.accept_waveform(rate, samples)
        while self.recognizer.is_ready(self.stream):
            self.recognizer.decode_stream(self.stream)
            text = self.recognizer.get_result(self.stream).strip().lower()
            end = self.recognizer.is_endpoint(self.stream)
            final = end and self.vad is None
            if text and (text != self.previous or final):
                self.emit(text, final)
            self.previous = text
            if end and (self.vad is None or not self.vad.is_speech_detected()):
                self.recognizer.reset(self.stream)
                self.previous = ""


def listen(recognizer, emit, volume, stop, mode):
    import sounddevice as sd

    queue = Queue(maxsize=35)

    def receive(indata, frames, clock, status):
        try:
            queue.put_nowait((mode(), indata[:, 0].copy()))
        except Full:
            pass

    def deliver(text, final):
        emit(current, text, final)

    current = mode()
    decoder = Decoder(recognizer, deliver)
    rate = int(sd.query_devices(kind="input")["default_samplerate"])
    with sd.InputStream(
        channels=1, dtype="float32", callback=receive, samplerate=rate, blocksize=rate // 20
    ) as stream:
        while not stop.is_set():
            if not stream.active:
                raise Problem("Microphone disconnected.")
            try:
                active, samples = queue.get(timeout=0.15)
            except Empty:
                continue
            if active != mode():
                continue
            if active != current:
                # Do not carry speech heard in the background into a manual request.
                current = active
                decoder = Decoder(recognizer, deliver)
            volume(min(1.0, float(np.sqrt(np.mean(samples**2))) * 12))
            decoder.feed(samples, rate)
