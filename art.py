"""Artwork in a 2560 x 1440 design space, shared by preview and table display."""

import math
import os
from functools import lru_cache

from PIL import ImageDraw, ImageFont

from landscape import landscape, mix


GOLD, LIGHT, BRASS = "#dbae66", "#ffedbc", "#876137"
INK, WHITE = "#091627", "#fff6e1"
HEART = (1280, 555)
ATTACK, INFLUENCE = (966, 1040), (1594, 1040)
EN = os.getenv("KERET_LANG") == "en"


def text(hu, en):
    return en if EN else hu


@lru_cache(maxsize=32)
def font(size, title=False):
    return ImageFont.truetype("georgia.ttf" if title else "segoeuib.ttf", size)


def label(draw, pos, value, size, color=WHITE, title=False, width=None):
    face = font(size, title)
    while width and face.getlength(value) > width and size > 18:
        size -= 2
        face = font(size, title)
    draw.text(pos, value, font=face, fill=color, anchor="mm", stroke_width=1, stroke_fill=INK)


def diamond(draw, x, y, r, color):
    draw.polygon([(x, y-r), (x+r, y), (x, y+r), (x-r, y)], color)


def panel(draw, x, y, w, h, cut, fill, edge=GOLD):
    points = [(x-w+cut, y-h), (x+w-cut, y-h), (x+w, y-h+cut), (x+w, y+h-cut),
              (x+w-cut, y+h), (x-w+cut, y+h), (x-w, y+h-cut), (x-w, y-h+cut)]
    draw.polygon(points, fill, edge, 3)


def dial(draw, x, y, radius, plus, enabled=True):
    color = LIGHT if enabled else "#83796a"
    draw.circle((x, y), radius, INK, GOLD if enabled else BRASS, 4)
    draw.circle((x, y), radius-9, "#17283c", BRASS, 2)
    draw.line((x-19, y, x+19, y), color, 6)
    if plus:
        draw.line((x, y-19, x, y+19), color, 6)


def pile(draw, x, title, discard):
    y = 700
    panel(draw, x, y, 222, 314, 30, (5, 14, 30, 186))
    panel(draw, x, y, 209, 301, 24, None, BRASS)
    for dx in (-1, 1):
        for dy in (-1, 1):
            diamond(draw, x+dx*186, y+dy*278, 10, GOLD)
    # An engraved compass rose and a waning moon distinguish the piles.
    for r in (94, 107):
        draw.circle((x, y), r, outline=BRASS, width=2)
    for n in range(16):
        a = n*math.pi/8
        diamond(draw, x+101*math.cos(a), y+101*math.sin(a), 7 if n%4 == 0 else 3, GOLD)
    if discard:
        arc = [(x+68*math.cos(a), y+68*math.sin(a))
               for a in [math.radians(i) for i in range(50, 271)]]
        arc.extend((x+44*t-53*math.sin(t*math.pi), y-68+120*t) for t in [i/80 for i in range(81)])
        draw.polygon(arc, GOLD)
        diamond(draw, x+38, y-24, 15, LIGHT)
    else:
        for i in range(8):
            a = math.pi*i/4
            r = 79 if i%2 == 0 else 50
            tip = (x+r*math.cos(a), y+r*math.sin(a))
            for sign, color in ((1, GOLD), (-1, BRASS)):
                side = (x+22*math.cos(a+sign*0.4), y+22*math.sin(a+sign*0.4))
                draw.polygon([(x, y), tip, side], color)
    for dy in (-1, 1):
        draw.line((x, y+dy*125, x, y+dy*209), BRASS, 2)
        diamond(draw, x, y+dy*221, 9, GOLD)
    label(draw, (x, y+373), title, 32, LIGHT)


