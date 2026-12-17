"""Echo routines remember visual targets and replace typed values with live slots."""

import base64
from dataclasses import dataclass, replace
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np
from platformdirs import user_data_path

from .actions import Action, POINTER, Problem

DATA = user_data_path("Glide", appauthor=False)


def write_local(path: Path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(value, file, ensure_ascii=False)
            file.close()
            temporary.replace(path)
        finally:
            file.close()
            temporary.unlink(missing_ok=True)


def canvas(frame):
    height, width = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    if width <= 1440:
        return gray
    return cv2.resize(gray, (1440, round(height * 1440 / width)), interpolation=cv2.INTER_AREA)


def patch(image, x, y):
    height, width = image.shape
    cx, cy = round((width - 1) * x / 1000), round((height - 1) * y / 1000)
    left, top = max(cx - 48, 0), max(cy - 24, 0)
    tile = image[top : cy + 24, left : cx + 48]
    # A NumPy view would retain the entire screen behind each learned target.
    return tile.copy(), cx - left, cy - top


@dataclass
class Anchor:
    tile: np.ndarray
    dx: int
    dy: int

    def locate(self, image):
        h, w = self.tile.shape
        if h > image.shape[0] or w > image.shape[1] or self.tile.std() < 8:
            raise Problem("Echo needs a more distinctive target. Teach this step again.")
        scores = cv2.matchTemplate(image, self.tile, cv2.TM_CCOEFF_NORMED)
        _, peak, _, (x, y) = cv2.minMaxLoc(scores)
        scores[max(y - 9, 0) : y + 10, max(x - 9, 0) : x + 10] = -1
        if peak < 0.90 or scores.max() > peak - 0.06:
            raise Problem("Echo paused. The original target is missing or ambiguous.")
        return round(1000 * (x + self.dx) / (image.shape[1] - 1)), round(
            1000 * (y + self.dy) / (image.shape[0] - 1)
        )

    def data(self):
        png = cv2.imencode(".png", self.tile)[1]
        return [base64.b64encode(png).decode(), self.dx, self.dy]


@dataclass
class Step:
    action: Action
    anchors: list[Anchor]

    @classmethod
    def learn(cls, action, frame):
        anchors = []
        if action.kind in POINTER:
            image = canvas(frame)
            anchors.append(Anchor(*patch(image, action.x, action.y)))
            if action.kind == "drag":
                anchors.append(Anchor(*patch(image, action.x2, action.y2)))
        if action.kind == "type":
            action = Action("type", "{input}")
        # A label that needs approval is kept so replay asks again.
        if action.kind not in ("key", "type", "open") and not action.review():
            action = replace(action, text="")
        return cls(action, anchors)

    def resolve(self, frame):
        if self.action.kind not in POINTER:
            return self.action
        image = canvas(frame)
        x, y = self.anchors[0].locate(image)
        if self.action.kind == "drag":
            x2, y2 = self.anchors[1].locate(image)
            return replace(self.action, x=x, y=y, x2=x2, y2=y2)
        return replace(self.action, x=x, y=y)

    def data(self):
        return {"action": self.action.data(), "targets": [a.data() for a in self.anchors]}

    @classmethod
    def load(cls, row):
        anchors = []
        for encoded, dx, dy in row["targets"]:
            raw = np.frombuffer(base64.b64decode(encoded), np.uint8)
            tile = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)
            if tile is None or tile.shape[0] > 48 or tile.shape[1] > 96:
                raise ValueError
            anchors.append(Anchor(tile, dx, dy))
        return cls(Action.parse(row["action"]), anchors)


def load_library(path=DATA / "echo.json"):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf8"))
        return {name: [Step.load(row) for row in rows] for name, rows in data.items()}
    except (OSError, ValueError, TypeError, AttributeError, KeyError, cv2.error, Problem) as exc:
        raise Problem("Could not read the Echo library. Check your local data folder.") from exc


def save_library(library, path=DATA / "echo.json"):
    write_local(path, {name: [step.data() for step in steps] for name, steps in library.items()})
