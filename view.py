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
    rotation: int = 0  # Clockwise degrees, in quarter turns.

    def rotate(self, clockwise=True):
        self.rotation = (self.rotation + (90 if clockwise else -90)) % 360
        self.x, self.y = (1-self.y, self.x) if clockwise else (self.y, 1-self.x)

    def oriented_size(self, size):
        return size[::-1] if self.rotation in (90, 270) else size

    def point(self, x, y, artwork):
        """Map artwork coordinates into the rotated frame before scaling and panning."""
        w, h = artwork
        if self.rotation == 90:
            return h-y, x
        if self.rotation == 180:
            return w-x, h-y
        if self.rotation == 270:
            return y, w-x
        return x, y

    def orient(self, image):
        return image.rotate(-self.rotation, expand=True) if self.rotation else image

    def layout(self, width, height, artwork=(2560, 1440)):
        aw, ah = self.oriented_size(artwork)
        scale = min(width / aw, height / ah) * self.zoom / 100
        return scale, (width - aw*scale)*self.x, (height - ah*scale)*self.y

    def move(self, width, height, dx, dy, artwork=(2560, 1440)):
        scale, left, top = self.layout(width, height, artwork)
        aw, ah = self.oriented_size(artwork)
        gap_x, gap_y = width - aw*scale, height - ah*scale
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
            rotation = data.get("rotation", 0) if isinstance(data, dict) else 0
            if type(rotation) is not int or rotation not in (0, 90, 180, 270):
                rotation = 0
            return cls(clamp(int(data["zoom"]), MIN_ZOOM, MAX_ZOOM),
                       clamp(float(data["x"]), 0, 1), clamp(float(data["y"]), 0, 1), rotation)
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            return cls()

    def save(self, path=SETTINGS):
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        if not self.rotation:
            del data["rotation"]  # Keep unrotated views portable to earlier launchers.
        path.write_text(json.dumps(data), encoding="utf-8")
