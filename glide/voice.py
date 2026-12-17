"""Offline streaming ASR. Only the explicit install step connects to Hugging Face."""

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


def paths():
    return {
        key: DATA
        / "voice"
        / ("tokens.txt" if key == "tokens" else f"{key}-epoch-99-avg-1-chunk-16-left-128.int8.onnx")
        for key in FILES
    }


def available():
    return all(path.is_file() for path in paths().values())


def valid(path, checksum):
    with path.open("rb") as src:
        h = sha256()
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest() == checksum


def install(progress, stop):
    for key, path in paths().items():
        if path.is_file() and valid(path, FILES[key]):
            continue
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as dest:
            temp = Path(dest.name)
            try:
                with httpx.stream(
                    "GET", BASE + path.name, follow_redirects=True, timeout=60, trust_env=False
                ) as response:
                    response.raise_for_status()
                    for block in response.iter_bytes(1024 * 1024):
                        if stop.is_set():
                            return
                        dest.write(block)
                        progress(f"Voice {key}   ·   {dest.tell() / 1e6:.1f} MB")
                dest.close()
                if not valid(temp, FILES[key]):
                    raise Problem("Voice file checksum failed. Retry the download.")
                temp.replace(path)
            finally:
                dest.close()
                temp.unlink(missing_ok=True)


# The recogniser hears "hey" as hay, haig and worse, but gets "glide" right. So the phrase is
# "glide" as the first or second word of an utterance, whatever the word before it was.
WAKE = re.compile(r"^(?:o k |\w+ )?(?:glide|glyde)\b[ ,.!?]*")


def wake(text):
    """Return the command that follows the wake phrase, or None when it was not said."""
    match = WAKE.search(text.lower())
    return None if not match else text[match.end() :].strip()


def load():
    import sherpa_onnx

    files = paths()
    if not all(valid(path, FILES[key]) for key, path in files.items()):
        raise Problem("Repair the voice download in Settings.")
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        **{k: str(p) for k, p in files.items()},
        num_threads=1,
        enable_endpoint_detection=True,
        rule2_min_trailing_silence=0.48,
        rule3_min_utterance_length=25,
    )


class Decoder:
    def __init__(self, recognizer, emit):
        self.recognizer = recognizer
        self.stream = recognizer.create_stream()
        self.emit = emit
        self.previous = ""

    def feed(self, samples, rate):
        self.stream.accept_waveform(rate, samples)
        while self.recognizer.is_ready(self.stream):
            self.recognizer.decode_stream(self.stream)
            text = self.recognizer.get_result(self.stream).strip().lower()
            end = self.recognizer.is_endpoint(self.stream)
            if text and (text != self.previous or end):
                self.emit(text, end)
            self.previous = text
            if end:
                self.recognizer.reset(self.stream)
                self.previous = ""


def listen(recognizer, emit, volume, stop):
    import sounddevice as sd

    queue = Queue(maxsize=35)

    def receive(indata, frames, clock, status):
        try:
            queue.put_nowait(indata[:, 0].copy())
        except Full:
            pass

    decoder = Decoder(recognizer, emit)
    rate = int(sd.query_devices(kind="input")["default_samplerate"])
    with sd.InputStream(
        channels=1, dtype="float32", callback=receive, samplerate=rate, blocksize=rate // 20
    ) as stream:
        while not stop.is_set():
            if not stream.active:
                raise Problem("Microphone disconnected.")
            try:
                samples = queue.get(timeout=0.15)
            except Empty:
                continue
            volume(min(1.0, float(np.sqrt(np.mean(samples**2))) * 12))
            decoder.feed(samples, rate)
