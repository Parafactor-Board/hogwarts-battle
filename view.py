"""Keep the mat's size relative to the usable screen, independent of TV resolution."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


ROOT = Path(os.getenv("KERET_ROOT") or Path(__file__).resolve().parents[2])
SETTINGS = ROOT / "userdata" / "hogwarts-battle" / "display.json"
MIN_ZOOM, MAX_ZOOM = 15, 250


def clamp(value, low, high):
    return max(low, min(high, value))


@dataclass
class View:
    zoom: int = 100
    # Fraction of the free space (or of the cropped area) to the left and above.
    x: float = 0.5
    y: float = 0.5

    def layout(self, width, height, artwork=(2560, 1440)):
        aw, ah = artwork
        scale = min(width / aw, height / ah) * self.zoom / 100
        return scale, (width - aw*scale)*self.x, (height - ah*scale)*self.y

    def move(self, width, height, dx, dy, artwork=(2560, 1440)):
        scale, left, top = self.layout(width, height, artwork)
        gap_x, gap_y = width - artwork[0]*scale, height - artwork[1]*scale
        if abs(gap_x) >= 1:
            self.x = clamp((left+dx)/gap_x, 0, 1)
        if abs(gap_y) >= 1:
            self.y = clamp((top+dy)/gap_y, 0, 1)

    def resize(self, delta):
        zoom = clamp(self.zoom + delta, MIN_ZOOM, MAX_ZOOM)
        if (zoom-100)*(self.zoom-100) <= 0:
            self.x = self.y = 0.5
        self.zoom = zoom

    @classmethod
    def load(cls, path=SETTINGS):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(clamp(int(data["zoom"]), MIN_ZOOM, MAX_ZOOM),
                       clamp(float(data["x"]), 0, 1), clamp(float(data["y"]), 0, 1))
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            return cls()

    def save(self, path=SETTINGS):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self)), encoding="utf-8")
