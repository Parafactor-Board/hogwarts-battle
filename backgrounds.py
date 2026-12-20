"""Store each scene and its attribution together, outside the plugin folder."""

import hashlib
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, PngImagePlugin

from art import text
from locations import PLACES, position
from view import SETTINGS


FOLDER = SETTINGS.parent / "backgrounds"
CURRENT = SETTINGS.with_name("location.json")
RESOLUTION = (1920, 1440)


def path_for(index):
    year, card = position(index)
    return FOLDER / "film" / f"{year+1}-{card+1}.png"


def current():
    try:
        index = json.loads(CURRENT.read_text(encoding="utf-8"))
        if type(index) is int and 0 <= index < len(PLACES):
            return index
    except (OSError, ValueError):
        pass
    return 0


def select(index):
    position(index)
    CURRENT.parent.mkdir(parents=True, exist_ok=True)
    CURRENT.write_text(str(index), encoding="utf-8")


def metadata(path):
    try:
        with Image.open(path) as image:
            data = json.loads(image.info["credit"])
            if isinstance(data, dict) and isinstance(data.get("title"), str):
                return data
    except (OSError, KeyError, TypeError, ValueError, Image.DecompressionBombError):
        pass
    return {}


def matches(index, info):
    place = PLACES[index]
    if info.get("still"):
        return info.get("local") is True and info.get("chosen_for") == place.english
    page = info.get("pageid")
    return (info.get("local") is True or page in place.pages or
            (type(page) is int and page > 0 and info.get("chosen_for") == place.english))


def active(index):
    path = path_for(index)
    info = metadata(path)
    if matches(index, info):
        return path, info
    # Preserve older user imports, but never display or overwrite generic web results.
    old = FOLDER / path.name
    info = metadata(old)
    return (old, info) if info.get("local") is True else (None, {})


def credit(index):
    return active(index)[1]


def missing():
    return [i for i, place in enumerate(PLACES) if place.pages and not credit(i)]


def read(index):
    path, _ = active(index)
    if path is None:
        return None
    try:
        with Image.open(path) as image:
            if image.size == RESOLUTION:
                return image.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        pass
    return None


def fit_photo(image, size=RESOLUTION, preserve=False):
    rgb = image.convert("RGB")
    if rgb.width >= rgb.height and not preserve:
        return ImageOps.fit(rgb, size, Image.Resampling.LANCZOS)
    # Keep tall props and user-supplied widescreen stills whole on the 4:3 display.
    backdrop = ImageOps.fit(rgb, (320, 240)).filter(ImageFilter.GaussianBlur(12)).resize(size)
    foreground = ImageOps.contain(rgb, size, Image.Resampling.LANCZOS)
    backdrop.paste(foreground, ((size[0]-foreground.width)//2, (size[1]-foreground.height)//2))
    return backdrop


def store(index, image, info):
    if not matches(index, info):
        raise ValueError(text("A kép nem ehhez a helyszínhez tartozik.", "Wrong location for this photo."))
    save_png(path_for(index), fit_photo(image), info)


def save_png(path, fitted, info):
    path.parent.mkdir(parents=True, exist_ok=True)
    fitted.info.clear()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_itxt("credit", json.dumps(info, ensure_ascii=False))
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp) / path.name
        fitted.save(pending, pnginfo=metadata, compress_level=2)
        pending.replace(path)


def open_photo(filename):
    with Image.open(filename, formats=("JPEG", "WEBP", "PNG")) as image:
        if image.width * image.height > 45000000:
            raise ValueError(text("Legfeljebb 45 megapixeles kép használható.", "Use an image up to 45 megapixels."))
        return ImageOps.exif_transpose(image)


def import_photo(index, filename):
    store(index, open_photo(filename), {"title": Path(filename).name, "local": True})


def still_folder(index):
    return FOLDER / "stills" / path_for(index).stem


def add_still(index, filename):
    """Keep a local, metadata-free 4:3 copy without changing the active background."""
    picture = fit_photo(open_photo(filename), preserve=True)
    key = hashlib.sha256(picture.tobytes()).hexdigest()
    info = dict(title=Path(filename).name, local=True, still=key, chosen_for=PLACES[index].english)
    path = still_folder(index) / f"{key}.png"
    save_png(path, picture, info)
    return info, picture


def still_path(index, key):
    if not isinstance(key, str) or len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise ValueError(text("Érvénytelen filmkép.", "Invalid still."))
    return still_folder(index) / f"{key}.png"


def stills(index, size, stop):
    for path in sorted(still_folder(index).glob("*.png")):
        if stop.is_set():
            return
        info = metadata(path)
        if info.get("still") != path.stem or not matches(index, info):
            continue
        try:
            picture = open_photo(still_path(index, path.stem))
            yield info, fit_photo(picture, size)
        except (ValueError, OSError, Image.DecompressionBombError):
            continue
