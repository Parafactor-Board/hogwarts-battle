import queue
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

import backgrounds
import image_search
from companion import Companion, PhotoPicker
from locations import PLACES, YEARS, first, position


class LocationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(backgrounds, "FOLDER", self.root / "photos"))
        self.enterContext(patch.object(backgrounds, "CURRENT", self.root / "index.json"))

    def test_years_and_card_order(self):
        self.assertEqual([len(y) for y in YEARS], [2, 3, 3, 3, 3, 3, 4])
        self.assertEqual(len({backgrounds.path_for(i) for i in range(len(PLACES))}), 21)
        for index in range(len(PLACES)):
            year, card = position(index)
            self.assertEqual(first(year)+card, index)
        self.assertEqual(backgrounds.path_for(8).name, "4-1.png")
        self.assertEqual(backgrounds.path_for(20).name, "7-4.png")

    def test_resume_and_recovery(self):
        backgrounds.select(12)
        self.assertEqual(backgrounds.current(), 12)
        backgrounds.CURRENT.write_text("-1", encoding="utf-8")
        self.assertEqual(backgrounds.current(), 0)
        with self.assertRaises(IndexError):
            backgrounds.select(21)

    @patch("companion.ImageTk.PhotoImage", side_effect=lambda image: image)
    @patch("companion.surface")
    def test_companion_preview_ignores_tv_rotation_zoom_and_pan(self, surface, photo):
        original = Image.new("RGB", (400, 300), "navy")
        original.paste("red", (0, 0, 40, 30))
        surface.return_value = original
        board = Mock(index=2, sizes=())
        board.frame = original.transpose(Image.Transpose.ROTATE_270)
        board.view.rotation, board.view.zoom, board.view.x, board.view.y = 90, 250, 0, 1
        preview = Mock()
        preview.winfo_width.return_value, preview.winfo_height.return_value = 320, 180
        app = SimpleNamespace(board=board, preview=preview)
        Companion.draw_preview(app)
        self.assertEqual(app.photo.size, (240, 180))
        self.assertEqual(app.photo.getpixel((5, 5)), (255, 0, 0))
        board.view.rotation, board.view.zoom = 180, 15
        before = app.photo.tobytes()
        Companion.draw_preview(app)
        self.assertEqual(app.photo.tobytes(), before)
        board.index = 3
        Companion.draw_preview(app)
        surface.assert_called_with((), 3, True)

    def test_local_picture_is_copied_and_offline(self):
        picture = self.root / "őszi erdő.jpg"
        Image.new("RGB", (405, 540), "green").save(picture)
        backgrounds.import_photo(2, picture)
        picture.unlink()
        self.assertEqual(backgrounds.credit(2), {"local": True, "title": picture.name})
        self.assertEqual(backgrounds.read(2).size, (1920, 1440))
        self.assertIsNone(backgrounds.read(1))
        backgrounds.path_for(2).write_bytes(b"invalid")
        self.assertIsNone(backgrounds.read(2))
        self.assertFalse(backgrounds.credit(2))

    def test_stills_are_local_per_location_and_not_applied_automatically(self):
        picture = self.root / "film.jpg"
        Image.new("RGB", (800, 340), "green").save(picture)
        info, _ = backgrounds.add_still(7, picture)
        backgrounds.add_still(7, picture)
        picture.unlink()
        stop = threading.Event()
        self.assertEqual(len(list(backgrounds.stills(7, (160, 120), stop))), 1)
        self.assertEqual(list(backgrounds.stills(0, (160, 120), stop)), [])
        self.assertFalse(backgrounds.credit(7))
        worker = SimpleNamespace(index=7, events=queue.Queue(), stop=stop)
        with patch("image_search.download_photo") as download:
            PhotoPicker.fetch(worker, info)
            download.assert_not_called()
        event, result = worker.events.get_nowait()
        self.assertEqual(event, "ready")
        with self.assertRaises(ValueError):
            backgrounds.store(0, *result)
        backgrounds.store(7, *result)
        backgrounds.still_path(7, info["still"]).unlink()
        self.assertEqual(backgrounds.credit(7), info)
        self.assertIsNotNone(backgrounds.read(7))

    def test_wide_still_keeps_both_edges(self):
        image = Image.new("RGB", (400, 160), "black")
        image.paste("red", (0, 0, 30, 160))
        image.paste("blue", (370, 0, 400, 160))
        preview = backgrounds.fit_photo(image, (160, 120), preserve=True)
        self.assertEqual(preview.getpixel((0, 60)), (255, 0, 0))
        self.assertEqual(preview.getpixel((159, 60)), (0, 0, 255))

    def test_gallery_import_skips_broken_files(self):
        worker = SimpleNamespace(index=0, stop=threading.Event(), events=queue.Queue(), size=(160, 120))
        path = self.root / "sample.png"
        Image.new("RGB", (240, 140), "navy").save(path)
        PhotoPicker.import_stills(worker, [self.root / "missing.png", path])
        event, (item, thumb) = worker.events.get_nowait()
        self.assertEqual((event, thumb.size), ("new_still", worker.size))
        self.assertEqual(item["title"], path.name)
        self.assertEqual(len(worker.events.get_nowait()[1]), 1)
        self.assertFalse(backgrounds.credit(0))
        with self.assertRaises(ValueError):
            backgrounds.still_path(0, "../bad")

    def test_license_and_photo_filter(self):
        meta = {"LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "<b>Example</b>"},
                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"}}
        info = dict(width=2400, height=1600, size=400000, extmetadata=meta, mime="image/jpeg",
                    url="https://upload.wikimedia.org/a.jpg", descriptionurl="https://commons.wikimedia.org/wiki/File:A")
        page = dict(pageid=112390941, title="File:Diagon Alley, Making of Harry Potter.jpg", imageinfo=[info])
        self.assertEqual(image_search.candidate(page)["author"], "Example")
        meta["LicenseShortName"]["value"] = "CC BY-NC 4.0"
        self.assertIsNone(image_search.candidate(page))
        meta["LicenseShortName"]["value"] = "CC0"
        info["width"] = 800
        self.assertEqual(image_search.candidate(page)["pageid"], page["pageid"])
        info["width"] = 700
        self.assertIsNone(image_search.candidate(page))

    @patch("image_search.photo")
    @patch("image_search.candidates")
    def test_ai_chooses_best_new_candidate(self, results, photo):
        pages = PLACES[0].pages
        results.return_value = [dict(pageid=pid, title=name, source=name, thumb=name+"-thumb", url=name, license="CC0",
                                     license_url="", author="") for pid, name in zip(pages, ("old", "a", "b"))]
        model = Mock()
        model.score.side_effect = [0.1, 0.6]
        _, credit = image_search.search(PLACES[0], {"pageid": pages[0]}, model, threading.Event())
        self.assertEqual(credit["title"], "b")
        self.assertEqual([c.args[0] for c in photo.call_args_list], ["a-thumb", "b-thumb", "b"])

    @patch("image_search.fetch")
    def test_no_substitute_for_missing_or_unrelated_photo(self, fetch):
        self.assertEqual(image_search.candidates(PLACES[7], threading.Event()), [])
        fetch.assert_not_called()
        fetch.return_value = b'{"query":{"pages":[{"ns":6,"pageid":123}]}}'
        with patch("image_search.candidate") as candidate:
            self.assertEqual(image_search.candidates(PLACES[0], threading.Event()), [])
            candidate.assert_not_called()
        with self.assertRaises(ValueError):
            backgrounds.store(0, Image.new("RGB", (100, 120)), {"pageid": PLACES[1].pages[0]})

    def test_legacy_web_files_are_preserved_but_not_used(self):
        image = Image.new("RGB", (100, 70), "blue")
        backgrounds.store(0, image, {"title": "old", "pageid": PLACES[0].pages[0]})
        target = backgrounds.path_for(0)
        legacy = backgrounds.FOLDER / target.name
        target.rename(legacy)
        self.assertIsNone(backgrounds.read(0))
        backgrounds.store(0, image, {"title": "studio", "pageid": PLACES[0].pages[1]})
        self.assertEqual(backgrounds.credit(0)["title"], "studio")
        self.assertTrue(legacy.exists())
        backgrounds.store(1, image, {"title": "my file", "local": True})
        own = backgrounds.path_for(1)
        own.rename(backgrounds.FOLDER / own.name)
        self.assertEqual(backgrounds.credit(1)["title"], "my file")

    def test_tall_prop_is_not_cropped(self):
        picture = Image.new("RGB", (100, 200), "blue")
        picture.paste("red", (0, 0, 100, 15))
        picture.paste("green", (0, 185, 100, 200))
        fitted = backgrounds.fit_photo(picture)
        self.assertEqual(fitted.getpixel((960, 0)), (255, 0, 0))
        self.assertEqual(fitted.getpixel((960, 1439)), (0, 128, 0))

    @patch("image_search.search")
    def test_batch_survives_one_failure_and_cancels(self, search):
        worker = SimpleNamespace(stop=threading.Event(), events=queue.Queue())
        info = {"title": "photo", "pageid": PLACES[1].pages[0]}
        search.side_effect = [OSError("unavailable"), (Image.new("RGB", (80, 60)), info)]
        Companion.worker(worker, [0, 1], False)
        self.assertFalse(backgrounds.credit(0))
        self.assertEqual(backgrounds.credit(1)["title"], "photo")
        worker.stop.set()
        Companion.worker(worker, [2], False)
        self.assertEqual(search.call_count, 2)

    @patch("image_search.search")
    def test_batch_keeps_user_photo_and_ignores_missing_sources(self, search):
        worker = SimpleNamespace(stop=threading.Event(), events=queue.Queue())
        backgrounds.store(0, Image.new("RGB", (80, 60)), {"title": "import", "local": True})
        self.assertNotIn(0, backgrounds.missing())
        self.assertNotIn(7, backgrounds.missing())
        self.assertIn(1, backgrounds.missing())
        Companion.worker(worker, [0], False)
        search.assert_not_called()
        self.assertEqual(backgrounds.credit(0)["title"], "import")

    @patch("image_search.photo")
    @patch("image_search.title_matches")
    @patch("image_search.candidates")
    def test_gallery_only_loads_unique_previews_and_skips_broken_ones(self, catalog, matches, photo):
        one = dict(pageid=123, thumb="one")
        two = dict(pageid=456, thumb="two")
        catalog.return_value = [dict(pageid=100, thumb="bad"), one]
        matches.return_value = [one, two]
        photo.side_effect = [OSError("bad"), Mock(), Mock()]
        results = image_search.gallery(PLACES[0], threading.Event())
        self.assertEqual(next(results)[0], one)
        self.assertEqual(next(results)[0], two)
        with self.assertRaises(OSError):
            next(results)
        self.assertEqual([c.args[0] for c in photo.call_args_list], ["bad", "one", "two"])
        self.assertTrue(all(c.args[2] for c in photo.call_args_list))

    @patch("image_search.candidate", side_effect=lambda page: page)
    @patch("image_search.query_files")
    def test_name_search_for_uncatalogued_location(self, query, candidate):
        correct = dict(pageid=124, title="File:Shrieking Shack, London studio.jpg")
        query.return_value = [dict(pageid=122, title="File:Gringotts, London studio.jpg"),
                              dict(pageid=123, title="File:Shrieking Shack Universal Studios, London studio.jpg"),
                              dict(pageid=120, title="File:Shrieking Shack.jpg"), correct]
        self.assertEqual(list(image_search.title_matches(PLACES[7], threading.Event())), [correct])
        self.assertEqual(query.call_args.kwargs["gapprefix"], "Shrieking Shack")
        candidate.assert_called_once_with(correct)
        query.side_effect = [[], [correct]]
        self.assertEqual(list(image_search.title_matches(PLACES[7], threading.Event())), [correct])
        self.assertIn("Shrieking Shack", query.call_args.kwargs["gsrsearch"])

    @patch("image_search.photo")
    def test_manual_choice_is_bound_to_one_location(self, photo):
        worker = SimpleNamespace(stop=threading.Event(), events=queue.Queue(), place=PLACES[7])
        photo.return_value = Image.new("RGB", (80, 60))
        item = dict(pageid=123, title="studio", url="chosen", license="CC0", author="", license_url="", source="url")
        PhotoPicker.fetch(worker, item)
        photo.assert_called_once_with("chosen", worker.stop)
        event, result = worker.events.get_nowait()
        self.assertEqual(event, "ready")
        self.assertFalse(backgrounds.credit(7))
        backgrounds.store(7, *result)
        self.assertEqual(backgrounds.credit(7)["pageid"], 123)
        with self.assertRaises(ValueError):
            backgrounds.store(0, *result)
        worker.stop.set()
        PhotoPicker.fetch(worker, item)
        self.assertTrue(worker.events.empty())


if __name__ == "__main__":
    unittest.main()
