"""A small desktop metronome for Windows (no external packages required)."""

from __future__ import annotations

import math
import time
import tkinter as tk
from tkinter import ttk

try:
    import winsound
except ImportError:  # Lets the interface still open on non-Windows systems.
    winsound = None


class MetronomeApp(tk.Tk):
    MIN_BPM = 30
    MAX_BPM = 300

    def __init__(self) -> None:
        super().__init__()
        self.title("メトロノーム")
        self.resizable(False, False)
        self.configure(bg="#1e2430")

        self.bpm = tk.IntVar(value=120)
        self.beats_per_bar = tk.IntVar(value=4)
        self.muted = tk.BooleanVar(value=False)
        self.running = False
        self.current_beat = 0
        self.next_tick_time: float | None = None
        self.timer_id: str | None = None
        self.tap_times: list[float] = []

        self._make_styles()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<space>", lambda _event: self.toggle())

    def _make_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Dark.TFrame", background="#1e2430")
        style.configure("Dark.TLabel", background="#1e2430", foreground="#e7edf7")
        style.configure("Title.TLabel", background="#1e2430", foreground="#e7edf7", font=("Yu Gothic UI", 18, "bold"))
        style.configure("Bpm.TLabel", background="#1e2430", foreground="#ffffff", font=("Yu Gothic UI", 38, "bold"))
        style.configure("Dark.TButton", font=("Yu Gothic UI", 11, "bold"), padding=(13, 8))
        style.map("Dark.TButton", background=[("active", "#425271")])
        style.configure("Start.TButton", font=("Yu Gothic UI", 13, "bold"), padding=(25, 12), background="#37a76f", foreground="white")
        style.map("Start.TButton", background=[("active", "#258454")])

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, style="Dark.TFrame", padding=24)
        frame.grid(sticky="nsew")

        ttk.Label(frame, text="METRONOME", style="Title.TLabel").grid(row=0, column=0, columnspan=3, pady=(0, 14))
        self.beat_lights: list[tk.Label] = []
        light_box = tk.Frame(frame, bg="#1e2430")
        light_box.grid(row=1, column=0, columnspan=3, pady=(0, 18))
        for index in range(8):
            light = tk.Label(light_box, text="●", bg="#1e2430", fg="#3d495d", font=("Yu Gothic UI", 22))
            light.grid(row=0, column=index, padx=3)
            self.beat_lights.append(light)

        ttk.Button(frame, text="−", style="Dark.TButton", command=lambda: self.change_bpm(-1)).grid(row=2, column=0, padx=(0, 10))
        ttk.Label(frame, textvariable=self.bpm, style="Bpm.TLabel", width=5, anchor="center").grid(row=2, column=1)
        ttk.Button(frame, text="＋", style="Dark.TButton", command=lambda: self.change_bpm(1)).grid(row=2, column=2, padx=(10, 0))
        ttk.Label(frame, text="BPM", style="Dark.TLabel", font=("Yu Gothic UI", 10)).grid(row=3, column=0, columnspan=3, pady=(0, 10))

        bpm_scale = ttk.Scale(frame, from_=self.MIN_BPM, to=self.MAX_BPM, variable=self.bpm, orient="horizontal", command=lambda _value: self._normalize_bpm())
        bpm_scale.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 20))

        ttk.Label(frame, text="拍子", style="Dark.TLabel").grid(row=5, column=0, sticky="w")
        signature = ttk.Combobox(frame, state="readonly", width=8, values=("2/4", "3/4", "4/4", "5/4", "6/8", "7/8", "8/8"))
        signature.set("4/4")
        signature.grid(row=5, column=1, columnspan=2, sticky="e")
        signature.bind("<<ComboboxSelected>>", lambda _event: self._set_beats(signature.get()))

        ttk.Label(frame, text="サウンド", style="Dark.TLabel").grid(row=6, column=0, sticky="w", pady=(14, 0))
        ttk.Checkbutton(frame, text="消音", variable=self.muted).grid(row=6, column=1, columnspan=2, sticky="e", pady=(14, 0))

        controls = ttk.Frame(frame, style="Dark.TFrame")
        controls.grid(row=7, column=0, columnspan=3, pady=(25, 0))
        self.start_button = ttk.Button(controls, text="▶ 開始", style="Start.TButton", command=self.toggle)
        self.start_button.grid(row=0, column=0, padx=(0, 10))
        ttk.Button(controls, text="TAP", style="Dark.TButton", command=self.tap).grid(row=0, column=1)
        ttk.Label(frame, text="スペースキー: 開始 / 停止", style="Dark.TLabel", font=("Yu Gothic UI", 9)).grid(row=8, column=0, columnspan=3, pady=(13, 0))

    def _normalize_bpm(self) -> None:
        self.bpm.set(max(self.MIN_BPM, min(self.MAX_BPM, self.bpm.get())))

    def change_bpm(self, amount: int) -> None:
        self.bpm.set(max(self.MIN_BPM, min(self.MAX_BPM, self.bpm.get() + amount)))

    def _set_beats(self, signature: str) -> None:
        self.beats_per_bar.set(int(signature.split("/")[0]))
        self.current_beat = 0
        self._update_lights(-1)

    def toggle(self) -> None:
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        self.running = True
        self.current_beat = 0
        self.next_tick_time = time.perf_counter()
        self.start_button.configure(text="■ 停止")
        self._schedule_tick()

    def stop(self) -> None:
        self.running = False
        if self.timer_id:
            self.after_cancel(self.timer_id)
            self.timer_id = None
        self.start_button.configure(text="▶ 開始")
        self._update_lights(-1)

    def _schedule_tick(self) -> None:
        if not self.running or self.next_tick_time is None:
            return
        now = time.perf_counter()
        interval = 60 / self.bpm.get()
        while self.next_tick_time <= now:
            self._play_tick(self.current_beat == 0)
            self._update_lights(self.current_beat)
            self.current_beat = (self.current_beat + 1) % self.beats_per_bar.get()
            self.next_tick_time += interval
        wait_ms = max(1, int((self.next_tick_time - time.perf_counter()) * 1000))
        self.timer_id = self.after(wait_ms, self._schedule_tick)

    def _play_tick(self, accented: bool) -> None:
        if not winsound or self.muted.get():
            return
        # Windows' built-in Beep has no volume control. Lower volume uses a softer system sound.
        frequency = 1300 if accented else 950
        duration = 45 if accented else 32
        try:
            winsound.Beep(frequency, duration)
        except RuntimeError:
            pass

    def _update_lights(self, active: int) -> None:
        beats = self.beats_per_bar.get()
        for index, light in enumerate(self.beat_lights):
            if index >= beats:
                light.configure(fg="#1e2430")
            elif index == active:
                light.configure(fg="#f6c452" if index == 0 else "#59c7ee")
            else:
                light.configure(fg="#3d495d")

    def tap(self) -> None:
        now = time.perf_counter()
        self.tap_times = [stamp for stamp in self.tap_times if now - stamp < 3]
        self.tap_times.append(now)
        if len(self.tap_times) >= 2:
            intervals = [b - a for a, b in zip(self.tap_times, self.tap_times[1:])]
            average = sum(intervals) / len(intervals)
            self.bpm.set(max(self.MIN_BPM, min(self.MAX_BPM, round(60 / average))))

    def _close(self) -> None:
        self.stop()
        self.destroy()


if __name__ == "__main__":
    MetronomeApp().mainloop()
