"""Original night landscape. Generated once, without downloads or image assets."""

import math
import random

from PIL import Image, ImageDraw, ImageFilter


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def sky():
    stops = [(0, (6, 11, 28)), (140, (13, 36, 64)), (290, (31, 86, 108)),
             (392, (99, 154, 160)), (456, (235, 173, 111)), (720, (6, 12, 24))]
    strip = Image.new("RGB", (1, 720))
    for (y0, a), (y1, b) in zip(stops, stops[1:]):
        for y in range(y0, y1):
            strip.putpixel((0, y), mix(a, b, (y - y0) / (y1 - y0)))
    return strip.resize((2560, 1440))


def landscape(moon=(750, 300)):
    rng = random.Random(47)
    image = sky()
    draw = ImageDraw.Draw(image, "RGBA")

    # A halo behind the pale moon, and wisps of high cloud.
    for radius in range(410, 60, -6):
        draw.circle(moon, radius, (128, 209, 226, 4))
    for _ in range(1250):
        x, y = rng.randrange(2560), rng.randrange(790)
        draw.circle((x, y), rng.choice((1, 1, 1, 2)), (230, 251, 255, rng.randrange(50, 220)))
    draw.circle(moon, 65, "#fff1c9")
    for _ in range(120):
        x, y = rng.randint(-56, 56), rng.randint(-56, 56)
        if x*x + y*y < 52**2:
            draw.circle((moon[0]+x, moon[1]+y), rng.randint(2, 12), (178, 160, 123, 26))
    mist = Image.new("RGBA", image.size)
    clouds = ImageDraw.Draw(mist)
    for _ in range(115):
        x, y = rng.randrange(2650), rng.randrange(270, 900)
        clouds.ellipse((x-220, y, x+85, y+rng.randint(6, 32)), (166, 213, 225, rng.randrange(10, 54)))
    mist = mist.filter(ImageFilter.GaussianBlur(9))
    image.paste(mist, mask=mist)

    # Broken mountain ridges, getting darker towards the viewer.
    def ridge(x, y, end, height):
        if end-x <= 5:
            return [(x, y)]
        mid = (x+end)//2
        peak = (y+height)/2 + rng.uniform(-1, 1) * (end-x)**0.78
        return ridge(x, y, mid, peak) + ridge(mid, peak, end, height)

    for level, color in enumerate(("#45758a", "#2b506a", "#19354d", "#112538")):
        base = 730 + 88 * level

        def slope(i):
            return base - abs(1280-i)*0.19 + 88*math.sin(i/122 + level*3)

        points = []
        for x in range(0, 2560, 320):
            points.extend(ridge(x, slope(x), x+320, slope(x+320)))
        draw.polygon(points + [(2560, slope(2560)), (2560, 1440), (0, 1440)], color)

    def tower(x, y, width):
        wall = "#101e31"
        draw.rectangle((x-width, y, x+width, 1050), wall)
        draw.rectangle((x-width, y, x, 1050), "#15283c")
        draw.polygon([(x-width-11, y), (x, y-4*width), (x+width+11, y)], wall)
        draw.line((x, y-4*width-25, x, y), wall, 4)
        for row in range(y+18, 930, 46):
            for col in range(x-width+9, x+width-4, 16):
                draw.rounded_rectangle((col, row, col+5, row+14), 3,
                                       "#ffc67b" if rng.random() < 0.35 else "#091727")

    for x, y, width in [(1695, 663, 29), (1794, 484, 44), (1740, 585, 30),
                        (1850, 588, 31), (1635, 770, 22)]:
        tower(x, y, width)

    for band, color in enumerate(("#102138", "#0a182a", "#060e1c")):
        for x in range(-30, 2630, 9):
            y = 1110 + band*120 - int(360 * (abs(x-1280)/1280)**2)
            h = rng.randint(38, 174) + int(200 * (abs(x-1280)/1280)**7)
            draw.rectangle((x-6, y, x+6, 1440), color)
            for branch in range(7):
                top = y-h + branch*h//9
                w = (branch+2)*h//48
                draw.polygon([(x, top), (x-w, top+h//3), (x+w, top+h//3)], color)
    for y in range(1040, 1440):
        draw.line((0, y, 2560, y), (5, 10, 22, int((y-1040)*0.5)))
    return image
