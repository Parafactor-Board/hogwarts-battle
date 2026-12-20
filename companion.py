"""Desktop controller for the non-interactive table display."""

import ctypes
import os
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

import backgrounds
import image_search
from art import text
from board import Board, CardSizes
from locations import PLACES, YEARS, first, position
from music import MusicServer
from table import save_sizes, surface


BG, SIDE, BOX, HOVER = "#0b1422", "#121f31", "#21344a", "#304864"
GOLD, WHITE, MUTED = "#f5ce89", "#f7f2e8", "#b9c9da"


def label(parent, title, size=11, shade=WHITE, bold=False, **options):
    return tk.Label(parent, text=title, fg=shade, bg=parent["bg"], anchor="w",
                    font=("Segoe UI", size, "bold" if bold else "normal"), **options)


def button(parent, title, action, primary=False, **options):
    return tk.Button(parent, text=title, command=action, font=("Segoe UI", 10, "bold"),
                     bg=GOLD if primary else BOX, fg=BG if primary else WHITE,
                     disabledforeground="#8798aa", activebackground=HOVER, activeforeground=WHITE,
                     cursor="hand2", borderwidth=0, highlightthickness=1, highlightcolor=GOLD,
                     highlightbackground=parent["bg"], padx=9, pady=6, **options)


