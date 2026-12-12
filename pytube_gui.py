#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyTube GUI - antarmuka grafis untuk mengunduh video YouTube & MP3.

Mesin unduh sama dengan versi CLI (pytube.py): yt-dlp + FFmpeg.
Jalankan: pythonw pytube_gui.py  (atau klik pytube_gui.bat)
"""

from __future__ import annotations

import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pytube

APP_NAME = "PyTube"
VERSION = pytube.VERSION

# --------------------------------------------------------------------------
# Palet & konstanta
# --------------------------------------------------------------------------
BG = "#0e1015"
CARD = "#161922"
FIELD = "#0b0d12"
BORDER = "#272d3b"
FG = "#e7e9ee"
MUTED = "#98a1b3"
ACCENT = "#ff2d55"
ACCENT_HOVER = "#ff4d6d"
SUCCESS = "#34d399"
ERROR = "#f87171"

QUALITY_OPTIONS: dict[str, int] = {
    "2160p (4K)": 2160,
    "1440p (2K)": 1440,
    "1080p (Full HD)": 1080,
    "720p (HD)": 720,
    "480p": 480,
    "360p": 360,
}
DEFAULT_QUALITY = "1080p (Full HD)"
BITRATE_OPTIONS: dict[str, str] = {
    "128 kbps": "128",
    "192 kbps": "192",
    "256 kbps": "256",
    "320 kbps (terbaik)": "320",
}
DEFAULT_BITRATE = "320 kbps (terbaik)"


class DownloadCancelled(Exception):
    pass


# --------------------------------------------------------------------------
# Aplikasi
# --------------------------------------------------------------------------
class PyTubeGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.queue: queue.Queue = queue.Queue()
        self.cancel = threading.Event()
        self.worker: threading.Thread | None = None
        self.busy = False
        self.last_outdir = Path(pytube.DEFAULT_OUTPUT)
        self.cookies_path: str | None = None

        self._build_theme()
        self._build_ui()
        self._sync_mode()

        self.root.title(f"{APP_NAME} {VERSION} - YouTube Downloader")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Escape>", lambda _event: self._cancel_download())
        self.root.after(100, self._poll)

    # ---------------------------------------------------------------- tema
    def _build_theme(self) -> None:
        self.root.configure(bg=BG)

        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(
            "TCombobox",
            fieldbackground=FIELD,
            background=FIELD,
            foreground=FG,
            arrowcolor=MUTED,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=5,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", FIELD), ("disabled", CARD)],
            foreground=[("readonly", FG), ("disabled", MUTED)],
            background=[("readonly", FIELD), ("disabled", CARD)],
            arrowcolor=[("disabled", BORDER)],
            selectbackground=[("readonly", FIELD)],
            selectforeground=[("readonly", FG)],
        )
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor=FIELD,
            bordercolor=FIELD,
            background=ACCENT,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=8,
        )
        self.root.option_add("*TCombobox*Listbox.background", FIELD)
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    # ------------------------------------------------------------------ UI
    def _card(self, parent: tk.Misc) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            bd=0,
        )

    def _label(self, parent: tk.Misc, text: str, **kwargs) -> tk.Label:
        options = {
            "bg": CARD,
            "fg": FG,
            "font": ("Segoe UI", 9),
            "anchor": "w",
        }
        options.update(kwargs)
        return tk.Label(parent, text=text, **options)

    def _entry(self, parent: tk.Misc, variable: tk.StringVar) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=variable,
            bg=FIELD,
            fg=FG,
            insertbackground=FG,
            disabledbackground=FIELD,
            disabledforeground=MUTED,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=("Segoe UI", 10),
        )

    def _button(
        self,
        parent: tk.Misc,
        text: str,
        command,
        kind: str = "secondary",
        **kwargs,
    ) -> tk.Button:
        if kind == "primary":
            bg, fg, hover = ACCENT, "#ffffff", ACCENT_HOVER
        elif kind == "ghost":
            bg, fg, hover = CARD, MUTED, BORDER
        else:
            bg, fg, hover = FIELD, FG, BORDER
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover,
            activeforeground=fg,
            disabledforeground=MUTED,
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=("Segoe UI Semibold", 10),
            cursor="hand2",
            padx=16,
            pady=7,
            **kwargs,
        )

    def _build_ui(self) -> None:
        # Header
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(16, 4))

        title_row = tk.Frame(header, bg=BG)
        title_row.pack(fill="x")
        tk.Label(
            title_row,
            text="PyTube",
            bg=BG,
            fg=FG,
            font=("Segoe UI Semibold", 24),
        ).pack(side="left")
        tk.Label(
            title_row,
            text="GUI",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI Semibold", 24),
        ).pack(side="left", padx=(6, 0))
        tk.Label(
            title_row,
            text="YouTube Downloader",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(side="right", pady=(10, 0))

        tk.Label(
            header,
            text="Unduh video hingga Full HD/4K atau audio MP3 320 kbps.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        # Kartu URL
        url_card = self._card(self.root)
        url_card.pack(fill="x", padx=24, pady=(12, 10))

        tk.Label(
            url_card,
            text="URL YouTube",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=16, pady=(12, 4))

        url_row = tk.Frame(url_card, bg=CARD)
        url_row.pack(fill="x", padx=16, pady=(0, 14))

        self.url_var = tk.StringVar()
        self.url_entry = self._entry(url_row, self.url_var)
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.url_entry.bind("<Return>", lambda _event: self._start_download())

        self.paste_btn = self._button(url_row, "Tempel", self._paste_url)
        self.paste_btn.pack(side="left", padx=(8, 0))

        # Kartu pengaturan
        settings = self._card(self.root)
        settings.pack(fill="x", padx=24, pady=(0, 10))

        inner = tk.Frame(settings, bg=CARD)
        inner.pack(fill="x", padx=16, pady=12)

        tk.Label(
            inner,
            text="Jenis unduhan",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        mode_row = tk.Frame(inner, bg=CARD)
        mode_row.pack(fill="x", pady=(4, 10))

        self.mode = tk.StringVar(value="video")
        self.rb_video = tk.Radiobutton(
            mode_row,
            text="Video MP4",
            variable=self.mode,
            value="video",
            command=self._sync_mode,
            indicatoron=False,
            bd=0,
            relief="flat",
            highlightthickness=0,
            font=("Segoe UI Semibold", 9),
            padx=16,
            pady=6,
            cursor="hand2",
        )
        self.rb_video.pack(side="left")
        self.rb_audio = tk.Radiobutton(
            mode_row,
            text="Audio MP3",
            variable=self.mode,
            value="audio",
            command=self._sync_mode,
            indicatoron=False,
            bd=0,
            relief="flat",
            highlightthickness=0,
            font=("Segoe UI Semibold", 9),
            padx=16,
            pady=6,
            cursor="hand2",
        )
        self.rb_audio.pack(side="left", padx=(6, 0))

        # Kualitas & bitrate
        options_row = tk.Frame(inner, bg=CARD)
        options_row.pack(fill="x")

        quality_col = tk.Frame(options_row, bg=CARD)
        quality_col.pack(side="left", fill="x", expand=True)
        tk.Label(
            quality_col,
            text="Kualitas video",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.quality_var = tk.StringVar(value=DEFAULT_QUALITY)
        self.quality_box = ttk.Combobox(
            quality_col,
            textvariable=self.quality_var,
            values=list(QUALITY_OPTIONS),
            state="readonly",
        )
        self.quality_box.pack(fill="x", pady=(4, 0))

        bitrate_col = tk.Frame(options_row, bg=CARD)
        bitrate_col.pack(side="left", fill="x", expand=True, padx=(12, 0))
        tk.Label(
            bitrate_col,
            text="Bitrate MP3",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        self.bitrate_var = tk.StringVar(value=DEFAULT_BITRATE)
        self.bitrate_box = ttk.Combobox(
            bitrate_col,
            textvariable=self.bitrate_var,
            values=list(BITRATE_OPTIONS),
            state="disabled",
        )
        self.bitrate_box.pack(fill="x", pady=(4, 0))

        # Folder
        folder_col = tk.Frame(inner, bg=CARD)
        folder_col.pack(fill="x", pady=(10, 0))
        tk.Label(
            folder_col,
            text="Folder simpan",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        folder_row = tk.Frame(folder_col, bg=CARD)
        folder_row.pack(fill="x", pady=(4, 0))

        self.folder_var = tk.StringVar(value=str(pytube.DEFAULT_OUTPUT))
        self.folder_entry = self._entry(folder_row, self.folder_var)
        self.folder_entry.pack(side="left", fill="x", expand=True, ipady=6)

        self.browse_btn = self._button(folder_row, "Pilih", self._pick_folder)
        self.browse_btn.pack(side="left", padx=(8, 0))

        # Opsi tambahan
        extra_row = tk.Frame(inner, bg=CARD)
        extra_row.pack(fill="x", pady=(10, 0))

        self.playlist_var = tk.BooleanVar(value=False)
        self.thumb_var = tk.BooleanVar(value=False)
        self.meta_var = tk.BooleanVar(value=False)

        self.chk_playlist = self._toggle(extra_row, "Playlist", self.playlist_var)
        self.chk_playlist.pack(side="left")
        self.chk_thumb = self._toggle(extra_row, "Thumbnail", self.thumb_var)
        self.chk_thumb.pack(side="left", padx=(6, 0))
        self.chk_meta = self._toggle(extra_row, "Metadata", self.meta_var)
        self.chk_meta.pack(side="left", padx=(6, 0))
        for check, variable in (
            (self.chk_playlist, self.playlist_var),
            (self.chk_thumb, self.thumb_var),
            (self.chk_meta, self.meta_var),
        ):
            check.configure(
                command=lambda c=check, v=variable: self._sync_option(c, v)
            )

        self.cookies_btn = self._button(
            extra_row, "Cookies...", self._pick_cookies, kind="ghost"
        )
        self.cookies_btn.configure(padx=10, pady=4)
        self.cookies_btn.pack(side="right")

        # Tombol aksi
        action_row = tk.Frame(inner, bg=CARD)
        action_row.pack(fill="x", pady=(12, 0))

        self.open_btn = self._button(
            action_row, "Buka Folder", self._open_folder, kind="secondary"
        )
        self.open_btn.configure(state="disabled", padx=12, pady=6)
        self.open_btn.pack(side="left")

        self.download_btn = self._button(
            action_row, "Unduh", self._start_download, kind="primary"
        )
        self.download_btn.configure(padx=28)
        self.download_btn.pack(side="right")

        self.cancel_btn = self._button(
            action_row, "Batal", self._cancel_download, kind="secondary"
        )
        self.cancel_btn.configure(state="disabled")
        self.cancel_btn.pack(side="right", padx=(0, 8))

        # Kartu status
        status_card = self._card(self.root)
        status_card.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        status_inner = tk.Frame(status_card, bg=CARD)
        status_inner.pack(fill="both", expand=True, padx=16, pady=14)

        self.title_label = tk.Label(
            status_inner,
            text="Selamat datang di PyTube",
            bg=CARD,
            fg=FG,
            font=("Segoe UI Semibold", 11),
            anchor="w",
            justify="left",
            wraplength=720,
        )
        self.title_label.pack(fill="x")

        self.meta_label = tk.Label(
            status_inner,
            text="Tempel tautan YouTube di atas untuk memulai.",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=720,
        )
        self.meta_label.pack(fill="x", pady=(2, 0))

        self.progress = ttk.Progressbar(
            status_inner,
            style="Accent.Horizontal.TProgressbar",
            maximum=100,
            value=0,
        )
        self.progress.pack(fill="x", pady=(14, 8))

        status_row = tk.Frame(status_inner, bg=CARD)
        status_row.pack(fill="x")

        self.status_label = tk.Label(
            status_row,
            text="Siap mengunduh.",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
        )
        self.status_label.pack(side="left")

        self.percent_label = tk.Label(
            status_row,
            text="",
            bg=CARD,
            fg=FG,
            font=("Segoe UI Semibold", 9),
        )
        self.percent_label.pack(side="right")

        self.detail_label = tk.Label(
            status_inner,
            text="",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
            wraplength=720,
        )
        self.detail_label.pack(fill="x", pady=(4, 0))

    def _toggle(
        self, parent: tk.Misc, text: str, variable: tk.BooleanVar
    ) -> tk.Checkbutton:
        return tk.Checkbutton(
            parent,
            text=text,
            variable=variable,
            indicatoron=False,
            bg=FIELD,
            fg=MUTED,
            selectcolor=ACCENT,
            activebackground=BORDER,
            activeforeground=FG,
            disabledforeground=MUTED,
            bd=0,
            relief="flat",
            highlightthickness=0,
            font=("Segoe UI", 9),
            padx=10,
            pady=4,
            cursor="hand2",
        )

    def _sync_option(
        self, widget: tk.Checkbutton, variable: tk.BooleanVar
    ) -> None:
        if variable.get():
            widget.configure(
                bg=ACCENT, fg="#ffffff", activebackground=ACCENT_HOVER
            )
        else:
            widget.configure(bg=FIELD, fg=MUTED, activebackground=BORDER)

    # ------------------------------------------------------------- interaksi
    def _paste_url(self) -> None:
        try:
            text = self.root.clipboard_get().strip()
        except tk.TclError:
            return
        if text:
            self.url_var.set(text)
            self.url_entry.icursor("end")
            self.url_entry.focus_set()

    def _pick_folder(self) -> None:
        folder = filedialog.askdirectory(
            title="Pilih folder simpan",
            initialdir=self.folder_var.get() or str(pytube.DEFAULT_OUTPUT),
        )
        if folder:
            self.folder_var.set(folder)

    def _pick_cookies(self) -> None:
        path = filedialog.askopenfilename(
            title="Pilih cookies.txt",
            filetypes=[("Cookies", "*.txt"), ("Semua file", "*.*")],
        )
        if path:
            self.cookies_path = path
            name = Path(path).name
            if len(name) > 18:
                name = name[:15] + "..."
            self.cookies_btn.configure(text=f"Cookies: {name}", fg=SUCCESS)

    def _sync_mode(self) -> None:
        video = self.mode.get() == "video"
        if self.busy:
            self.quality_box.configure(state="disabled")
            self.bitrate_box.configure(state="disabled")
        else:
            self.quality_box.configure(state="readonly" if video else "disabled")
            self.bitrate_box.configure(state="disabled" if video else "readonly")

        active = {
            "bg": ACCENT,
            "fg": "#ffffff",
            "selectcolor": ACCENT,
            "activebackground": ACCENT_HOVER,
            "activeforeground": "#ffffff",
        }
        idle = {
            "bg": FIELD,
            "fg": MUTED,
            "selectcolor": FIELD,
            "activebackground": BORDER,
            "activeforeground": FG,
        }
        self.rb_video.configure(**(active if video else idle))
        self.rb_audio.configure(**(idle if video else active))

    def _set_running(self, running: bool) -> None:
        self.busy = running
        state = "disabled" if running else "normal"
        widgets = [
            self.url_entry,
            self.paste_btn,
            self.rb_video,
            self.rb_audio,
            self.folder_entry,
            self.browse_btn,
            self.chk_playlist,
            self.chk_thumb,
            self.chk_meta,
            self.cookies_btn,
        ]
        for widget in widgets:
            widget.configure(state=state)

        self.download_btn.configure(
            state="disabled" if running else "normal",
            bg=BORDER if running else ACCENT,
            fg=MUTED if running else "#ffffff",
        )
        self.cancel_btn.configure(
            state="normal" if running else "disabled",
            bg=FIELD if running else CARD,
            fg=FG if running else MUTED,
        )
        self._sync_mode()

    def _set_status(self, text: str, color: str = MUTED) -> None:
        self.status_label.configure(text=text, fg=color)

    # --------------------------------------------------------------- unduhan
    def _start_download(self) -> None:
        if self.busy:
            return

        url = pytube.resolve_url(self.url_var.get())
        if not url:
            self._set_status("Masukkan URL YouTube terlebih dahulu.", ERROR)
            self.url_entry.focus_set()
            return
        if not pytube.is_youtube(url):
            messagebox.showerror(
                APP_NAME, "URL tidak dikenali.\nMasukkan tautan YouTube yang valid."
            )
            return

        outdir = Path(self.folder_var.get()).expanduser()
        try:
            outdir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Gagal membuat folder output:\n{exc}")
            return

        ffmpeg_dir = pytube.find_ffmpeg(None)
        if not ffmpeg_dir:
            messagebox.showerror(
                APP_NAME,
                "FFmpeg tidak ditemukan.\n\n"
                "FFmpeg dibutuhkan untuk menggabungkan video Full HD dan "
                "konversi MP3.\n\n"
                "Windows : winget install Gyan.FFmpeg\n"
                "macOS   : brew install ffmpeg\n"
                "Linux   : sudo apt install ffmpeg",
            )
            return

        audio = self.mode.get() == "audio"
        quality = QUALITY_OPTIONS.get(self.quality_var.get(), 1080)
        bitrate = BITRATE_OPTIONS.get(self.bitrate_var.get(), "320")

        self.cancel.clear()
        self._set_running(True)
        self.progress.configure(value=0)
        self.percent_label.configure(text="")
        self.detail_label.configure(text="")
        self.title_label.configure(text="Memuat informasi video...")
        self.meta_label.configure(text="")
        self.open_btn.configure(state="disabled")
        self._set_status("Mengambil informasi video...", MUTED)

        self.worker = threading.Thread(
            target=self._download_worker,
            args=(
                url,
                audio,
                quality,
                bitrate,
                outdir,
                self.playlist_var.get(),
                self.thumb_var.get(),
                self.meta_var.get(),
                self.cookies_path,
                ffmpeg_dir,
            ),
            daemon=True,
        )
        self.worker.start()

    def _download_worker(
        self,
        url: str,
        audio: bool,
        height: int,
        bitrate: str,
        outdir: Path,
        playlist: bool,
        embed_thumb: bool,
        embed_meta: bool,
        cookies: str | None,
        ffmpeg_dir: str,
    ) -> None:
        try:
            import yt_dlp

            prefetch: dict = {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": not playlist,
                "skip_download": True,
                "extract_flat": "in_playlist" if playlist else False,
                "ffmpeg_location": ffmpeg_dir,
            }
            if cookies:
                prefetch["cookiefile"] = cookies

            with yt_dlp.YoutubeDL(prefetch) as ydl:
                info = ydl.extract_info(url, download=False)

            if not info:
                raise RuntimeError("Tidak ada data video yang bisa dibaca.")

            is_playlist = info.get("_type") == "playlist"
            self.queue.put(
                (
                    "info",
                    {
                        "playlist": is_playlist,
                        "title": info.get("title") or "Tanpa judul",
                        "uploader": info.get("uploader")
                        or info.get("channel")
                        or "",
                        "duration": info.get("duration"),
                        "view_count": info.get("view_count"),
                        "count": info.get("playlist_count")
                        or len(info.get("entries") or []),
                    },
                )
            )

            last_update = [0.0]

            def progress_hook(data: dict) -> None:
                if self.cancel.is_set():
                    raise DownloadCancelled()
                status = data.get("status")
                if status == "downloading":
                    now = time.monotonic()
                    if now - last_update[0] < 0.1:
                        return
                    last_update[0] = now
                    total = (
                        data.get("total_bytes")
                        or data.get("total_bytes_estimate")
                        or 0
                    )
                    done = data.get("downloaded_bytes") or 0
                    speed = data.get("speed") or 0
                    info_dict = data.get("info_dict") or {}
                    self.queue.put(
                        (
                            "progress",
                            {
                                "percent": (done / total * 100.0) if total else 0.0,
                                "done": pytube.human_bytes(done),
                                "total": pytube.human_bytes(total),
                                "speed": f"{pytube.human_bytes(speed)}/s"
                                if speed
                                else "—",
                                "eta": pytube.human_eta(data.get("eta") or 0),
                                "audio": info_dict.get("vcodec") == "none",
                            },
                        )
                    )
                elif status == "finished":
                    self.queue.put(
                        (
                            "finished",
                            Path(data.get("filename") or "").name,
                        )
                    )

            def postprocess_hook(data: dict) -> None:
                if data.get("status") == "started":
                    label = pytube.PP_LABELS.get(
                        data.get("postprocessor", "")
                    )
                    if label:
                        self.queue.put(("postprocess", label))

            template = (
                "%(playlist_index)03d - %(title)s.%(ext)s"
                if is_playlist
                else "%(title)s.%(ext)s"
            )
            options: dict = {
                "outtmpl": str(outdir / template),
                "noplaylist": not playlist,
                "windowsfilenames": True,
                "trim_file_name": 180,
                "continuedl": True,
                "quiet": True,
                "no_warnings": True,
                "noprogress": True,
                "retries": 10,
                "fragment_retries": 10,
                "concurrent_fragment_downloads": 4,
                "ffmpeg_location": ffmpeg_dir,
                "progress_hooks": [progress_hook],
                "postprocessor_hooks": [postprocess_hook],
            }
            if cookies:
                options["cookiefile"] = cookies

            postprocessors: list[dict] = []
            if audio:
                options["format"] = "bestaudio/best"
                postprocessors.append(
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": bitrate,
                    }
                )
            else:
                options["format"] = pytube.video_format_selector(height)

            if embed_meta:
                postprocessors.append(
                    {"key": "FFmpegMetadata", "add_metadata": True}
                )
            if embed_thumb:
                options["writethumbnail"] = True
                postprocessors.append({"key": "EmbedThumbnail"})
            if postprocessors:
                options["postprocessors"] = postprocessors

            with yt_dlp.YoutubeDL(options) as ydl:
                result = ydl.extract_info(url, download=True)

            if self.cancel.is_set():
                self.queue.put(("cancelled", None))
                return

            self.queue.put(
                (
                    "done",
                    {
                        "paths": pytube.collect_paths(result) if result else [],
                        "outdir": outdir,
                    },
                )
            )
        except Exception as exc:  # noqa: BLE001
            if self.cancel.is_set():
                self.queue.put(("cancelled", None))
            else:
                self.queue.put(("error", pytube.friendly_error(exc)))

    def _cancel_download(self) -> None:
        if not self.busy:
            return
        self.cancel.set()
        self._set_status("Membatalkan unduhan...", MUTED)

    # ---------------------------------------------------------------- polling
    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "info":
                    self._show_info(payload)
                elif kind == "progress":
                    self._show_progress(payload)
                elif kind == "finished":
                    self.detail_label.configure(text=f"Stream selesai: {payload}")
                elif kind == "postprocess":
                    self._set_status(payload, ACCENT)
                elif kind == "done":
                    self._show_done(payload)
                elif kind == "cancelled":
                    self._finish_cancelled()
                elif kind == "error":
                    self._show_error(payload)
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll)
        except tk.TclError:
            pass

    def _show_info(self, info: dict) -> None:
        self.title_label.configure(text=info["title"])
        if info["playlist"]:
            count = info.get("count") or "?"
            self.meta_label.configure(text=f"Playlist  •  {count} video")
            return
        parts = []
        if info.get("uploader"):
            parts.append(info["uploader"])
        if info.get("duration"):
            parts.append(pytube.human_duration(info["duration"]))
        if info.get("view_count"):
            views = f"{info['view_count']:,}".replace(",", ".")
            parts.append(f"{views} tayangan")
        self.meta_label.configure(text="  •  ".join(parts))

    def _show_progress(self, data: dict) -> None:
        self.progress.configure(value=data["percent"])
        self.percent_label.configure(text=f"{data['percent']:.1f}%")
        phase = "audio" if data["audio"] else "video"
        self._set_status(f"Mengunduh {phase}...", ACCENT)
        self.detail_label.configure(
            text=(
                f"{data['done']} / {data['total']}   •   "
                f"{data['speed']}   •   ETA {data['eta']}"
            )
        )

    def _show_done(self, data: dict) -> None:
        outdir = data["outdir"]
        paths = data["paths"]
        self.last_outdir = Path(outdir)
        self._set_running(False)
        self.progress.configure(value=100)
        self.percent_label.configure(text="100%")
        self._set_status("✓ Unduhan selesai!", SUCCESS)
        self.open_btn.configure(state="normal")

        if paths:
            extra = f"  (+{len(paths) - 1} file lainnya)" if len(paths) > 1 else ""
            self.detail_label.configure(text=f"{paths[0]}{extra}")
        else:
            self.detail_label.configure(text=f"Folder: {outdir}")

    def _show_error(self, message: str) -> None:
        self._set_running(False)
        self.progress.configure(value=0)
        self.percent_label.configure(text="")
        self._set_status("✖ Unduhan gagal.", ERROR)
        self.detail_label.configure(text=message)
        messagebox.showerror(APP_NAME, message)

    def _finish_cancelled(self) -> None:
        self._set_running(False)
        self.progress.configure(value=0)
        self.percent_label.configure(text="")
        self._set_status("Unduhan dibatalkan.", MUTED)
        self.detail_label.configure(text="")

    # ------------------------------------------------------------------ lain
    def _open_folder(self) -> None:
        path = self.last_outdir
        try:
            if sys.platform == "win32":
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Tidak bisa membuka folder:\n{exc}")

    def _on_close(self) -> None:
        if self.busy:
            if not messagebox.askyesno(
                APP_NAME, "Unduhan sedang berjalan. Batalkan dan keluar?"
            ):
                return
            self.cancel.set()
        self.root.destroy()


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def _enable_dpi() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main() -> None:
    _enable_dpi()
    root = tk.Tk()
    root.geometry("840x680")
    root.minsize(760, 620)
    root.update_idletasks()
    width = 840
    height = 680
    x = max(0, (root.winfo_screenwidth() - width) // 2)
    y = max(0, (root.winfo_screenheight() - height) // 2 - 10)
    root.geometry(f"{width}x{height}+{x}+{y}")
    PyTubeGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
