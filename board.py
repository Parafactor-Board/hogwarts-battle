"""Shared board and individual player mat for use alongside physical cards."""

import ctypes
import json
import math
import os
import random
import sys
import time
import tkinter as tk
from collections import deque
from dataclasses import dataclass, replace
from functools import lru_cache
from tkinter import messagebox, simpledialog, ttk

from PIL import Image, ImageTk

import backgrounds
from art import ATTACK, HEART, INFLUENCE, LIGHT, render, text
from locations import PLACES
from table import (CONTROL_ORIGIN, DEFAULT_SIZES, DIVIDER, SIZE_LIMITS, TABLE_SIZE, ZOOM_CENTER,
                   load_sizes, render_table, save_sizes, valid_sizes)
from view import MAX_ZOOM, MIN_ZOOM, SETTINGS, View


@dataclass(frozen=True)
class Player:
    health: int = 10
    attack: int = 0
    influence: int = 0

    def change(self, field, amount):
        value = max(0, getattr(self, field) + amount)
        if field == "health":
            value = min(10, value)
        return replace(self, **{field: value})

    def end_turn(self):
        return Player(health=self.health or 10)


def table_area():
    try:
        settings = json.loads(os.getenv("KERET_TABLE_SCREEN", "{}"))
        if isinstance(settings, dict) and settings.get("connected"):
            x, y, w, h = map(int, settings["visible"])
            if w > 0 and h > 0:
                return x, y, w, h
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    return None


MIST_WIDTHS = (720, 620, 560)


@lru_cache(maxsize=len(MIST_WIDTHS))
def mist_texture(seed):
    """A thin, feathered wisp. Generate its soft density variations only once."""
    rng = random.Random(seed)
    size = (256, 64)
    noise = Image.frombytes("L", (16, 8), rng.randbytes(16*8)).resize(size, Image.Resampling.BICUBIC)
    alpha = bytearray()
    for y in range(size[1]):
        for x in range(size[0]):
            u = x / (size[0]-1)
            v = y / (size[1]-1)
            center = 0.5 + 0.09*math.sin(8*u+seed) + 0.05*math.cos(17*u-seed)
            density = math.exp(-((v-center)/0.19)**2) * math.sin(math.pi*u)**2
            alpha.append(round(density * (5 + 19*noise.getpixel((x, y))/255)))
    image = Image.new("RGBA", size, (173, 201, 212))
    image.putalpha(Image.frombytes("L", size, bytes(alpha)))
    return image


def mist_positions(t):
    # Bounded drift keeps every soft edge inside the mat, without wraparound jumps.
    for i, (x, y) in enumerate(((540, 460), (1320, 560), (800, 755),
                                (1370, 955), (525, 1110), (1080, 1210))):
        phase = t*(0.047 + i*0.006) + i*2.4
        yield x + 135*math.sin(phase), y + 15*math.sin(phase*1.7+i)


# Hit areas use the same coordinates as the artwork. The physical piles are inert.
CONTROLS = {
    "undo": (166, 137, 51, 51, text("Visszavonás", "Undo")),
    "reset": (286, 137, 51, 51, text("Új játék", "New game")),
    "name": (1280, 137, 271, 55, text("Név módosítása", "Edit name")),
    "pause": (2274, 137, 51, 51, text("Animáció be/ki", "Toggle animation")),
    "full": (2394, 137, 51, 51, text("Teljes képernyő (F11)", "Full screen (F11)")),
    "end": (1280, 1275, 218, 62, text("Kör vége", "End turn")),
}
for field, (cx, cy), offset, radius, title in (
    ("health", HEART, 390, 67, text("Életerő", "Health")),
    ("attack", ATTACK, 211, 56, text("Sebzés", "Attack")),
    ("influence", INFLUENCE, 211, 56, text("Befolyás", "Influence")),
):
    for sign, direction in (("-", -1), ("+", 1)):
        CONTROLS[field+sign] = (cx+offset*direction, cy, radius, radius, f"{title} {sign}1")