class PhotoPicker(tk.Toplevel):
    PER_PAGE = 6

    def __init__(self, parent, index):
        super().__init__(parent)
        self.index = index
        self.place = PLACES[index]
        self.current = backgrounds.credit(index)
        self.result = None
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.photos = []
        self.selected = None
        self.page = 0
        self.saving = False
        self.importing = False
        self.web_status = text("Fotók keresése…", "Searching for photos…")
        self.title(text("Háttér kiválasztása", "Choose a background"))
        self.transient(parent)
        self.configure(bg=BG, padx=16, pady=12)
        self.resizable(False, False)
        width = min(268, (self.winfo_screenwidth()-110)//3, (self.winfo_screenheight()-335)*2//3)
        self.size = width, width*3//4
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x")
        label(head, self.place.name, 16, GOLD, True).pack(side="left")
        self.next = button(head, "›", lambda: self.turn(1), width=2)
        self.next.pack(side="right")
        self.counter = label(head, "", 10, MUTED)
        self.counter.pack(side="right", padx=10)
        self.prev = button(head, "‹", lambda: self.turn(-1), width=2)
        self.prev.pack(side="right")
        self.status = label(self, self.web_status, 10, MUTED)
        self.status.pack(fill="x", pady=(4, 6))
        grid = tk.Frame(self, bg=BG)
        grid.pack()
        self.tiles = []
        for n in range(self.PER_PAGE):
            cell = tk.Frame(grid, bg=SIDE, width=width+6, height=self.size[1]+33)
            cell.grid(row=n//3, column=n%3, padx=4, pady=4)
            cell.pack_propagate(False)
            tile = button(cell, "", lambda slot=n: self.select(slot), compound="top")
            tile.configure(padx=0, pady=0, highlightthickness=0, font=("Segoe UI", 10))
            self.tiles.append(tile)
        self.details = label(self, text("Válassz egy képet a háttérhez.", "Select a photo for the background."),
                             10, WHITE, height=2, wraplength=width*3, justify="left")
        self.details.pack(fill="x", pady=6)
        caption = text("Háttér cseréje", "Replace background") if self.current else text(
            "Beállítás háttérként", "Apply background")
        self.apply = button(self, caption, self.download, True, state="disabled")
        self.apply.pack(side="right")
        button(self, text("Mégse", "Cancel"), self.close).pack(side="left")
        self.add = button(self, text("Filmképek hozzáadása…", "Add film stills…"), self.choose_stills)
        self.add.pack(side="left", padx=8)
        self.remove = button(self, text("Kivétel a galériából", "Remove from gallery"), self.remove_still)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _: self.close())
        self.bind("<Left>", lambda _: self.turn(-1))
        self.bind("<Right>", lambda _: self.turn(1))
        self.render()
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width()-self.winfo_reqwidth())//2
        y = parent.winfo_rooty() + (parent.winfo_height()-self.winfo_reqheight())//2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        self.focus_set()
        self.poll_job = self.after(70, self.poll)
        threading.Thread(target=self.fetch, daemon=True).start()

    def fetch(self, item=None):
        # Worker threads only return data. Closing the window cannot commit a pending choice.
        try:
            if item is None:
                for still in backgrounds.stills(self.index, self.size, self.stop):
                    self.events.put(("tile", still))
                for candidate, preview in image_search.gallery(self.place, self.stop):
                    self.events.put(("tile", (candidate, backgrounds.fit_photo(preview, self.size))))
                self.events.put(("done", None))
            elif item.get("still"):
                picture = backgrounds.open_photo(backgrounds.still_path(self.index, item["still"]))
                self.events.put(("ready", (picture, item)))
            else:
                picture, credit = image_search.download_photo(item, self.stop)
                credit["chosen_for"] = self.place.english
                self.events.put(("ready", (picture, credit)))
        except image_search.Cancelled:
            pass
        except Exception as error:
            self.events.put(("error" if item else "done", str(error)))

    def choose_stills(self):
        files = filedialog.askopenfilenames(parent=self, title=self.place.name,
                                            filetypes=[(text("Filmképek", "Film stills"), "*.jpg *.jpeg *.png *.webp")])
        if not files:
            return
        self.importing = True
        self.selected = None
        self.page = 0
        self.details.configure(text=text("Filmképek hozzáadása…", "Adding film stills…"))
        self.render()
        threading.Thread(target=self.import_stills, args=(files,), daemon=True).start()

    def import_stills(self, files):
        errors = []
        for filename in files:
            if self.stop.is_set():
                return
            try:
                item, picture = backgrounds.add_still(self.index, filename)
                self.events.put(("new_still", (item, backgrounds.fit_photo(picture, self.size))))
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                errors.append(str(error))
        self.events.put(("imported", errors))

    def remove_still(self):
        item = self.photos[self.selected][0]
        try:
            backgrounds.still_path(self.index, item["still"]).unlink(missing_ok=True)
        except OSError as error:
            messagebox.showerror(self.place.name, str(error), parent=self)
            return
        self.photos.pop(self.selected)
        self.selected = None
        self.page = min(self.page, max(0, len(self.photos)-1)//self.PER_PAGE)
        self.details.configure(text=text("A galéria másolatát töröltem. Az eredeti kép és a háttér megmaradt.",
                                         "Gallery copy removed. Your original and active background are unchanged."))
        self.render()

    def is_current(self, item):
        key = "still" if item.get("still") else "pageid"
        return item[key] == self.current.get(key)

    def render(self):
        count = len(self.photos)
        busy = self.saving or self.importing
        local = sum("still" in item for item, _ in self.photos)
        prefix = text(f"{local} saját filmkép · ", f"{local} local stills · ") if local else ""
        self.status.configure(text=prefix+self.web_status)
        self.add.configure(state="disabled" if busy else "normal")
        pages = max(1, (count+self.PER_PAGE-1)//self.PER_PAGE)
        self.counter.configure(text=f"{self.page+1} / {pages}")
        self.prev.configure(state="normal" if self.page and not busy else "disabled")
        self.next.configure(state="normal" if self.page+1 < pages and not busy else "disabled")
        for slot, tile in enumerate(self.tiles):
            n = self.page*self.PER_PAGE+slot
            if n >= count:
                tile.pack_forget()
                tile.master.configure(bg=SIDE)
                continue
            item, photo = self.photos[n]
            if self.is_current(item):
                caption = text("Jelenlegi háttér", "Current background")
            elif item.get("still"):
                caption = text("Saját filmkép", "Local film still")
            elif item["pageid"] in self.place.pages:
                caption = self.place.subject.split(" · ")[0]
            else:
                caption = text("Név szerinti találat", "Title match")
            chosen = self.selected == n
            tile.master.configure(bg=GOLD if chosen else BOX)
            tile.configure(image=photo, text=caption, bg=GOLD if chosen else BOX,
                           fg=BG if chosen else WHITE, state="disabled" if busy else "normal")
            tile.pack(fill="both", expand=True, padx=3, pady=3)
        self.apply.configure(state="normal" if self.selected is not None and not busy else "disabled")
        if self.selected is not None and self.photos[self.selected][0].get("still") and not busy:
            self.remove.pack(side="left")
        else:
            self.remove.pack_forget()

    def turn(self, delta):
        if self.saving or self.importing or not 0 <= (self.page+delta)*self.PER_PAGE < len(self.photos):
            return
        self.page += delta
        self.selected = None
        self.details.configure(text=text("Válassz egy képet a háttérhez.", "Select a photo for the background."))
        self.render()

    def select(self, slot):
        self.selected = self.page*self.PER_PAGE+slot
        item = self.photos[self.selected][0]
        source = text("Saját filmkép", "Local film still") if item.get("still") else (
            f"{item['author'][:60]} · {item['license']}")
        self.details.configure(text=f"{item['title'][:78]}\n{source}")
        self.render()

    def download(self):
        item = self.photos[self.selected][0]
        if self.is_current(item):
            self.close()
            return
        self.saving = True
        self.render()
        self.details.configure(text=text("Kiválasztott kép betöltése…", "Loading selected photo…"))
        threading.Thread(target=self.fetch, args=(item,), daemon=True).start()

    def poll(self):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event in ("tile", "new_still"):
                item, preview = value
                if item.get("still") and any(p.get("still") == item["still"] for p, _ in self.photos):
                    continue
                pos = 0 if event == "new_still" else len(self.photos)
                self.photos.insert(pos, (item, ImageTk.PhotoImage(preview, master=self)))
            elif event == "imported":
                self.importing = False
                self.details.configure(text=text("Válassz egy képet a háttérhez.", "Select a photo for the background."))
                if value:
                    messagebox.showwarning(self.place.name, "\n".join(value[:3]), parent=self)
            elif event == "done":
                count = sum("pageid" in item for item, _ in self.photos)
                msg = text(f"{count} fotó · Wikimedia Commons", f"{count} photos · Wikimedia Commons")
                if value:
                    msg += " · " + value[:62]
                elif not count:
                    msg = text("Nincs webes találat.", "No web results.")
                self.web_status = msg
            elif event == "ready":
                self.result = value
                self.close()
                return
            elif event == "error":
                self.saving = False
                self.details.configure(text=text("Sikertelen betöltés: ", "Could not load image: ")+value)
            self.render()
        self.poll_job = self.after(70, self.poll)

    def close(self):
        self.stop.set()
        self.after_cancel(self.poll_job)
        self.destroy()


class Companion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(text("Roxforti csata – Útitárs", "Hogwarts Battle – Companion"))
        self.configure(bg=BG)
        self.minsize(850, 610)
        self.geometry(f"1020x{min(735, max(610, self.winfo_screenheight()-95))}")
        self.board = Board(table=True, master=self, controlled=True)
        if not self.board.area:
            self.board.withdraw()
        self.board.protocol("WM_DELETE_WINDOW", self.toggle_table)
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.use_ai = tk.BooleanVar(value=True)
        self.preview_job = None
        self.preview_scale = 1.0
        self.music = None
        self.sidebar()
        self.controls_panel()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Left>", lambda _: self.step(-1))
        self.bind("<Right>", lambda _: self.step(1))
        self.board.bind("<Unmap>", lambda _: self.after_idle(self.sync_controls))
        self.board.bind("<Map>", lambda _: self.after_idle(self.sync_controls))
        self.after(150, self.poll)

    def sidebar(self):
        side = tk.Frame(self, bg=SIDE, padx=18, pady=10)
        side.pack(side="left", fill="y")
        title = tk.Frame(side, bg=SIDE)
        title.pack(fill="x")
        label(title, text("Roxforti csata", "Hogwarts Battle"), 19, GOLD, True).pack(side="left")
        self.music_menu = tk.Menu(self, tearoff=False, bg=BOX, fg=WHITE, activebackground=HOVER,
                                  activeforeground=GOLD, font=("Segoe UI", 11))
        for provider in ("YouTube", "Spotify"):
            self.music_menu.add_command(label=provider, command=lambda name=provider: self.open_music(name))
        self.music_button = button(title, text("♫  Zene ▾", "♫  Music ▾"), self.choose_music)
        self.music_button.pack(side="right", padx=(8, 0))
        self.music_controls(side)
        label(side, text("TANÉV", "YEAR"), 10, MUTED, True).pack(fill="x", pady=(6, 3))
        years = tk.Frame(side, bg=SIDE)
        years.pack(fill="x")
        self.years = []
        for i in range(len(YEARS)):
            year = button(years, str(i+1), lambda n=i: self.choose(first(n)), width=2)
            year.pack(side="left", padx=1, expand=True, fill="x")
            self.years.append(year)
        self.places = []
        label(side, text("HELYSZÍNEK", "LOCATIONS"), 10, MUTED, True).pack(fill="x", pady=(8, 3))
        places = tk.Frame(side, bg=SIDE)
        places.pack(fill="x")
        for i in range(max(map(len, YEARS))):
            row = button(places, "", lambda n=i: self.choose(first(position(self.board.index)[0])+n),
                         anchor="w", width=30)
            self.places.append(row)
        label(side, text("HÁTTÉRKÉPEK", "BACKGROUNDS"), 10, MUTED, True).pack(fill="x", pady=(10, 4))
        self.subject = label(side, "", 10, GOLD, wraplength=275, justify="left")
        self.subject.pack(fill="x", pady=(0, 3))
        self.find = button(side, text("Helyszínfotók keresése…", "Find location photos…"), self.pick_photo)
        self.find.pack(fill="x", pady=2)
        self.ai = tk.Checkbutton(side, text=text("AI az automatikus letöltéshez", "AI for automatic downloads"), variable=self.use_ai,
                                 font=("Segoe UI", 10), bg=SIDE, fg=WHITE, selectcolor=BOX, activebackground=SIDE,
                                 activeforeground=GOLD, anchor="w", cursor="hand2", highlightthickness=0)
        self.ai.pack(fill="x", pady=(5, 0))
        self.batch = button(side, "", self.download)
        self.batch.pack(fill="x", pady=2)
        self.local = button(side, text("Saját kép importálása…", "Import photo…"), self.import_photo)
        self.local.pack(fill="x", pady=2)
        self.source = button(side, text("Kép forrása és licence", "Photo credit and license"), self.show_credit)
        self.source.pack(fill="x", pady=2)
        self.status = label(side, "", 10, MUTED, wraplength=275, justify="left")
        self.status.pack(fill="x", pady=(3, 0))
        side.bind("<Configure>", self.fit_sidebar)

    def fit_sidebar(self, event):
        compact = event.height < 680 * self.winfo_fpixels("1i") / 96
        if compact != getattr(self, "compact", None):
            self.compact = compact
            for control in (*self.years, *self.places, self.find, self.batch, self.local, self.source):
                control.configure(pady=2 if compact else 6)

    def music_controls(self, side):
        panel = tk.Frame(side, bg=SIDE)
        panel.pack(side="bottom", fill="x", pady=(5, 0))
        info = tk.Frame(panel, bg=SIDE)
        info.pack(fill="x", pady=(0, 4))
        self.provider = label(info, "", 10, GOLD, True)
        self.provider.pack(side="left")
        self.music_name = label(info, "", 10, MUTED, width=1)
        self.music_name.pack(side="left", fill="x", expand=True, padx=(6, 0))
        controls = tk.Frame(panel, bg=SIDE)
        controls.pack(fill="x")
        self.transport = {}
        for column, (key, title) in enumerate((("previous", "⏮"), ("restart", "↺"), ("play", ""),
                                               ("next", "⏭"), ("stop", "■"))):
            widget = button(controls, title, lambda action=key: self.control_music(action), primary=key == "play")
            if key != "play":
                widget.configure(font=("Segoe UI Symbol", 12), width=2, pady=4)
            controls.columnconfigure(column, weight=1 if key == "play" else 0)
            widget.grid(row=0, column=column, sticky="nsew", padx=(0, 4 if key != "stop" else 0))
            self.transport[key] = widget
        self.shown_music = ()
        self.sync_music()

    def sync_music(self):
        state = self.music.remote.status() if self.music else None
        if state == self.shown_music:
            return
        self.shown_music = state
        service, name, mode, can_step = state or (text("Zene", "Music"), text("Válassz egy listát", "Choose a playlist"),
                                                  "idle", False)
        self.provider.configure(text=service)
        self.music_name.configure(text=text("Vezérlés a böngészőben", "Use browser controls") if mode == "local" else name)
        spotify = service == "Spotify"
        ready = mode in ("playing", "paused")
        for key, symbol, caption in (("previous", "⏮", text("Előző lista", "Prev list")),
                                     ("next", "⏭", text("Köv. lista", "Next list"))):
            self.transport[key].configure(text=caption if spotify else symbol,
                                          font=("Segoe UI", 9, "bold") if spotify else ("Segoe UI Symbol", 12),
                                          width=0 if spotify else 2, padx=5 if spotify else 9,
                                          state="normal" if ready and can_step else "disabled")
        if spotify:
            self.transport["restart"].grid()
            self.transport["restart"].configure(state="normal" if ready else "disabled", padx=5)
        else:
            self.transport["restart"].grid_remove()
        title = text("Ⅱ  Szünet", "Ⅱ  Pause") if mode == "playing" else text("▶  Lejátszás", "▶  Play")
        if spotify:
            title = "Ⅱ" if mode == "playing" else "▶"
        elif mode == "loading":
            title = text("Betöltés…", "Loading…")
        self.transport["play"].configure(text=title, state="normal" if ready or not state else "disabled")
        self.transport["stop"].configure(state="normal" if state else "disabled")

    def control_music(self, action):
        if not self.shown_music:
            self.choose_music(self.transport["play"])
            return
        if action == "play" and self.shown_music[2] == "playing":
            action = "pause"
        self.music.remote.send(action)

    def controls_panel(self):
        main = tk.Frame(self, bg=BG, padx=18, pady=16)
        main.pack(fill="both", expand=True)
        top = tk.Frame(main, bg=BG)
        top.pack(fill="x")
        self.table_button = button(top, "", self.toggle_table)
        self.table_button.pack(side="right")
        self.heading = label(top, "", 16, WHITE, True)
        self.heading.pack(side="left")
        nav = tk.Frame(main, bg=BG)
        nav.pack(side="bottom", fill="x", pady=(14, 0))
        self.prev = button(nav, text("‹  Előző", "‹  Previous"), lambda: self.step(-1))
        self.prev.pack(side="left")
        self.next = button(nav, text("Következő helyszín  ›", "Next location  ›"), lambda: self.step(1), True)
        self.next.pack(side="right")
        self.count = label(nav, "", 11, MUTED)
        self.count.pack(side="left", padx=12)
        tools = tk.Frame(main, bg=BG)
        tools.pack(side="bottom", fill="x")
        self.pause = button(tools, "", lambda: self.command("pause"))
        self.pause.pack(side="left")
        self.full = button(tools, "", lambda: self.command("full"))
        self.full.pack(side="left", padx=5)
        button(tools, text("Lapméretek", "Card sizes"), self.edit_sizes).pack(side="right")
        self.zoom = []
        for title, amount in (("+", 1), ("100%", 0), ("−", -1)):
            control = button(tools, title, lambda delta=amount: self.board.zoom(delta),
                             repeatdelay=350 if amount else 0, repeatinterval=90)
            control.pack(side="right", padx=1)
            self.zoom.append(control)
        self.preview = tk.Canvas(main, bg=BG, highlightthickness=0, height=240, width=320, cursor="fleur")
        self.preview.pack(fill="both", expand=True, pady=12)
        self.preview.bind("<Configure>", self.schedule_preview)
        self.preview.bind("<MouseWheel>", lambda e: self.board.zoom(5 if e.delta > 0 else -5))
        self.preview.bind("<Button-1>", self.start_drag)
        self.preview.bind("<B1-Motion>", self.drag)
        self.preview.bind("<ButtonRelease-1>", lambda _: self.schedule_preview())
        self.board.bind("<Configure>", self.schedule_preview, add="+")

    def start_drag(self, event):
        self.drag_point = event.x, event.y

    def drag(self, event):
        x, y = self.drag_point
        self.board.shift((event.x-x)/self.preview_scale, (event.y-y)/self.preview_scale)
        self.drag_point = event.x, event.y
        self.schedule_preview()

    def schedule_preview(self, event=None):
        if not self.preview_job:
            self.preview_job = self.after(65, self.draw_preview)

    def draw_preview(self):
        self.preview_job = None
        board = self.board
        w, h = self.preview.winfo_width(), self.preview.winfo_height()
        if board.frame is None or w < 4 or h < 4:
            return
        tw, th = board.canvas.winfo_width(), board.canvas.winfo_height()
        if tw < 2 or th < 2:
            tw, th = board.frame.size
        self.preview_scale = min(w/tw, h/th)
        pw, ph = max(1, round(tw*self.preview_scale)), max(1, round(th*self.preview_scale))
        scale, x, y = board.view.layout(pw, ph, board.artwork)
        picture = board.frame.transform((pw, ph), Image.Transform.AFFINE,
                                        (1/scale, 0, -x/scale, 0, 1/scale, -y/scale),
                                        Image.Resampling.BILINEAR, fillcolor="#050a16")
        self.photo = ImageTk.PhotoImage(picture)
        self.preview.delete("all")
        self.preview.create_image(w//2, h//2, image=self.photo)

    def toggle_table(self):
        if self.board.winfo_viewable():
            self.board.withdraw()
        else:
            self.board.deiconify()
            self.board.lift()
        self.sync_controls()

    def command(self, key):
        if key == "full" and not self.board.winfo_viewable():
            self.board.deiconify()
        self.board.action(key)
        self.sync_controls()

    def sync_controls(self):
        self.table_button.configure(text=text("Tábla elrejtése", "Hide board") if self.board.winfo_viewable()
                                    else text("Tábla megnyitása", "Show board"))
        self.pause.configure(text=text("Animáció indítása", "Play effects") if self.board.paused
                             else text("Animáció leállítása", "Pause effects"))
        self.full.configure(text=text("Ablak", "Window") if self.board.full else text("Teljes képernyő", "Full screen"))
        self.zoom[1].configure(text=f"{self.board.view.zoom}%")

    def choose_music(self, widget=None):
        widget = widget or self.music_button
        self.music_menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def open_music(self, provider=None):
        try:
            if self.music is None:
                self.music = MusicServer()
            url = self.music.url + ("#" + provider if provider else "")
            if not webbrowser.open_new_tab(url):
                raise OSError(text("Nem sikerült megnyitni a böngészőt.", "Could not open the browser."))
        except (OSError, webbrowser.Error) as error:
            messagebox.showerror(text("Zene", "Music"), str(error), parent=self)

    def edit_sizes(self):
        dialog = CardSizes(self, text("Lapméretek", "Card sizes"), self.board.sizes)
        if dialog.result:
            self.board.sizes = dialog.result
            try:
                save_sizes(dialog.result)
            except OSError as error:
                messagebox.showerror(self.title(), str(error), parent=self)
            self.refresh()

    def choose(self, index):
        changed = self.board.index != index
        self.board.index = index
        if not self.busy:
            self.status.configure(text="")
        try:
            backgrounds.select(index)
        except OSError as error:
            self.status.configure(text=str(error))
        self.refresh(fade=changed)

    def step(self, delta):
        year, card = position(self.board.index)
        if 0 <= card+delta < len(YEARS[year]):
            self.choose(self.board.index+delta)

    def refresh(self, fade=False, redraw=True):
        index = self.board.index
        year, card = position(index)
        self.heading.configure(text=PLACES[index].name)
        for i, btn in enumerate(self.years):
            btn.configure(bg=GOLD if i == year else BOX, fg=BG if i == year else WHITE)
        for i, btn in enumerate(self.places):
            if i >= len(YEARS[year]):
                btn.pack_forget()
                continue
            name = YEARS[year][i].name
            mark = "  ✓" if backgrounds.credit(first(year)+i) else ""
            btn.configure(text=f"{i+1}.  {name}{mark}", bg=HOVER if i == card else BOX, fg=GOLD if i == card else WHITE)
            btn.pack(fill="x", pady=2)
        self.count.configure(text=f"{card+1} / {len(YEARS[year])}")
        self.prev.configure(state="normal" if card else "disabled")
        self.next.configure(state="normal" if card+1 < len(YEARS[year]) else "disabled")
        place = PLACES[index]
        info = backgrounds.credit(index)
        subject = place.subject or text("Keresés helyszínnév alapján", "Search by location name")
        if info.get("chosen_for") and info.get("pageid") not in place.pages:
            subject = text("Név alapján választott fotó", "Photo selected by title")
        if info.get("local"):
            subject = text("Saját filmkép", "Local film still") if info.get("still") else text("Saját kép", "Local photo")
        self.subject.configure(text=subject)
        self.find.configure(state="disabled" if self.busy else "normal")
        self.source.configure(state="normal" if info else "disabled")
        missing = len(backgrounds.missing())
        self.batch.configure(text=text("Megszakítás", "Cancel") if self.busy else
                             text(f"Hiányzó fotók letöltése · {missing}", f"Download missing photos · {missing}"),
                             state="normal" if self.busy or missing else "disabled")
        self.sync_controls()
        if redraw:
            self.board.paint(fade=fade)
            self.schedule_preview()

    def show_credit(self):
        info = backgrounds.credit(self.board.index)
        details = [info.get(k) for k in ("title", "author", "source", "license", "license_url")]
        details.append(text("Módosítás: 4:3-as illesztés, szükség esetén elmosott szélek, sötétítés.",
                            "Changes: 4:3 fit, blurred edges when needed, shading."))
        messagebox.showinfo(PLACES[self.board.index].name, "\n\n".join(filter(None, details)), parent=self)

    def import_photo(self):
        name = filedialog.askopenfilename(parent=self, filetypes=[(text("Kép", "Image"), "*.jpg *.jpeg *.png *.webp")])
        if not name:
            return
        try:
            backgrounds.import_photo(self.board.index, name)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            messagebox.showerror(self.title(), str(error), parent=self)
            return
        surface.cache_clear()
        self.refresh(fade=True)
        self.status.configure(text=text("Saját kép beállítva.", "Local photo applied."))

    def pick_photo(self):
        index = self.board.index
        picker = PhotoPicker(self, index)
        self.wait_window(picker)
        if picker.result is None:
            return
        try:
            backgrounds.store(index, *picker.result)
        except (OSError, ValueError) as error:
            messagebox.showerror(PLACES[index].name, str(error), parent=self)
            return
        surface.cache_clear()
        self.refresh(fade=True)
        self.status.configure(text=text("Beállítva: ", "Applied: ")+PLACES[index].name)

    def download(self):
        if self.busy:
            self.stop.set()
            self.status.configure(text=text("Leállítás…", "Stopping…"))
            return
        indices = backgrounds.missing()
        if not indices:
            self.status.configure(text=text("Nincs több azonosított fotó.", "No more verified photos."))
            return
        ai = self.use_ai.get() and any(image_search.alternatives(PLACES[i], backgrounds.credit(i)) > 1
                                       for i in indices)
        prompt = text("A Wikimedia Commons fotói díszleteket, kellékeket, maketteket és forgatási helyeket "
                      "mutatnak, nem eredeti filmkockák.",
                      "Wikimedia Commons photos show sets, props, models and filming sites, not movie stills.")
        prompt += text(f"\n\n{len(indices)} háttér automatikus mentése? A meglévő képek megmaradnak.",
                       f"\n\nSave {len(indices)} missing backgrounds? Existing photos will be kept.")
        install = ai and not image_search.model_cached()
        if install:
            prompt += text("\n\nA helyi AI egyszeri letöltése a Hugging Face-ről kb. 156 MB. Folytatod?",
                           "\n\nThe local AI requires a one-time download of about 156 MB from Hugging Face. Continue?")
        if not messagebox.askyesno(self.title(), prompt, parent=self):
            return
        self.stop.clear()
        self.busy = True
        self.status.configure(text=text("Keresés indítása…", "Starting search…"))
        for btn in (self.find, self.local, self.ai):
            btn.configure(state="disabled")
        self.batch.configure(text=text("Megszakítás", "Cancel"), state="normal")
        threading.Thread(target=self.worker, args=(indices, ai), daemon=True).start()

    def worker(self, indices, ai):
        def report(msg):
            self.events.put(("progress", msg))

        model = None
        done = 0
        errors = []
        try:
            if ai:
                image_search.install_model(self.stop, report)
                model = image_search.Clip()
            for number, index in enumerate(indices, 1):
                image_search.check(self.stop)
                place = PLACES[index]
                report(f"{number}/{len(indices)} · {place.name}…")
                try:
                    old = backgrounds.credit(index)
                    if old:
                        continue
                    picture, credit = image_search.search(place, old, model, self.stop)
                    image_search.check(self.stop)
                    backgrounds.store(index, picture, credit)
                    done += 1
                    self.events.put(("saved", index))
                except (ValueError, OSError) as error:
                    errors.append(f"{place.name}: {error}")
                    if getattr(error, "code", None) in (401, 403, 429):
                        break
        except image_search.Cancelled:
            errors.append(text("Megszakítva.", "Cancelled."))
        except Exception as error:
            errors.append(str(error))
        self.events.put(("finished", (done, len(indices), errors)))

    def poll(self):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event == "progress":
                self.status.configure(text=value)
            elif event == "saved":
                if value == self.board.index:
                    surface.cache_clear()
                self.refresh(fade=True, redraw=value == self.board.index)
            else:
                done, total, errors = value
                self.busy = False
                for btn in (self.find, self.local, self.ai):
                    btn.configure(state="normal")
                self.refresh(redraw=False)
                self.status.configure(text=text(f"Mentve: {done}/{total}.", f"Saved: {done}/{total}."))
                if errors and not self.stop.is_set():
                    messagebox.showwarning(self.title(), "\n".join(errors), parent=self)
        state = (self.board.view.zoom, self.board.view.x, self.board.view.y, self.board.full, self.board.paused)
        if state != getattr(self, "last_state", None):
            self.last_state = state
            self.sync_controls()
            self.schedule_preview()
        self.sync_music()
        self.after(150, self.poll)

    def close(self):
        self.stop.set()
        if self.music is not None:
            self.music.close()
        self.board.close()
        self.destroy()


if __name__ == "__main__":
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
    Companion().mainloop()
