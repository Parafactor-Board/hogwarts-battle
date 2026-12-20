"""Shared play surface. Every card, deck and marker remains physical."""

import json
import math
from functools import lru_cache

from PIL import Image, ImageDraw

import backgrounds
from art import GOLD, INK, LIGHT, border, diamond, display_controls, label, panel, text
from landscape import landscape
from locations import PLACES, position
from view import SETTINGS


# Reference: 690 x 517 px excluding the white margin. Keep all guides in mm.
TABLE_SIZE = backgrounds.RESOLUTION
DIVIDER = 1250
VILLAINS = (242, 637, 1032)
CONTROL_ORIGIN = (577, 556)
ZOOM_CENTER = (637, 773)
UNITS_PER_MM = 3.15
LARGE = (102, 76)
SQUARE = (76, 76)
STANDARD = (63.5, 88)
ROSE, BLUE, LILAC = "#ec9981", "#8bcedc", "#c7a4e5"
DEFAULT_SIZES = (LARGE, SQUARE, STANDARD)
SIZE_FILE = SETTINGS.with_name("cards.json")


def slots(sizes=DEFAULT_SIZES):
    large, square, standard = sizes
    yield 242, 362, large, GOLD, text("Helyszín", "Location"), "pin"
    yield 705, 362, square, LILAC, text("Sötét\nvarázslatok", "Dark Arts"), "stack"
    yield 1013, 362, square, LILAC, text("Dobópakli", "Discard"), "discard"
    yield 242, 694, large, ROSE, text("Húzópakli", "Draw pile"), "stack"
    yield 1032, 694, large, ROSE, text("Legyőzöttek", "Defeated"), "discard"
    for x in VILLAINS:
        yield x, 1036, large, ROSE, text("Gonosz", "Villain"), "eye"
    yield 1570, 215, standard, BLUE, text("Húzópakli", "Draw pile"), "stack"
    for y in (548, 882, 1216):
        for x in (1410, 1730):
            yield x, y, standard, BLUE, "", "star"


# Limits keep the frames, token spaces and controls from overlapping.
SIZE_LIMITS = (((80, 108), (66, 82)), ((65, 86), (66, 86)), ((54, 82), (80, 96)))


def valid_sizes(sizes):
    return len(sizes) == 3 and all(
        len(pair) == 2 and all(math.isfinite(value) and low <= value <= high
                               for value, (low, high) in zip(pair, limits))
        for pair, limits in zip(sizes, SIZE_LIMITS))


def load_sizes(path=SIZE_FILE):
    try:
        sizes = tuple(tuple(pair) for pair in json.loads(path.read_text(encoding="utf-8")))
        if valid_sizes(sizes):
            return sizes
    except (OSError, TypeError, ValueError, OverflowError):
        pass
    return DEFAULT_SIZES


def save_sizes(sizes, path=SIZE_FILE):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sizes), encoding="utf-8")


def emblem(d, x, y, symbol, color):
    if symbol == "stack":
        for offset in (12, 0, -12):
            d.rounded_rectangle((x-34+offset, y-41-offset, x+34+offset, y+41-offset),
                                6, INK, color, 4)
        diamond(d, x-12, y+12, 13, color)
    elif symbol == "discard":
        d.line((x-44, y+21, x-44, y+44, x+44, y+44, x+44, y+21), color, 6)
        d.line((x, y-42, x, y+15), color, 6)
        d.line((x-25, y-8, x, y+17, x+25, y-8), color, 6)
    elif symbol == "pin":
        d.circle((x, y-15), 33, color)
        d.polygon([(x-30, y), (x, y+47), (x+30, y)], color)
        d.circle((x, y-15), 17, INK)
    elif symbol == "eye":
        d.arc((x-67, y-28, x+67, y+79), 210, 330, color, 5)
        d.arc((x-67, y-79, x+67, y+28), 30, 150, color, 5)
        d.circle((x, y), 18, color)
        diamond(d, x, y, 11, INK)
        for sign in (-1, 1):
            diamond(d, x, y+sign*47, 7, color)
    else:
        d.circle((x, y), 53, outline=color, width=2)
        for sign in (-1, 1):
            d.line((x, y+sign*72, x, y+sign*100), color, 2)
            diamond(d, x, y+sign*109, 6, color)
        d.polygon([(x, y-62), (x+11, y-11), (x+47, y), (x+11, y+11),
                   (x, y+62), (x-11, y+11), (x-47, y), (x-11, y-11)], color)
        diamond(d, x, y, 10, INK)