class CardSizes(simpledialog.Dialog):
    def __init__(self, parent, title, sizes):
        self.initial_sizes = sizes
        super().__init__(parent, title)

    def body(self, master):
        self.fields = []
        names = (text("Helyszín és gonosz", "Locations and villains"),
                 text("Sötét varázslat", "Dark Arts"), text("Piaci lap", "Market card"))
        for column, title in enumerate((text("Típus", "Type"), text("Szélesség (mm)", "Width (mm)"),
                                        text("Magasság (mm)", "Height (mm)"))):
            ttk.Label(master, text=title).grid(row=0, column=column, padx=10, pady=8, sticky="w")
        for row, name in enumerate(names, 1):
            ttk.Label(master, text=name).grid(row=row, column=0, padx=10, sticky="w")
            pair = []
            for col, (low, high) in enumerate(SIZE_LIMITS[row-1], 1):
                entry = ttk.Spinbox(master, from_=low, to=high, increment=0.5, width=11)
                entry.grid(row=row, column=col, padx=10, pady=6, sticky="ew")
                pair.append(entry)
            self.fields.append(pair)
        self.fill(self.initial_sizes)
        return self.fields[0][0]

    def fill(self, sizes):
        for fields, pair in zip(self.fields, sizes):
            for field, value in zip(fields, pair):
                field.set(f"{value:g}")

    def buttonbox(self):
        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")
        ttk.Button(bar, text=text("Alapértékek", "Defaults"), command=lambda: self.fill(DEFAULT_SIZES)).pack(side="left")
        ttk.Button(bar, text=text("Mentés", "Save"), command=self.ok).pack(side="right")
        ttk.Button(bar, text=text("Mégse", "Cancel"), command=self.cancel).pack(side="right", padx=6)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        try:
            sizes = tuple(tuple(float(field.get().replace(",", ".")) for field in pair) for pair in self.fields)
        except ValueError:
            sizes = ()
        if not valid_sizes(sizes):
            ranges = "\n".join(f"{a}–{b} × {c}–{d} mm" for (a, b), (c, d) in SIZE_LIMITS)
            messagebox.showwarning(self.title(), text("Megengedett méretek soronként:", "Allowed ranges by row:")
                                   + "\n" + ranges, parent=self)
            return False
        self.result = sizes
        return True


