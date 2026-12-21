import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from board import Board, CONTROLS, MIST_WIDTHS, Player, mist_positions, mist_texture, table_area
from table import (DEFAULT_SIZES, DIVIDER, LARGE, SIZE_LIMITS, SQUARE, STANDARD, TABLE_SIZE, UNITS_PER_MM,
                   load_sizes, save_sizes, slots, valid_sizes)
from view import MAX_ZOOM, MIN_ZOOM, View


class BoardTests(unittest.TestCase):
    def test_quarter_turns_match_artwork_and_controls(self):
        image = Image.new("L", (4, 3))
        image.putpixel((1, 0), 255)
        view = View(125, .25, .75)
        for angle, pixel in ((0, (1, 0)), (90, (2, 1)), (180, (2, 2)), (270, (0, 2))):
            self.assertEqual(view.rotation, angle)
            frame = view.orient(image)
            self.assertEqual(frame.size, view.oriented_size(image.size))
            self.assertEqual(frame.getpixel(pixel), 255)
            self.assertEqual(view.point(1.5, .5, image.size), (pixel[0]+.5, pixel[1]+.5))
            board = SimpleNamespace(view=view, artwork=(2560, 1440), controls=CONTROLS, scale=.5, left=20, top=-30)
            x, y = Board.screen_point(board, 1280+180, 1275)
            self.assertEqual(Board.target(board, SimpleNamespace(x=x, y=y)), "end")
            view.rotate()
        self.assertEqual(view, View(125, .25, .75))

    def test_rotation_fits_and_pans_in_screen_coordinates(self):
        view = View()
        view.rotate(False)
        self.assertEqual(view.rotation, 270)
        self.assertEqual(view.layout(1080, 1920, TABLE_SIZE), (.75, 0, 240))
        view.resize(100)
        view.move(1080, 1920, 9999, -9999, TABLE_SIZE)
        self.assertEqual(view.layout(1080, 1920, TABLE_SIZE), (1.5, 0, -960))

    def test_rotation_persists_and_legacy_views_keep_their_zoom(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "table.json"
            path.write_text('{"zoom":125,"x":0.25,"y":0.5}', encoding="utf-8")
            view = View.load(path)
            self.assertEqual(view, View(125, .25, .5))
            view.rotate()
            view.save(path)
            self.assertEqual(View.load(path), View(125, .5, .25, 90))
            path.write_text('{"zoom":125,"x":0.25,"y":0.5,"rotation":45}', encoding="utf-8")
            self.assertEqual(View.load(path), View(125, .25, .5))

    def test_mist_has_soft_transparent_edges_and_low_opacity(self):
        for seed in range(len(MIST_WIDTHS)):
            texture = mist_texture(seed)
            self.assertIs(texture, mist_texture(seed))
            alpha = texture.getchannel("A")
            left, top, right, bottom = alpha.getbbox()
            self.assertTrue(0 < left < right < alpha.width)
            self.assertTrue(0 < top < bottom < alpha.height)
            self.assertTrue(10 <= alpha.getextrema()[1] <= 24)

    def test_mist_drifts_slowly_within_the_board(self):
        for t in range(0, 300, 3):
            for i, ((x, y), (nx, ny)) in enumerate(zip(mist_positions(t), mist_positions(t+1))):
                radius = MIST_WIDTHS[i % len(MIST_WIDTHS)] / 2
                self.assertTrue(radius <= x <= TABLE_SIZE[0]-radius)
                self.assertTrue(radius/4 <= y <= TABLE_SIZE[1]-radius/4)
                self.assertLess(abs(nx-x), 11)
                self.assertLess(abs(ny-y), 2)
        self.assertNotEqual(list(mist_positions(0)), list(mist_positions(10)))

    def test_table_has_room_for_physical_cards(self):
        sizes = [slot[2] for slot in slots()]
        self.assertCountEqual(sizes, [LARGE]*6 + [SQUARE]*2 + [STANDARD]*7)
        largest = tuple(tuple(high for _, high in limits) for limits in SIZE_LIMITS)
        boxes = []
        for x, y, (width, height), *_ in slots(largest):
            w, h = width*UNITS_PER_MM/2 + 10, height*UNITS_PER_MM/2 + 10
            self.assertTrue(0 < x-w < x+w < TABLE_SIZE[0] and 0 < y-h < y+h < TABLE_SIZE[1])
            self.assertTrue(x+w < DIVIDER or x-w > DIVIDER)
            for cx, cy, cw, ch in boxes:
                self.assertTrue(abs(x-cx) >= w+cw or abs(y-cy) >= h+ch)
            boxes.append((x, y, w, h))

    def test_reference_layout_and_tv_aspect(self):
        self.assertEqual(View().layout(1920, 1080, TABLE_SIZE), (0.75, 240, 0))
        self.assertEqual(View().layout(960, 720, TABLE_SIZE), (0.5, 0, 0))
        market = [(x, y) for x, y, _, _, _, symbol in slots() if symbol == "star"]
        self.assertEqual(len({x for x, y in market if x > DIVIDER}), 2)
        self.assertEqual(len({y for x, y in market}), 3)

    def test_physical_sizes_are_independent_and_persisted(self):
        custom = ((104, 78), (79, 78.5), (66, 91))
        self.assertTrue(valid_sizes(custom))
        self.assertFalse(valid_sizes(((999, 70), SQUARE, STANDARD)))
        self.assertCountEqual([s[2] for s in slots(custom)], [custom[0]]*6 + [custom[1]]*2 + [custom[2]]*7)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cards.json"
            save_sizes(custom, path)
            self.assertEqual(load_sizes(path), custom)
            path.write_text("null", encoding="utf-8")
            self.assertEqual(load_sizes(path), DEFAULT_SIZES)

    def test_counters_and_turn(self):
        self.assertEqual(Player().change("health", 1).health, 10)
        self.assertEqual(Player().change("attack", -1).attack, 0)
        self.assertEqual(Player(4, 7, 3).end_turn(), Player(4))
        self.assertEqual(Player(1, 5, 2).change("health", -2).end_turn(), Player())

    def test_calibrated_screen(self):
        with patch.dict(os.environ, KERET_TABLE_SCREEN='{"connected":true,"visible":[-1950,25,1800,1000]}'):
            self.assertEqual(table_area(), (-1950, 25, 1800, 1000))
        with patch.dict(os.environ, KERET_TABLE_SCREEN='{"connected":false}'):
            self.assertIsNone(table_area())

    def test_fit_and_relative_card_size(self):
        self.assertEqual(View().layout(1920, 1200), (0.75, 0, 60))
        self.assertEqual(View(50).layout(3840, 2160), (0.75, 960, 540))

    def test_drag_clamps_both_small_and_cropped_views(self):
        small = View(50)
        small.move(1280, 720, -9999, 9999)
        self.assertEqual(small.layout(1280, 720), (0.25, 0, 360))
        large = View(200)
        large.move(1280, 720, 9999, -9999)
        self.assertEqual(large.layout(1280, 720), (1, 0, -720))
        large.resize(-100)
        self.assertEqual(large, View())

    def test_zoom_limits_and_persistence(self):
        view = View()
        view.resize(-999)
        self.assertEqual(view.zoom, MIN_ZOOM)
        view.resize(999)
        self.assertEqual(view.zoom, MAX_ZOOM)
        view.move(1920, 1080, 120, 50)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "display.json"
            view.save(path)
            self.assertEqual(View.load(path), view)
            path.write_text("broken", encoding="utf-8")
            self.assertEqual(View.load(path), View())


if __name__ == "__main__":
    unittest.main()
