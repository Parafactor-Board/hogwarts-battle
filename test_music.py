import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import music
from companion import Companion


class MusicTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "data" / "playlists.json"
        self.enterContext(patch.object(music, "PLAYLISTS", self.path))

    def test_defaults_and_restore_preserve_custom_lists(self):
        defaults = music.load()
        self.assertEqual([item["service"] for item in defaults].count("Spotify"), 2)
        youtube = [item["key"] for item in defaults if item["service"] == "YouTube"]
        self.assertGreaterEqual(len(youtube), 4)
        self.assertEqual(len(youtube), len(set(youtube)))
        self.assertNotIn("PL1rWpADb72ml47zVVXEhmnA5hsCliQFFM", youtube)
        self.assertFalse(self.path.exists())
        for item in defaults:
            music.update("remove", url=item["url"])
        self.assertEqual(music.load(), [])
        custom = music.update("add", "Esős este", "https://music.youtube.com/playlist?list=PL_test-123&si=private")
        self.assertEqual(music.load(), custom)
        self.assertNotIn("private", self.path.read_text(encoding="utf-8"))
        self.assertEqual(music.update("defaults"), custom + defaults)
        self.assertEqual(music.update("defaults"), music.load())
        self.assertEqual(len(music.load()), len(custom) + len(defaults))

    def test_share_links_identify_the_same_playlist(self):
        key = "10yarZqZdYLTZhTeAMix6V"
        item = music.update("add", "", "https://open.spotify.com/intl-hu/playlist/" + key + "?si=xyz")[0]
        self.assertEqual(item["url"], "https://open.spotify.com/playlist/" + key)
        with self.assertRaises(music.DuplicatePlaylist):
            music.update("add", "Másik név", "spotify:playlist:" + key)
        youtube = music.playlist("", "https://youtu.be/abc?list=PL_example&index=3")
        self.assertEqual(youtube, music.playlist("", "https://www.youtube.com/watch?v=def&list=PL_example"))

    def test_reject_non_playlists_and_untrusted_hosts(self):
        for url in ("https://youtube.com/watch?v=abc", "https://open.spotify.com/track/10yarZqZdYLTZhTeAMix6V",
                    "https://youtube.com.example.org/?list=PL_fake", "file:///test", "javascript:alert(1)",
                    "https://www.youtube.com/playlist?list=PL%22bad", "https://open.spotify.com/playlist/x"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                music.update("add", "Test", url)
        self.assertFalse(self.path.exists())

    def test_corrupt_entries_are_not_sent_to_the_player(self):
        self.path.parent.mkdir()
        self.path.write_text("{", encoding="utf-8")
        self.assertEqual(len(music.load()), len(music.DEFAULTS))
        self.path.write_text('[null, {}, {"name":"Test","url":"https://example.org"}]', encoding="utf-8")
        self.assertEqual(music.load(), [])

    def test_desktop_controls_only_reach_the_current_player(self):
        remote = music.MusicRemote()
        self.enterContext(patch.object(remote.changed, "wait_for"))
        app = SimpleNamespace(music=SimpleNamespace(remote=remote))
        remote.exchange(dict(action="connect", client="one", name="Test", url="https://youtube.com/playlist?list=PL_one"))
        poll = dict(action="poll", client="one", mode="playing", canStep=True)
        remote.exchange(poll)
        app.shown_music = remote.status()
        self.assertEqual(app.shown_music, ("YouTube", "Test", "playing", True))
        for button in ("play", "next", "previous"):
            Companion.control_music(app, button)
        self.assertEqual(remote.exchange(poll), ["pause", "next", "previous"])
        self.assertEqual(remote.exchange(poll), [])
        remote.send("stop")
        remote.exchange(dict(action="connect", client="two", name="Music", url=music.DEFAULTS[0][1]))
        self.assertEqual(remote.exchange(poll), ["disconnect"])
        remote.exchange(dict(action="close", client="one"))
        self.assertEqual(remote.exchange(dict(action="poll", client="two", mode="paused")), [])
        app.shown_music = remote.status()
        self.assertEqual(app.shown_music, ("Spotify", "Music", "paused", False))
        Companion.control_music(app, "play")
        self.assertEqual(remote.exchange(dict(action="poll", client="two", mode="playing")), ["play"])
        remote.exchange(dict(action="close", client="two"))
        self.assertIsNone(remote.status())

    def test_closed_browser_expires_without_a_close_message(self):
        remote = music.MusicRemote()
        with patch.object(remote.changed, "wait_for"), patch("music.time.monotonic", return_value=10):
            remote.exchange(dict(action="connect", client="test", name="Music", url=music.DEFAULTS[0][1]))
            self.assertIsNotNone(remote.status())
        with patch("music.time.monotonic", return_value=17):
            self.assertIsNone(remote.status())
            remote.send("next")
            self.assertEqual(remote.commands, [])

    @patch("companion.webbrowser.open_new_tab")
    def test_button_reuses_local_server_and_only_accepts_local_changes(self, browser):
        app = SimpleNamespace(music=None)
        Companion.open_music(app)
        server = app.music
        self.addCleanup(server.close)
        Companion.open_music(app)
        self.assertIs(app.music, server)
        browser.assert_called_with(server.url)
        for provider in ("Spotify", "YouTube"):
            Companion.open_music(app, provider)
            browser.assert_called_with(server.url + "#" + provider)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        conn = HTTPConnection(server.host, timeout=5)
        self.addCleanup(conn.close)
        conn.request("GET", server.root)
        page = conn.getresponse().read()
        self.assertIn(b"<html lang=", page)
        self.assertNotIn(b"{{lang}}", page)
        body = json.dumps(dict(action="add", url="https://youtube.com/playlist?list=PL_custom"))
        for origin, expected in (("https://example.org", 403), ("http://" + server.host, 200)):
            conn.request("POST", server.root + "lists", body, {"Content-Type": "application/json", "Origin": origin})
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            response.read()
            self.assertEqual(self.path.exists(), expected == 200)
        conn.request("GET", server.root + "lists")
        self.assertEqual(json.loads(conn.getresponse().read())[0]["key"], "PL_custom")
        body = json.dumps(dict(action="connect", client="browser", name="Score", url=music.DEFAULTS[0][1]))
        headers = {"Content-Type": "application/json", "Origin": "https://example.org"}
        conn.request("POST", server.root + "player", body, headers)
        self.assertEqual(conn.getresponse().status, 403)
        self.assertIsNone(server.remote.status())
        headers["Origin"] = "http://" + server.host
        conn.request("POST", server.root + "player", body, headers)
        self.assertEqual(json.loads(conn.getresponse().read()), [])
        server.remote.send("play")
        conn.request("POST", server.root + "player", json.dumps(dict(action="poll", client="browser", mode="paused")),
                     headers)
        self.assertEqual(json.loads(conn.getresponse().read()), ["play"])


if __name__ == "__main__":
    unittest.main()