class Board(tk.Toplevel):
    def __init__(self, table=False, master=None, controlled=False):
        super().__init__(master)
        self.table = table
        self.controlled = controlled
        self.index = backgrounds.current() if table else 0
        self.artwork = TABLE_SIZE if table else (2560, 1440)
        self.controls = CONTROLS
        if table:
            self.sizes = load_sizes()
            x, y = CONTROL_ORIGIN
            self.controls = {"pause": (x, y, *CONTROLS["pause"][2:]),
                             "full": (x+120, y, *CONTROLS["full"][2:]),
                             "sizes": (637, 665, 155, 39, text("Lapméretek", "Card sizes"))}
        if controlled:
            self.controls = {}
        self.view_path = SETTINGS.with_name("table.json") if table else SETTINGS
        self.title(text("Roxforti csata – Alaptábla", "Hogwarts Battle – Main board") if table else
                   text("Roxforti csata – Játékostábla", "Hogwarts Battle – Player mat"))
        self.configure(bg="#050a16")
        self.minsize(640, 360)
        self.area = table_area()
        ratio = self.artwork[0] / self.artwork[1]
        width = min(round(720*ratio), self.winfo_screenwidth()-40, round((self.winfo_screenheight()-100)*ratio))
        self.geometry(f"{width}x{round(width/ratio)}")
        self.player = Player()
        self.name = text("Játékos", "Player")
        self.history = deque(maxlen=100)
        self.full = self.paused = False
        self.hover = self.resize_job = self.animation_job = self.fade_job = None
        self.view = View.load(self.view_path)
        self.drag = self.save_job = self.frame = None
        self.canvas = tk.Canvas(self, bg="#050a16", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.make_zoom_bar()
        self.scale, self.left, self.top = 1, 0, 0
        self.motes = [(random.uniform(90, self.artwork[0]-90), random.uniform(0, 1110),
                       random.uniform(12, 47), random.uniform(0, 6.28)) for _ in range(65)]
        self.mist_images = []
        self.mist_layout = None
        self.burst = None
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", lambda _: self.highlight(None))
        if not controlled:
            self.canvas.bind("<Button-1>", self.click)
            self.canvas.bind("<B1-Motion>", self.pan)
            self.canvas.bind("<ButtonRelease-1>", self.release)
        self.bind("<MouseWheel>", lambda e: self.zoom(5 if e.delta > 0 else -5))
        for key, delta in (("plus", 1), ("KP_Add", 1), ("minus", -1), ("KP_Subtract", -1), ("0", 0), ("KP_0", 0)):
            self.bind(f"<Key-{key}>", lambda _, step=delta: self.zoom(step))
        self.bind("<F11>", lambda _: self.action("full"))
        self.bind("<Key-r>", lambda _: self.rotate())
        self.bind("<Key-R>", lambda _: self.rotate(False))
        self.bind("<Escape>", lambda _: self.full and self.action("full"))
        if not table:
            self.bind("<Control-z>", lambda _: self.action("undo"))
        elif not controlled:
            self.bind("<Key-m>", lambda _: self.action("sizes"))
        self.bind("<space>", lambda _: self.action("pause"))
        self.protocol("WM_DELETE_WINDOW", self.withdraw if controlled else self.close)
        if self.area:
            self.after_idle(self.toggle_full)
        self.after_idle(self.animate)

    def make_zoom_bar(self):
        # The bar stays on screen even if the artwork is much larger than the TV.
        self.bar = tk.Frame(self, bg="#876137", padx=1, pady=1)
        self.zoom_buttons = []
        for title, delta in (("−", -1), ("100%", 0), ("+", 1)):
            button = tk.Button(self.bar, text=title, command=lambda step=delta: self.zoom(step),
                               bg="#0d1a2c", fg=LIGHT, activebackground="#2b4054", activeforeground="white",
                               disabledforeground="#807568", cursor="hand2", relief="flat", bd=0,
                               highlightthickness=0, repeatdelay=400 if delta else 0, repeatinterval=75)
            button.pack(side="left", padx=(1 if self.zoom_buttons else 0, 0))
            self.zoom_buttons.append(button)
        self.rotate_button = tk.Button(self.bar, text="↻ 90°", command=self.rotate, bg="#0d1a2c",
                                       fg=LIGHT, activebackground="#2b4054", activeforeground="white",
                                       cursor="hand2", relief="flat", bd=0, highlightthickness=0)
        self.rotate_button.pack(side="left", padx=(1, 0))

    def zoom(self, delta):
        if delta:
            self.view.resize(delta)
        else:
            self.view = View(rotation=self.view.rotation)
        self.update_view()
        self.schedule_save()

    def rotate(self, clockwise=True):
        self.view.rotate(clockwise)
        self.canvas.delete("fx")
        self.paint()
        self.schedule_save()

    def screen_point(self, x, y):
        x, y = self.view.point(x, y, self.artwork)
        return self.left+x*self.scale, self.top+y*self.scale

    def pan(self, event):
        if self.drag is None:
            return
        x, y = self.drag
        self.shift(event.x-x, event.y-y)
        self.drag = event.x, event.y
        self.canvas.configure(cursor="fleur")

    def viewport_size(self):
        # A hidden board has no canvas geometry yet. Keep its preview in screen coordinates.
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(w, h) < 2:
            return self.area[2:] if self.area else self.artwork
        return w, h

    def shift(self, dx, dy):
        self.view.move(*self.viewport_size(), dx, dy, self.artwork)
        self.update_view(moving=True)
        self.schedule_save()

    def release(self, event):
        if self.drag is not None:
            self.drag = None
            self.canvas.configure(cursor="")
            self.schedule_save()
            self.motion(event)

    def schedule_save(self):
        if self.save_job:
            self.after_cancel(self.save_job)
        self.save_job = self.after(450, self.save_view)

    def save_view(self):
        self.save_job = None
        try:
            self.view.save(self.view_path)
        except OSError as error:
            self.title(text("A méret mentése sikertelen: ", "Could not save the view: ") + str(error))

    def close(self):
        for job in (self.animation_job, self.resize_job, self.fade_job):
            if job:
                self.after_cancel(job)
        if self.save_job:
            self.after_cancel(self.save_job)
            self.save_view()
        self.destroy()

    def toggle_full(self):
        self.full = not self.full
        if self.area:
            self.overrideredirect(self.full)
            if self.full:
                self.window_geometry = self.geometry()
                x, y, w, h = self.area
                self.geometry(f"{w}x{h}+{x}+{y}")
            else:
                self.geometry(self.window_geometry)
            self.focus_set()
        else:
            self.attributes("-fullscreen", self.full)

    def resize(self, event):
        if self.resize_job:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(60, self.fit)

    def fit(self):
        self.resize_job = None
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        size = max(13, round(min(w/1280, h/720)*18))
        for index, button in enumerate(self.zoom_buttons):
            button.configure(font=("Segoe UI", -size, "bold"), width=6 if index == 1 else 3, pady=size//3)
        self.rotate_button.configure(font=("Segoe UI", -size, "bold"), width=6, pady=size//3)
        self.paint()

    def paint(self, fade=False):
        previous = self.frame
        if self.fade_job:
            self.after_cancel(self.fade_job)
            self.fade_job = None
        if self.table:
            self.frame = render_table(self.paused, self.full, self.sizes, self.index, self.controlled)
        else:
            p = self.player
            self.frame = render(self.name, p.health, p.attack, p.influence, self.paused, self.full, bool(self.history))
        self.frame = self.view.orient(self.frame)
        if fade and previous and previous.size == self.frame.size and self.winfo_viewable() and not self.paused:
            self.crossfade(previous, time.monotonic())
        else:
            self.update_view()

    def crossfade(self, previous, start):
        fraction = (time.monotonic()-start)/0.5
        if fraction >= 1:
            self.fade_job = None
            self.update_view()
            return
        self.update_view(blended=Image.blend(previous, self.frame, fraction))
        self.fade_job = self.after(30, self.crossfade, previous, start)

    def update_view(self, moving=False, blended=None):
        self.highlight(None)
        minus, percent, plus = self.zoom_buttons
        minus.configure(state="disabled" if self.view.zoom == MIN_ZOOM else "normal")
        percent.configure(text=f"{self.view.zoom}%")
        plus.configure(state="disabled" if self.view.zoom == MAX_ZOOM else "normal")
        if self.frame is None:
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        self.scale, self.left, self.top = self.view.layout(w, h, self.artwork)
        s, x, y = self.scale, self.left, self.top
        aw, ah = self.frame.size
        if not self.table:
            if self.view.rotation == 180:
                self.bar.place(relx=0.053, rely=0.075, anchor="nw")
            else:
                self.bar.place(relx=0.947, rely=0.925, anchor="se")
        elif not self.controlled:
            cx, cy = self.screen_point(*ZOOM_CENTER)
            bw, bh = self.bar.winfo_reqwidth(), self.bar.winfo_reqheight()
            room_w, room_h = self.view.oriented_size((405, 124))
            if bw <= room_w*s and bh <= room_h*s and bw/2 <= cx <= w-bw/2 and bh/2 <= cy <= h-bh/2:
                self.bar.place(x=round(cx), y=round(cy), anchor="center")
            else:
                self.bar.place(x=w-8, y=8, anchor="ne")
        # Only resample the visible rectangle, even at 250% on a 4K screen.
        box = (max(0, -x/s), max(0, -y/s), min(aw, (w-x)/s), min(ah, (h-y)/s))
        size = (max(1, min(w, round(aw*s))), max(1, min(h, round(ah*s))))
        self.canvas.coords(self.image_id, max(0, x), max(0, y))
        if moving and self.view.zoom <= 100:
            return
        frame = blended if blended is not None else self.frame
        self.photo = ImageTk.PhotoImage(frame.resize(size, Image.Resampling.BILINEAR, box))
        self.canvas.itemconfigure(self.image_id, image=self.photo)

    def target(self, event):
        x, y = (event.x-self.left)/self.scale, (event.y-self.top)/self.scale
        for key, (cx, cy, w, h, _) in self.controls.items():
            cx, cy = self.view.point(cx, cy, self.artwork)
            w, h = self.view.oriented_size((w, h))
            if abs(cx-x) <= w and abs(cy-y) <= h:
                if key == "undo" and not self.history:
                    return None
                if key.endswith("-") and not getattr(self.player, key[:-1]):
                    return None
                if key == "health+" and self.player.health == 10:
                    return None
                return key
        return None

    def motion(self, event):
        self.highlight(self.target(event))

    def highlight(self, key):
        if key == self.hover:
            return
        self.hover = key
        self.canvas.delete("hover")
        self.canvas.configure(cursor="hand2" if key else "")
        if not key:
            return
        cx, cy, w, h, title = self.controls[key]
        s = self.scale
        x, y = self.screen_point(cx, cy)
        if w == h:
            self.canvas.create_oval(x-w*s, y-h*s, x+w*s, y+h*s, outline=LIGHT, width=2, tags="hover")
        else:
            self.canvas.create_line(*self.screen_point(cx-w/2, cy+h), *self.screen_point(cx+w/2, cy+h),
                                    fill=LIGHT, width=2, tags="hover")
        if cy == 137:
            self.canvas.create_text(*self.screen_point(min(2310, max(250, cx)), cy+86), angle=-self.view.rotation,
                                    text=title, fill=LIGHT,
                                    font=("Segoe UI", -max(11, int(29*s)), "bold"), tags="hover")

    def click(self, event):
        key = self.target(event)
        if key:
            self.action(key)
            self.motion(event)
        else:
            self.drag = event.x, event.y

    def action(self, key):
        self.highlight(None)
        current = self.player
        if key == "full":
            self.toggle_full()
        elif key == "pause":
            self.paused = not self.paused
            if self.paused:
                self.canvas.delete("fx")
                self.burst = None
                if self.animation_job:
                    self.after_cancel(self.animation_job)
            else:
                self.animate()
        elif key == "sizes":
            sizes = CardSizes(self, self.controls[key][-1], self.sizes).result
            if sizes is not None:
                self.sizes = sizes
                try:
                    save_sizes(sizes)
                except OSError as error:
                    messagebox.showwarning(self.title(), str(error), parent=self)
        elif key == "name":
            name = simpledialog.askstring(text("Játékos", "Player"), text("Név:", "Name:"),
                                          parent=self, initialvalue=self.name)
            if name and name.strip():
                self.name = name.strip()[:24]
        elif key == "undo":
            if not self.history:
                return
            self.player = self.history.pop()
        elif key == "reset":
            if not messagebox.askyesno(text("Új játék", "New game"),
                                       text("Visszaállítod a kezdőértékeket?", "Reset all counters?"), parent=self):
                return
            self.player = Player()
        elif key == "end":
            self.player = current.end_turn()
        else:
            self.player = current.change(key[:-1], 1 if key[-1] == "+" else -1)
        if current != self.player and key != "undo":
            self.history.append(current)
        if not self.paused:
            self.burst = None
            if key == "end" or (key[-1] in "+-" and current != self.player):
                x, y = CONTROLS[key][:2]
                self.burst = (time.monotonic(), x, y, key[-1] == "-")
        self.paint()

    def draw_mist(self, t):
        s = self.scale
        if (s, self.view.rotation) != self.mist_layout:
            self.mist_images = []
            for i, width in enumerate(MIST_WIDTHS):
                size = max(1, round(width*s)), max(1, round(width*s/4))
                texture = mist_texture(i).resize(size, Image.Resampling.BILINEAR)
                self.mist_images.append(ImageTk.PhotoImage(self.view.orient(texture), master=self.canvas))
            self.mist_layout = s, self.view.rotation
        for i, (x, y) in enumerate(mist_positions(t)):
            sprite = self.mist_images[i % len(self.mist_images)]
            self.canvas.create_image(*self.screen_point(x, y), image=sprite, tags="fx")

    def animate(self):
        if self.paused:
            return
        if not self.winfo_viewable():
            self.animation_job = self.after(150, self.animate)
            return
        c, s, t = self.canvas, self.scale, time.monotonic()
        c.delete("fx")
        point = self.screen_point

        def spark(x, y, r, color):
            c.create_polygon(*point(x, y-r), *point(x+r*0.3, y), *point(x, y+r), *point(x-r*0.3, y),
                             fill=color, tags="fx")
            c.create_line(*point(x-r*0.62, y), *point(x+r*0.62, y), fill=color, tags="fx")

        weather = PLACES[self.index].weather if self.table else "glow"
        motes = self.motes
        if weather == "mist":
            self.draw_mist(t)
            motes = ()
        for x, y, speed, phase in motes:
            if weather == "rain":
                y = 68 + (y+t*speed*12) % 1280
                c.create_line(*point(x, y), *point(x-5, y+21), fill="#7695ad", tags="fx")
                continue
            if weather == "snow":
                y = 68 + (y+t*speed*2) % 1280
                x += 42*math.sin(t+phase)
                px, py = point(x, y)
                r = max(1, speed*s/9)
                c.create_oval(px-r, py-r, px+r, py+r, fill="#e0f3fd", outline="", tags="fx")
                continue
            x += 20*math.sin(t*0.7+phase)
            y = 220 + (y-t*speed) % 1110
            shine = math.sin(t*1.8+phase)
            if shine > 0 and (self.table or x < 680 or x > 1880 or y < 320):
                spark(x, y, 7*shine+1, LIGHT if shine > 0.8 else "#c09152")
        if self.table:
            distance = 348 + 193*math.sin(t*0.37)
            for side in (-1, 1):
                spark(637+side*distance, 864, 15, LIGHT)
            spark(DIVIDER, 720+625*math.sin(t*0.23), 18, LIGHT)
        else:
            for i in range(2):
                a = t*0.42 + i*math.pi
                spark(HEART[0]+293*math.cos(a), HEART[1]+293*math.sin(a), 19+4*math.sin(t*3), LIGHT)
        if self.burst:
            start, x, y, negative = self.burst
            progress = (t-start)/0.62
            if progress < 1:
                for i in range(12):
                    a = i*math.pi/6 + progress*0.3
                    r = 55 + 83*progress
                    spark(x+r*math.cos(a), y+r*math.sin(a), 18*(1-progress), "#ff967c" if negative else LIGHT)
            else:
                self.burst = None
        self.animation_job = self.after(33, self.animate)


if __name__ == "__main__":
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    window = Board(table="--table" in sys.argv[1:], master=root)
    root.wait_window(window)
    root.destroy()