@lru_cache(maxsize=1)
def default_sky():
    return landscape(moon=(1350, 134)).crop((320, 0, 320+TABLE_SIZE[0], TABLE_SIZE[1]))


@lru_cache(maxsize=1)
def surface(sizes, index, controlled):
    picture = backgrounds.read(index)
    if picture is None:
        image = default_sky().copy()
    else:
        image = Image.blend(picture, Image.new("RGB", TABLE_SIZE, INK), 0.39)
    d = ImageDraw.Draw(image, "RGBA")
    border(d, TABLE_SIZE[0], corner=48)
    year, card = position(index)
    heading = text(f"{year+1}. TANÉV    ·    {card+1}. HELYSZÍN", f"YEAR {year+1}    ·    LOCATION {card+1}")
    label(d, (445, 91), heading, 28, LIGHT)
    label(d, (445, 151), PLACES[index].name, 65, LIGHT, True, 620)
    d.line((785, 137, 928, 137), GOLD, 2)
    diamond(d, 785, 137, 10, GOLD)
    for offset in (-4, 4):
        d.line((DIVIDER+offset, 41, DIVIDER+offset, 1399), GOLD, 2)
    for y in (68, 720, 1372):
        diamond(d, DIVIDER, y, 15, GOLD)
        diamond(d, DIVIDER, y, 8, INK)
    label(d, (1360, 214), text("PIAC", "MARKET"), 37, LIGHT)
    if not controlled:
        panel(d, 637, 665, 155, 39, 20, INK)
        label(d, (637, 662), text("Lapméretek", "Card sizes"), 35, LIGHT)
    for side in (-1, 1):
        d.line((637+side*146, 864, 637+side*550, 864), ROSE, 2)
        diamond(d, 637+side*146, 864, 8, ROSE)
    label(d, (637, 861), text("GONOSZOK", "VILLAINS"), 34, LIGHT)
    for x in VILLAINS:
        panel(d, x, 1270, 168, 79, 20, (12, 16, 34, 160), ROSE)
        d.polygon([(x+17, 1223), (x-30, 1278), (x-5, 1278), (x-18, 1317),
                   (x+30, 1259), (x+5, 1259)], ROSE)

    for x, y, (width, height), color, title, symbol in slots(sizes):
        w, h = round(width*UNITS_PER_MM/2), round(height*UNITS_PER_MM/2)
        panel(d, x, y, w+10, h+10, 22, (5, 14, 32, 158 if picture else 195), color)
        d.rounded_rectangle((x-w, y-h, x+w, y+h), 13, outline=color+"88", width=2)
        for side in (-1, 1):
            diamond(d, x, y+side*(h+9), 8, color)
        icon_y = y-31 if title else y
        if "\n" in title:
            icon_y = y-43
            for offset, line in zip((37, 74), title.splitlines()):
                label(d, (x, y+offset), line, 32, LIGHT, True, width=2*w-20)
        elif title:
            label(d, (x, y+66), title, 38, LIGHT, True, width=2*w-24)
        emblem(d, x, icon_y, symbol, color)
    return image


def render_table(paused, full, sizes=DEFAULT_SIZES, index=0, controlled=False):
    image = surface(sizes, index, controlled).copy()
    if not controlled:
        display_controls(ImageDraw.Draw(image), paused, full, CONTROL_ORIGIN)
    return image
