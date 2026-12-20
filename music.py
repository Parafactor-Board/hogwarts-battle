"""Local playlist library. Only the browser talks to the streaming services."""

import io
import json
import re
import secrets
import tempfile
import threading
import time
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from art import text
from landscape import landscape
from view import SETTINGS


PLAYLISTS = SETTINGS.with_name("playlists.json")
DEFAULTS = (
    ("Harry Potter: The Official Playlist", "https://open.spotify.com/playlist/3zS3jhuO3m2KlMX4N3TAJQ"),
    ("Jeremy Soule’s Harry Potter Score", "https://www.youtube.com/playlist?list=PLic8D-zf1g4zcLqRLtJnVySGQXxZeTRi3"),
    ("Harry Potter Music and Ambience", "https://www.youtube.com/playlist?list=PLYSqJ3BBUHqho9Af8rZQCfJwiYtNGdzAA"),
    ("Harry Potter · ASMR Rooms", "https://www.youtube.com/playlist?list=PLjFwUFnGRUqN9pIvCq6TS1FMaJNxX0KEv"),
    ("HP Ambience", "https://www.youtube.com/playlist?list=PLcq5Cd0v01HrXJ9fj4GIDkZT94dSWeMsd"),
    ("Best Harry Potter OST for studying", "https://open.spotify.com/playlist/4rqsRYumfxGcjxp1MyAU6A"),
)


class DuplicatePlaylist(ValueError):
    pass


def playlist(name, url):
    """Discard sharing tokens, timestamps and individual video IDs before saving."""
    if not isinstance(url, str) or not isinstance(name, str):
        raise ValueError
    url = url.strip()
    if url.startswith("spotify:playlist:"):
        url = "https://open.spotify.com/playlist/" + url.removeprefix("spotify:playlist:")
    link = urlsplit(url)
    if link.scheme not in ("https", "http"):
        raise ValueError
    host = link.netloc.lower()
    if host == "open.spotify.com":
        match = re.fullmatch(r"/(?:intl-[a-z]{2}/)?(?:embed/)?playlist/([a-zA-Z0-9]{22})/?", link.path)
        if not match:
            raise ValueError
        service, key = "Spotify", match[1]
        url = "https://open.spotify.com/playlist/" + key
    elif host in ("www.youtube.com", "youtube.com", "music.youtube.com", "m.youtube.com", "youtu.be"):
        lists = parse_qs(link.query).get("list", [])
        if len(lists) != 1 or not re.fullmatch(r"[a-zA-Z0-9_-]{2,128}", lists[0]):
            raise ValueError
        service, key = "YouTube", lists[0]
        url = "https://www.youtube.com/playlist?list=" + key
    else:
        raise ValueError
    title = " ".join(name.split())[:80] or f"{service} · {key[-8:]}"
    return dict(name=title, url=url, service=service, key=key)


def load():
    try:
        raw = json.loads(PLAYLISTS.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError
    except (FileNotFoundError, ValueError):
        return [playlist(*item) for item in DEFAULTS]
    items = {}
    for row in raw:
        try:
            item = playlist(row["name"], row["url"])
        except (KeyError, TypeError, ValueError):
            continue
        items[item["url"]] = item
    return list(items.values())


def update(action, name="", url=""):
    items = load()
    urls = {item["url"] for item in items}
    if action == "defaults":
        items.extend(playlist(title, link) for title, link in DEFAULTS if link not in urls)
    elif action == "remove":
        items = [item for item in items if item["url"] != url]
    elif action == "add":
        item = playlist(name, url)
        if item["url"] in urls:
            raise DuplicatePlaylist
        items.insert(0, item)
    else:
        raise ValueError
    data = [dict(name=item["name"], url=item["url"]) for item in items]
    PLAYLISTS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PLAYLISTS.parent) as folder:
        path = Path(folder) / PLAYLISTS.name
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        path.replace(PLAYLISTS)
    return items


@lru_cache(maxsize=1)
def cover():
    image = io.BytesIO()
    landscape().resize((1280, 720)).save(image, "JPEG", quality=90)
    return image.getvalue()


class MusicRemote:
    """Only the most recently selected player may receive desktop commands."""

    def __init__(self):
        self.changed = threading.Condition()
        self.client = self.state = None
        self.expires = 0
        self.commands = []

    def status(self):
        with self.changed:
            return self.state if time.monotonic() < self.expires else None

    def send(self, command):
        with self.changed:
            if self.status() and len(self.commands) < 10:
                self.commands.append(command)
                self.changed.notify_all()

    def close(self):
        with self.changed:
            self.client = self.state = None
            self.commands.clear()
            self.changed.notify_all()

    def exchange(self, data):
        client, action = data.get("client"), data.get("action")
        if not isinstance(client, str) or not 1 <= len(client) <= 64:
            raise ValueError
        with self.changed:
            if action == "connect":
                item = playlist(data.get("name"), data.get("url"))
                self.commands.clear()
                self.client = client
                self.state = (item["service"], item["name"], "loading", False)
                self.changed.notify_all()
            elif client != self.client:
                return ["disconnect"]
            elif action == "close":
                self.close()
                return []
            elif action == "poll" and data.get("mode") in ("loading", "paused", "playing", "local"):
                self.state = (*self.state[:2], data["mode"], data.get("canStep") is True)
            else:
                raise ValueError
            self.expires = time.monotonic() + 6
            # Wake immediately on a button press, even in a background browser tab.
            self.changed.wait_for(lambda: self.commands or client != self.client, timeout=.75)
            if client != self.client:
                return ["disconnect"]
            commands, self.commands = self.commands, []
            return commands


class MusicHandler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def reply(self, body, kind="application/json", status=200):
        if kind == "application/json":
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.send_error(403)
        root = self.server.root
        if self.path == root:
            self.reply(self.server.page, "text/html; charset=utf-8")
        elif self.path == root + "cover.jpg":
            self.reply(cover(), "image/jpeg")
        elif self.path == root + "lists":
            try:
                self.reply(load())
            except OSError:
                self.send_error(500)
        else:
            self.send_error(404)

    def do_POST(self):
        host = self.server.host
        remote = self.path == self.server.root + "player"
        if ((not remote and self.path != self.server.root + "lists") or self.headers.get("Host") != host
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get_content_type() != "application/json"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                return self.send_error(400)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            if remote:
                return self.reply(self.server.remote.exchange(data))
            with self.server.lock:
                items = update(data.get("action"), data.get("name", ""), data.get("url", ""))
        except DuplicatePlaylist:
            self.reply({"error": text("Ez a lista már szerepel a gyűjteményben.",
                                      "This playlist is already saved.")}, status=400)
        except ValueError:
            self.reply({"error": text("Spotify- vagy YouTube-lejátszási lista linkjét add meg.",
                                      "Enter a Spotify or YouTube playlist link.")}, status=400)
        except OSError:
            self.send_error(500)
        else:
            self.reply(items)


class MusicServer(ThreadingHTTPServer):
    """Serve only the player and its library, on a private URL for this session."""

    def __init__(self):
        self.page = Path(__file__).with_name("music.html").read_bytes().replace(b"{{lang}}", text(b"hu", b"en"))
        self.lock = threading.Lock()
        self.remote = MusicRemote()
        self.root = "/" + secrets.token_urlsafe(24) + "/"
        super().__init__(("127.0.0.1", 0), MusicHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = "http://" + self.host + self.root
        threading.Thread(target=self.serve_forever, args=(.1,), daemon=True).start()

    def close(self):
        self.remote.close()
        self.shutdown()
        self.server_close()
