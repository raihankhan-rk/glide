"""Offline streaming ASR. Only the explicit install step connects to Hugging Face."""

from collections import deque
from functools import lru_cache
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
PARAKEET = "https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/47ae16ffe8296c615b38407145d645adf5f9e8c0/"
PARAKEET_FILES = {
    "encoder.int8.onnx": "269c3819b33395c9a85b68afa6378d76cb52ccb2f38cb9e657285c23e0a1ebe8",
    "decoder.int8.onnx": "0222a86147299d4dee90edf95b6d13827edb42ad8b7c9cf0b2582f030937c0b5",
    "joiner.int8.onnx": "cbd02f3696e9944970111fb439d9c3fd365a80374565f13f2b9c7007d253fc98",
    "tokens.txt": "d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d",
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


def has_parakeet():
    return all((DATA / "voice" / "parakeet" / name).is_file() for name in PARAKEET_FILES)


def valid(path, checksum):
    with path.open("rb") as src:
        h = sha256()
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest() == checksum


def install(progress, stop, parakeet=False):
    downloads = [(BASE, path, FILES[key]) for key, path in paths().items()]
    downloads.append((SILERO, DATA / "voice" / VAD, VAD_HASH))
    downloads.extend(
        (WHISPER, DATA / "voice" / name, checksum) for name, checksum in WHISPER_FILES.items()
    )
    if parakeet:
        downloads.extend(
            (PARAKEET, DATA / "voice" / "parakeet" / name, digest)
            for name, digest in PARAKEET_FILES.items()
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


# Accept a standalone name or an explicit greeting. A name in ordinary conversation
# ("ask Milo", "we glide") must not turn the rest of the sentence into a command.
WAKE = re.compile(r"^\s*(?:(?:hey|hay|hi|okay|ok|o k)[,.! ]+)?(?:milo|mylo|glide|glyde)\b[ ,.!?]*")
STOP_WORDS = ("stop", "cancel", "stop glide", "stop milo")


def approval_code(command):
    words = re.findall(r"\w+", command)
    if not words or words[0] != "approve":
        return ""
    digits = dict(zip("one two three four five six seven eight nine".split(), "123456789"))
    return "".join(digits.get(word, word) for word in words[1:])


ALLOW = ("allow", "allow it", "approve", "approved", "go ahead", "confirm", "do it", "yes allow")
DENY = ("deny", "don't", "do not", "reject", "decline", "no", "no don't", "cancel")


def approval_reply(text):
    """An exact spoken answer to an approval card: allow, deny or nothing."""
    words = " ".join(re.findall(r"[\w']+", text.casefold().replace("’", "'")))
    words = words.removeprefix("please ").removesuffix(" please")
    return "allow" if words in ALLOW else "deny" if words in DENY else ""


def wake(text):
    """Return the command that follows the wake phrase, or None when it was not said."""
    match = WAKE.search(text.lower())
    return None if not match else text[match.end() :].strip()


def load(parakeet=False):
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
    if parakeet:
        folder = folder / "parakeet"
        if not all(valid(folder / name, digest) for name, digest in PARAKEET_FILES.items()):
            raise Problem("Repair Parakeet in Voice settings.")
        final = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(folder / "encoder.int8.onnx"),
            decoder=str(folder / "decoder.int8.onnx"),
            joiner=str(folder / "joiner.int8.onnx"),
            tokens=str(folder / "tokens.txt"),
            model_type="nemo_transducer",
            num_threads=2,
        )
        return streaming, final
    final = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=str(folder / "tiny.en-encoder.int8.onnx"),
        decoder=str(folder / "tiny.en-decoder.int8.onnx"),
        tokens=str(folder / "tiny.en-tokens.txt"),
        num_threads=2,
    )
    return streaming, final


@lru_cache(maxsize=8)
def lowpass(rate):
    # Filter before downsampling. Taking every third sample on a 48 kHz
    # microphone otherwise folds frequencies above 8 kHz into the speech band.
    cutoff = 7400 / rate
    taps = np.sinc(2 * cutoff * np.arange(-32, 33)) * np.hamming(65)
    return (taps / taps.sum()).astype(np.float32)


