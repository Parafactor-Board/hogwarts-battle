"""Commons photos: catalogued choices for automation, plus title matches for manual review."""

import hashlib
import html
import io
import json
import re
import ssl
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.error import HTTPError

import truststore
from PIL import Image, ImageOps

from art import text
from view import SETTINGS


MODEL_DIR = SETTINGS.parent / "clip"
MODEL = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/"
FILES = {
    "tokenizer.json": (2224119, "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd"),
    "onnx/text_model_quantized.onnx": (64504507, "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a"),
    "onnx/vision_model_quantized.onnx": (89117001, "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"),
}
API = "https://commons.wikimedia.org/w/api.php?"
AGENT = "ParaFactorBoard/1.0 (https://github.com/Parafactor-Board/board; tabletop scenery)"
TLS = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


class Cancelled(Exception):
    pass


def check(stop):
    if stop.is_set():
        raise Cancelled()


def fetch(url, limit, stop, progress=None):
    check(stop)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, context=TLS, timeout=25) as response:
        data = bytearray()
        while chunk := response.read(256 * 1024):
            check(stop)
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError(text("Túl nagy letöltés", "Download too large"))
            if progress:
                progress(len(data))
    return data


def model_cached():
    return all((MODEL_DIR / name).is_file() and (MODEL_DIR / name).stat().st_size == size
               for name, (size, _) in FILES.items())


def install_model(stop, report):
    for name, (size, checksum) in FILES.items():
        check(stop)
        path = MODEL_DIR / name
        if path.is_file() and path.stat().st_size == size:
            with path.open("rb") as cached:
                if hashlib.file_digest(cached, "sha256").hexdigest() == checksum:
                    continue
        data = fetch(MODEL+name, size, stop,
                     lambda n: report(f"CLIP · {path.stem} · {n*100//size}%"))
        if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(text("Hibás modellfájl", "Invalid model file"))
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            pending = Path(folder) / path.name
            pending.write_bytes(data)
            pending.replace(path)


class Clip:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        self.embeddings = {}
        self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2

        def session(name):
            return ort.InferenceSession(str(MODEL_DIR / f"onnx/{name}_model_quantized.onnx"),
                                        options, providers=["CPUExecutionProvider"])

        self.language = session("text")
        self.vision = session("vision")

    def unit(self, vector):
        return vector / max(1e-8, self.np.linalg.norm(vector))

    def embedding(self, phrase):
        if phrase in self.embeddings:
            return self.embeddings[phrase]
        ids = self.np.array([self.tokenizer.encode(phrase).ids], dtype="int64")
        inputs = {"input_ids": ids, "attention_mask": self.np.ones_like(ids)}
        args = {i.name: inputs[i.name] for i in self.language.get_inputs()}
        vector = self.unit(self.language.run(["text_embeds"], args)[0][0])
        self.embeddings[phrase] = vector
        return vector

    def score(self, image):
        np = self.np
        rgb = ImageOps.fit(image, (224, 224), Image.Resampling.BICUBIC)
        array = np.asarray(rgb, dtype=np.float32) / 255
        array -= (0.48145466, 0.4578275, 0.40821073)
        array /= (0.26862954, 0.26130258, 0.27577711)
        pixels = array.transpose(2, 0, 1)[None]
        features = self.unit(self.vision.run(["image_embeds"], {"pixel_values": pixels})[0][0])
        target = self.embedding("a clear unobstructed wide view of a film set, movie prop or filming location")
        avoid = self.embedding("a tourist crowd, portrait, text, sign, logo, watermark or poster")
        return float(features @ (target - 0.45*avoid))


def photo(url, stop, thumbnail=False):
    uri = urllib.parse.urlsplit(url)
    if uri.scheme != "https" or uri.netloc not in ("upload.wikimedia.org", "thumb.wikimedia.org"):
        raise ValueError("Wikimedia URL")
    raw = fetch(url, (3 if thumbnail else 25)*1024**2, stop)
    with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as image:
        if image.width * image.height > 45000000:
            raise ValueError("45 MP")
        image.draft("RGB", (1920, 1440))
        return ImageOps.exif_transpose(image).convert("RGB")


def candidate(page):
    info = (page.get("imageinfo") or [{}])[0]
    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
        return None
    w, h = info["width"], info["height"]
    if min(w, h) < 720 or max(w, h) < 1024 or w*h > 45000000 or info["size"] > 25*1024**2:
        return None
    metadata = info.get("extmetadata", {})

    def field(key):
        return html.unescape(re.sub("<[^>]+>", "", metadata.get(key, {}).get("value", ""))).strip()

    license_name, author = field("LicenseShortName"), field("Artist")
    if not re.fullmatch(r"Public domain|CC0(?: 1\.0)?|CC BY(?:-SA)? [1-4]\.[05]", license_name):
        return None
    if license_name.startswith("CC BY") and (not author or not field("LicenseUrl")):
        return None
    title = page["title"].removeprefix("File:")
    if re.search(r"\b(portrait|diagram|map|logo|poster|cosplay|selfie|drawing)\b", title, re.I):
        return None
    return dict(pageid=page["pageid"], title=title, author=author, license=license_name, license_url=field("LicenseUrl"),
                source=info["descriptionurl"], url=info["url"], thumb=info.get("thumburl"),
                fit=abs(w/h - 4/3) + (0.3 if w < 1920 else 0))


