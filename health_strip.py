"""Flight Health Strip - Python prototype. Listens for MAVLink on UDP 14550 (like QGC)."""
import os; os.environ["MAVLINK20"] = "1"   # needed for the BATTERY_STATUS charge_state extension field
import argparse, queue, threading, time
import tkinter as tk
from pymavlink import mavutil
from health_core import HealthMonitor, WORDS, WARNING, CRITICAL

COLORS = ["#9e9e9e", "#2e7d32", "#ffb300", "#d32f2f"]
BG = "#1e1e1e"


class App:
    def __init__(self, root, port, shot):
        self.root, self.shot = root, shot
        self.mon, self.q = HealthMonitor(time.monotonic()), queue.Queue()
        root.title("Flight Health Strip (prototype)")
        root.configure(bg=BG)
        root.geometry("640x260")
        strip = tk.Frame(root, bg=BG)
        strip.pack(pady=10)
        self.chips = {}
        for k, title in (("battery", "BATTERY"), ("gps", "GPS"), ("link", "LINK")):
            f = tk.Label(strip, width=18, height=3, font=("Segoe UI", 10, "bold"), fg="white", bg=COLORS[0])
            f.pack(side="left", padx=6)
            self.chips[k] = (f, title)
        self.banners = tk.Frame(root, bg=BG)
        self.banners.pack(fill="x", padx=20)
        self.shown = {}
        threading.Thread(target=self._reader, args=(port,), daemon=True).start()
        self._tick()
        if shot:
            root.after(int(shot[1] * 1000), self._screenshot)

    def _reader(self, port):
        conn = mavutil.mavlink_connection(f"udpin:0.0.0.0:{port}")
        while True:
            m = conn.recv_match(blocking=True, timeout=1)
            if m is not None:
                self.q.put((m, time.monotonic()))

    def _tick(self):
        while not self.q.empty():
            m, t = self.q.get()
            self.mon.feed(m, t)
        items, alerts = self.mon.evaluate(time.monotonic())
        for k, (level, text) in items.items():
            f, title = self.chips[k]
            f.config(text=f"{title}  {text}\n{WORDS[level]}", bg=COLORS[level], fg="black" if level == WARNING else "white")
        for key, level, msg in alerts:
            self._banner(key, level, msg)
        # A banner clears itself once that item has stayed better for the recovery hold (5 s)
        for key, (b, lvl) in list(self.shown.items()):
            if self.mon.latches[key].alerted < lvl:
                self._close(key, b)
        self.root.after(500, self._tick)

    def _banner(self, key, level, msg):
        if key in self.shown:                       # an escalation replaces the older banner
            self.shown.pop(key)[0].destroy()
        b = tk.Label(self.banners, text="⚠  " + msg, bg=COLORS[level], fg="black" if level == WARNING else "white",
                     font=("Segoe UI", 11, "bold"), pady=4)
        b.pack(fill="x", pady=2)
        b.bind("<Button-1>", lambda e: self._close(key, b))
        if level == WARNING:                        # warnings dismiss themselves, critical stays until clicked
            self.root.after(8000, lambda: self._close(key, b))
        self.shown[key] = (b, level)

    def _close(self, key, b):
        b.destroy()
        if key in self.shown and self.shown[key][0] is b:
            del self.shown[key]

    def _screenshot(self):
        from PIL import ImageGrab
        self.root.update()
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + self.root.winfo_width(), y + self.root.winfo_height()), xdisplay=None).save(self.shot[0])
        self.root.destroy()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=14550)
    ap.add_argument("--screenshot", nargs=2, metavar=("FILE", "SECONDS"))
    a = ap.parse_args()
    root = tk.Tk()
    App(root, a.port, (a.screenshot[0], float(a.screenshot[1])) if a.screenshot else None)
    root.mainloop()