class TestTurn:
    """An isolated turn whose completed utterances go only to the mic test."""

    def __init__(self, report):
        self.report = report


class Decoder:
    def __init__(self, models, emit, turn=None):
        self.recognizer, self.final = models
        self.turn = turn
        self.stream = self.recognizer.create_stream()
        self.emit = emit
        self.previous = ""
        self.rate = None
        self.vad = None
        self.woke = False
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

    def transcribe(self, samples):
        stream = self.final.create_stream()
        stream.accept_waveform(16000, np.pad(samples, (0, 8000)))
        self.final.decode_stream(stream)
        return stream.result.text.strip()

    def resolve(self, text, samples):
        # Compare the selected recognizer's own words before any command shortcuts.
        if isinstance(self.turn, TestTurn):
            return self.transcribe(samples)
        words = self.transcribe(samples).lower().rstrip(".!?")
        if text in STOP_WORDS or wake(text) in STOP_WORDS:
            # Wait for the full utterance between tasks. A streaming "stop"
            # may be the beginning of a request like "stop playback".
            if words.startswith(("stop ", "cancel ")):
                return "milo " + words if wake(text) is not None else words
            if not (wake(words) or "").startswith(("stop ", "cancel ")):
                return text
        if words in STOP_WORDS and wake(text) is not None:
            # The streaming model may have caught the name and only part of
            # "stop". Preserve both the address and the complete stop command.
            return "milo " + words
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
            if rate != 16000 and len(samples):
                samples = self.resample(samples, rate)
            # Phone packets can span more than one speech boundary.
            for offset in range(0, len(samples), 800):
                self.segment(samples[offset : offset + 800])
        else:
            self.partial(samples, rate)

    def resample(self, samples, rate):
        if self.rate != rate:
            self.rate = rate
            self.tail = np.zeros(64, np.float32)
            self.phase = 0
        if rate > 16000:
            joined = np.concatenate((self.tail, samples))
            self.tail = joined[-64:].copy()
            samples = np.convolve(joined, lowpass(rate), "valid")
        # Carry fractional positions across packets, including 44.1 kHz inputs.
        positions = np.arange(self.phase, len(samples) * 16000, rate)
        self.phase += len(positions) * rate - len(samples) * 16000
        if rate % 16000 == 0:
            return samples[positions // 16000]
        return np.interp(positions / 16000, np.arange(len(samples)), samples).astype(np.float32)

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
            clip = np.concatenate(self.chunks)[offset:]
            words = self.resolve(self.previous, clip)
            if isinstance(self.turn, TestTurn):
                self.turn.report(self.turn, words, clip)
            elif words:
                self.woke = wake(words) == ""
                self.emit(words, True)
            self.chunks.clear()
            self.buffered = 0
            self.stream = self.recognizer.create_stream()
            self.previous = ""
        # Retain a short lead-in while waiting, with a hard cap during speech.
        limit = 25 * 16000 if self.vad.is_speech_detected() else 12000
        while self.buffered > limit:
            self.buffered -= len(self.chunks.popleft())

    def pending(self):
        """Audio heard since the last utterance, at 16 kHz."""
        if self.vad is None or not self.chunks:
            return np.zeros(0, np.float32)
        return np.concatenate(self.chunks)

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
    heard = None  # the turn that ended on a bare wake phrase
    decoder = Decoder(recognizer, deliver, current)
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
            now = mode()
            if now != current:
                # Do not carry speech heard in the background into a manual request.
                # After a bare wake phrase, the request has often already started.
                carry = decoder.pending() if decoder.woke else None
                heard = current if decoder.woke else None
                current = now
                decoder = Decoder(recognizer, deliver, current)
                if carry is not None and len(carry):
                    decoder.feed(carry, 16000)
            if active is heard:
                active = current
            if active != current:
                continue
            volume(min(1.0, float(np.sqrt(np.mean(samples**2))) * 12))
            decoder.feed(samples, rate)