def query_files(stop, **selection):
    params = dict(action="query", format="json", formatversion=2,
                  prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=330,
                  iiextmetadatafilter="LicenseShortName|Artist|LicenseUrl", **selection)
    if "generator" in selection:
        params["iiextmetadatafilter"] += "|ImageDescription"
    data = json.loads(fetch(API + urllib.parse.urlencode(params), 2500000, stop))
    if "error" in data:
        if data["error"].get("code") == "cirrussearch-too-busy-error":
            raise ValueError(text("A Commons keresője túlterhelt.", "Commons search is busy."))
        raise ValueError(data["error"].get("info", "Wikimedia Commons"))
    return [page for page in data.get("query", {}).get("pages", [])
            if page.get("ns") == 6 and isinstance(page.get("pageid"), int)]


def candidates(place, stop):
    if not place.pages:
        return []
    pages = query_files(stop, pageids="|".join(map(str, place.pages)))
    files = (page for page in pages if page["pageid"] in place.pages)
    return sorted(filter(None, map(candidate, files)), key=lambda item: item["fit"])


def title_matches(place, stop):
    term = {"Hogsmeade Village": "Hogsmeade", "Graveyard": "Riddle's grave",
            "Azkaban": "Azkaban prison"}.get(place.english, place.english)
    # The filename index stays available when the full-text search service is busy.
    pages = query_files(stop, generator="allpages", gapnamespace=6, gapprefix=term, gaplimit=24)
    if not pages:
        query = f'intitle:"{term}" "Harry Potter" "studio" -"Universal Studios"'
        pages = query_files(stop, generator="search", gsrsearch=query, gsrnamespace=6, gsrlimit=16)
    for page in pages:
        title = page["title"].replace("_", " ").replace("’", "'")
        if not re.search(rf"\b{re.escape(term)}\b", title, re.I):
            continue
        meta = (page.get("imageinfo") or [{}])[0].get("extmetadata", {})
        description = meta.get("ImageDescription", {}).get("value", "")
        context = title + " " + html.unescape(re.sub("<[^>]+>", "", description))
        if not re.search(r"Making of Harry Potter|Warner Bro|Leavesden|Harry Potter Studio|London studio|"
                         r"Studio Tour London", context, re.I):
            continue
        if re.search(r"Universal Studios|Orlando|theme park|video game|Hogwarts Legacy|"
                     r"screenshot|film still|screencap|fan art|Lego", context, re.I):
            continue
        item = candidate(page)
        if item:
            yield item


def gallery(place, stop):
    """Stream previews only. A failed thumbnail must not hide the other results."""
    seen = set()
    errors = []
    for source in (candidates, title_matches):
        check(stop)
        try:
            for item in source(place, stop):
                check(stop)
                if item["pageid"] in seen or not item.get("thumb"):
                    continue
                try:
                    preview = photo(item["thumb"], stop, True)
                except (OSError, ValueError, Image.DecompressionBombError) as error:
                    if isinstance(error, HTTPError) and error.code in (401, 403, 429):
                        raise
                    errors.append(error)
                    continue
                seen.add(item["pageid"])
                yield item, preview
                if len(seen) == 12:
                    return
        except (OSError, ValueError) as error:
            if isinstance(error, HTTPError) and error.code in (401, 403, 429):
                raise
            errors.append(error)
    if errors:
        raise errors[-1]


def download_photo(item, stop):
    image = photo(item["url"], stop)
    check(stop)
    credit = {k: item[k] for k in ("pageid", "title", "author", "license", "license_url", "source")}
    return image, credit


def alternatives(place, previous):
    return len(place.pages) - int(previous.get("pageid") in place.pages)


def search(place, previous, model, stop):
    """AI ranks views of the same subject; it never chooses a substitute subject."""
    if not alternatives(place, previous):
        raise ValueError(text("Nincs másik azonosított fotó.", "No other catalogued photo."))
    items = [item for item in candidates(place, stop) if item["pageid"] != previous.get("pageid")]
    if not items:
        raise ValueError(text("Most nem érhető el megfelelő fotó.", "No suitable photo available now."))
    problem = None
    if model and len(items) > 1:
        for item in items:
            if not item.get("thumb"):
                continue
            try:
                item["score"] = model.score(photo(item["thumb"], stop, True))
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                if isinstance(error, HTTPError) and error.code in (401, 403, 429):
                    raise
        items.sort(key=lambda item: item.get("score", -2), reverse=True)
    seen = set(previous.get("seen", ()))
    if not any(item["pageid"] not in seen for item in items):
        seen.clear()
    if previous.get("pageid"):
        seen.add(previous["pageid"])
    items.sort(key=lambda item: item["pageid"] in seen)
    for item in items:
        try:
            image, credit = download_photo(item, stop)
            credit.update(ai="score" in item, seen=sorted(seen | {item["pageid"]}))
            return image, credit
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            if isinstance(error, HTTPError) and error.code in (401, 403, 429):
                raise
            problem = error
    raise problem