def border(d, width=2560, corner=100):
    d.rectangle((30, 30, width-30, 1410), outline=BRASS, width=3)
    d.rectangle((41, 41, width-41, 1399), outline=GOLD, width=1)
    for x, dx in ((41, 1), (width-41, -1)):
        for y, dy in ((41, 1), (1399, -1)):
            d.line([(x, y+corner*dy), (x+corner*dx, y)], GOLD, 3)
            diamond(d, x+corner//2*dx, y+corner//2*dy, 10, LIGHT)


@lru_cache(maxsize=1)
def backdrop():
    image = landscape()
    d = ImageDraw.Draw(image, "RGBA")
    border(d)
    pile(d, 427, text("HÚZÓPAKLI", "DRAW PILE"), False)
    pile(d, 2133, text("DOBÓPAKLI", "DISCARD PILE"), True)
    for side in (-1, 1):
        d.line((1280+side*295, 137, 1280+side*520, 137), GOLD, 2)
        diamond(d, 1280+side*285, 137, 9, LIGHT)

    x, y = HEART
    d.circle(HEART, 298, INK, GOLD, 5)
    for i in range(120):
        a = math.pi*i/60
        d.line([(x+r*math.cos(a), y+r*math.sin(a)) for r in (273, 290 if i%3 == 0 else 282)], GOLD, 2)
    d.circle(HEART, 268, outline=BRASS, width=3)
    d.circle(HEART, 222, outline=GOLD, width=5)
    for r in range(210, 0, -1):
        d.circle(HEART, r, mix((177, 43, 61), (49, 9, 34), (r/210)**2))
    d.circle(HEART, 205, outline="#d07c58", width=2)
    for sign in (-1, 1):
        diamond(d, x, y+sign*296, 24, BRASS)
        diamond(d, x, y+sign*296, 15, LIGHT)
    for dx in (-16, 16):
        d.circle((x+dx, y-116), 21, LIGHT)
    d.polygon([(x-33, y-103), (x+33, y-103), (x, y-71)], LIGHT)
    for (x, y), name, attack in [(ATTACK, text("SEBZÉS", "ATTACK"), True),
                                  (INFLUENCE, text("BEFOLYÁS", "INFLUENCE"), False)]:
        panel(d, x, y, 294, 108, 31, (5, 15, 31, 241))
        panel(d, x, y, 284, 98, 26, None, BRASS)
        label(d, (x, y+54), name, 29, LIGHT)
        if attack:
            d.polygon([(x-70,y-71), (x-118,y-15), (x-90,y-15), (x-106,y+22),
                       (x-49,y-41), (x-78,y-41)], "#8de4fa")
        else:
            d.circle((x-85, y-24), 37, "#b77829", LIGHT, 4)
            d.circle((x-85, y-24), 28, "#df9f36", BRASS, 3)
            diamond(d, x-85, y-24, 18, LIGHT)
    panel(d, 1280, 1275, 218, 62, 38, "#402939", GOLD)
    panel(d, 1280, 1275, 207, 52, 33, None, BRASS)
    label(d, (1280, 1272), text("Kör vége", "End turn"), 46, LIGHT, True)
    for dx in (-162, 162):
        diamond(d, 1280+dx, 1275, 9, GOLD)
    return image


def render(name, health, attack, influence, paused, full, can_undo):
    image = backdrop().copy()
    d = ImageDraw.Draw(image)
    label(d, (1260, 130), name, 68, LIGHT, True, 430)
    d.line((1508, 153, 1544, 117), GOLD, 10)
    d.polygon([(1500, 161), (1504, 148), (1513, 156)], LIGHT)
    x, y = HEART
    for i in range(10):
        start = i*36 - 88
        d.arc((x-258, y-258, x+258, y+258), start, start+32,
              "#f16060" if i < health else "#402333", 25)
        if i < health:
            d.arc((x-256, y-256, x+256, y+256), start, start+32, "#ffbb87", 4)
    label(d, (x, y-7), str(health), 170, WHITE, True)
    status = text("ÉLETERŐ", "HEALTH") if health else text("ÁJULT", "STUNNED")
    label(d, (x, y+121), status, 32, LIGHT)
    dial(d, x-390, y, 64, False, health > 0)
    dial(d, x+390, y, 64, True, health < 10)
    for (x, y), value in ((ATTACK, attack), (INFLUENCE, influence)):
        label(d, (x+40, y-36), str(value), 85, WHITE, True, 146)
        dial(d, x-211, y, 52, False, value > 0)
        dial(d, x+211, y, 52, True)
    for x in (166, 286):
        d.circle((x, 137), 47, INK, BRASS, 3)
    undo = LIGHT if can_undo else BRASS
    d.arc((155, 128, 190, 158), -90, 90, undo, 5)
    d.line((152, 130, 174, 130), undo, 5)
    d.polygon([(141, 130), (161, 114), (161, 146)], undo)
    d.arc((265, 116, 307, 158), -110, 180, LIGHT, 5)
    d.polygon([(260, 117), (282, 105), (282, 129)], LIGHT)
    display_controls(d, paused, full)
    return image


def display_controls(d, paused, full, origin=(2274, 137)):
    x, y = origin
    for cx in (x, x+120):
        d.circle((cx, y), 47, INK, BRASS, 3)
    if paused:
        d.polygon([(x-12, y-21), (x-12, y+21), (x+21, y)], LIGHT)
    else:
        for cx in (x-9, x+9):
            d.line((cx, y-18, cx, y+18), LIGHT, 7)
    for dx in (-1, 1):
        for dy in (-1, 1):
            a, b = (6, 21) if full else (21, 6)
            d.line([(x+120+dx*i, y+dy*j) for i, j in ((a,b), (a,a), (b,a))], LIGHT, 5)
