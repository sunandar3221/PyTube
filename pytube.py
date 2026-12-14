#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyTube - Pengunduh video YouTube & MP3 berbasis CLI.

Fitur:
  * Unduh video YouTube hingga Full HD (1080p) / 4K (2160p)
  * Unduh audio dan konversi otomatis ke MP3 (hingga 320 kbps)
  * Dukungan playlist, cookies, proxy, dan progress bar
  * Mode interaktif jika dijalankan tanpa argumen

Contoh:
  python pytube.py "https://youtu.be/dQw4w9WgXcQ"
  python pytube.py "https://youtu.be/dQw4w9WgXcQ" -q 1080p
  python pytube.py "https://youtu.be/dQw4w9WgXcQ" --audio
  python pytube.py "https://youtu.be/dQw4w9WgXcQ" --list-formats
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import sys
import time
from pathlib import Path

APP_NAME = "PyTube"
VERSION = "1.1.1"
DEFAULT_OUTPUT = Path.home() / "Downloads" / "PyTube"
QUALITY_CHOICES = ("2160p", "1440p", "1080p", "720p", "480p", "360p")
BITRATE_CHOICES = ("128", "192", "256", "320")

PP_LABELS = {
    "Merger": "Menggabungkan video + audio...",
    "ExtractAudio": "Mengonversi audio ke MP3...",
    "FFmpegExtractAudio": "Mengonversi audio ke MP3...",
    "Metadata": "Menambahkan metadata...",
    "FFmpegMetadata": "Menambahkan metadata...",
    "EmbedThumbnail": "Menempelkan thumbnail...",
    "MoveFiles": "Merapikan file...",
    "FFmpegVideoConvertor": "Mengonversi video...",
    "FFmpegVideoRemuxer": "Remux video...",
}

# --------------------------------------------------------------------------
# Terminal helper
# --------------------------------------------------------------------------
try:  # Pastikan karakter Unicode tampil di konsol Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _enable_ansi() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass


_enable_ansi()


def _color(text: str, code: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"\x1b[{code}m{text}\x1b[0m"


def bold(text: str) -> str:
    return _color(text, "1")


def dim(text: str) -> str:
    return _color(text, "2")


def red(text: str) -> str:
    return _color(text, "31")


def green(text: str) -> str:
    return _color(text, "32")


def yellow(text: str) -> str:
    return _color(text, "33")


def cyan(text: str) -> str:
    return _color(text, "36")


def banner() -> None:
    print()
    print(cyan("  ========================================================"))
    print(
        cyan("   ") + bold("PyTube") + f" v{VERSION}"
        + cyan("  |  YouTube Video & MP3 Downloader")
    )
    print(cyan("   Video Full HD s/d 4K  |  MP3 s/d 320 kbps"))
    print(cyan("  ========================================================"))


# --------------------------------------------------------------------------
# Util
# --------------------------------------------------------------------------
def human_bytes(num) -> str:
    if not num:
        return "?"
    num = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} {unit}"
        num /= 1024
    return f"{num:.1f} GB"


def human_duration(seconds) -> str:
    if not seconds:
        return "?"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def human_eta(seconds) -> str:
    if not seconds or seconds < 0:
        return "--:--"
    minutes, secs = divmod(int(seconds), 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def resolve_url(raw: str) -> str:
    raw = (raw or "").strip().strip('"').strip("'")
    if raw and not re.match(r"^https?://", raw, re.I):
        raw = "https://" + raw
    return raw


YOUTUBE_RE = re.compile(
    r"^https?://(?:[\w-]+\.)*(?:youtube\.com|youtu\.be|youtube-nocookie\.com)(?:[/?#]|$)",
    re.I,
)


def is_youtube(url: str) -> bool:
    return bool(YOUTUBE_RE.match(url))


def quality_height(name: str) -> int:
    return int(name.rstrip("p"))


def find_ffmpeg(explicit: str | None) -> str | None:
    """Kembalikan folder yang berisi ffmpeg, atau None."""
    if explicit:
        path = Path(explicit).expanduser()
        if path.is_file():
            return str(path.parent)
        return str(path)

    found = shutil.which("ffmpeg")
    if found:
        return str(Path(found).parent)

    here = Path(__file__).resolve().parent
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    patterns = [
        str(here / "bin" / exe),
        str(
            Path.home()
            / "AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/bin/ffmpeg.exe"
        ),
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    for pattern in patterns:
        for match in glob.glob(pattern, recursive=True):
            if Path(match).is_file():
                return str(Path(match).parent)
    return None


# --------------------------------------------------------------------------
# Progress reporter
# --------------------------------------------------------------------------
class Reporter:
    def __init__(self) -> None:
        self._last = 0.0
        self._line_len = 0
        self._last_pp: tuple[str | None, float] = (None, 0.0)
        self._interactive = sys.stdout.isatty()
        self._next_mark = 0.0

    def _clear_line(self) -> None:
        if self._line_len:
            sys.stdout.write("\r" + " " * self._line_len + "\r")
            sys.stdout.flush()
            self._line_len = 0

    def progress(self, data: dict) -> None:
        status = data.get("status")
        if status == "downloading":
            now = time.monotonic()
            if now - self._last < 0.1:
                return
            self._last = now

            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            done = data.get("downloaded_bytes") or 0
            percent = (done / total * 100.0) if total else 0.0
            speed = data.get("speed") or 0
            eta = data.get("eta") or 0

            width = 24
            filled = int(width * percent / 100.0)
            bar = "█" * filled + "░" * (width - filled)
            line = (
                f"  {bar} {percent:5.1f}%  "
                f"{human_bytes(done)}/{human_bytes(total)}  "
                f"{human_bytes(speed)}/s  ETA {human_eta(eta)}"
            )
            line = line[:120]
            if not self._interactive:
                # Saat output dialihkan (bukan terminal), cetak per 10%.
                if percent >= self._next_mark:
                    print(line)
                    self._next_mark = percent + 10
                return
            padding = max(0, self._line_len - len(line))
            sys.stdout.write("\r" + line + " " * padding)
            sys.stdout.flush()
            self._line_len = max(self._line_len, len(line))

        elif status == "finished":
            self._clear_line()
            name = Path(data.get("filename", "")).name
            print(green("  ✓") + f" Stream selesai: {name}")

    def postprocess(self, data: dict) -> None:
        if data.get("status") != "started":
            return
        self._clear_line()
        name = data.get("postprocessor", "")
        label = PP_LABELS.get(name)
        if not label:
            return
        # Beberapa postprocessor memicu event yang sama dua kali berturut-turut.
        now = time.monotonic()
        if label != self._last_pp[0] or now - self._last_pp[1] > 1.0:
            print(f"  {yellow('⚙')} {label}")
            self._last_pp = (label, now)


# --------------------------------------------------------------------------
# Info & format
# --------------------------------------------------------------------------
def print_media_info(info: dict) -> None:
    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        count = info.get("playlist_count") or len(entries)
        print(f"  {cyan('Playlist')} : {bold(info.get('title') or '?')}")
        print(f"  {cyan('Jumlah')}   : {count} video")
        return

    title = info.get("title") or "?"
    uploader = info.get("uploader") or info.get("channel") or "?"
    date = info.get("upload_date")
    if date and len(date) == 8:
        date = f"{date[:4]}-{date[4:6]}-{date[6:]}"

    print(f"  {cyan('Judul')}    : {bold(title)}")
    print(f"  {cyan('Channel')}  : {uploader}")

    meta = []
    if info.get("duration"):
        meta.append(human_duration(info["duration"]))
    if info.get("view_count"):
        meta.append(f"{info['view_count']:,}".replace(",", ".") + " tayangan")
    if date:
        meta.append(date)
    if meta:
        print(f"  {cyan('Info')}     : {'  •  '.join(meta)}")


def print_formats(info: dict) -> None:
    formats = info.get("formats") or []
    if not formats:
        print(yellow("  Tidak ada data format yang bisa ditampilkan."))
        return

    print()
    print(bold("  Format yang tersedia:"))
    print(
        dim(
            f"  {'ID':<12}{'EXT':<6}{'RESOLUSI':<14}{'FPS':<5}"
            f"{'VCODEC':<14}{'ACODEC':<14}{'UKURAN':>10}"
        )
    )
    for fmt in formats:
        vcodec = (fmt.get("vcodec") or "none").split(".")[0]
        acodec = (fmt.get("acodec") or "none").split(".")[0]
        if vcodec == "none" and acodec == "none":
            continue  # storyboard / entri tanpa info codec

        fmt_id = str(fmt.get("format_id", ""))
        ext = str(fmt.get("ext", ""))
        if vcodec == "none":
            resolution = "audio"
        elif fmt.get("height"):
            resolution = f"{fmt.get('width')}x{fmt.get('height')}"
        else:
            resolution = "?"

        fps_value = fmt.get("fps")
        fps = ""
        if fps_value:
            fps = (
                str(int(round(fps_value)))
                if abs(fps_value - round(fps_value)) < 0.01
                else f"{fps_value:.2f}"
            )

        size = fmt.get("filesize") or fmt.get("filesize_approx")
        size_str = human_bytes(size) if size else "~"
        print(
            f"  {fmt_id:<12}{ext:<6}{resolution:<14}{fps:<5}"
            f"{vcodec:<14}{acodec:<14}{size_str:>10}"
        )
    print()
    print(
        dim(
            "  Video tanpa audio (vcodec terisi, acodec 'none') akan "
            "digabung otomatis dengan audio terbaik."
        )
    )


# --------------------------------------------------------------------------
# Format & options
# --------------------------------------------------------------------------
def detect_js_runtimes() -> dict[str, dict[str, str]]:
    """Deteksi runtime JavaScript untuk tantangan EJS YouTube di yt-dlp."""
    runtimes: dict[str, dict[str, str]] = {}
    home = Path.home()
    candidates: dict[str, list[Path]] = {
        "deno": [
            home / ".deno" / "bin" / ("deno.exe" if os.name == "nt" else "deno"),
        ],
        "node": [
            Path(r"C:\Program Files\nodejs\node.exe"),
            Path(r"C:\Program Files (x86)\nodejs\node.exe"),
        ],
        "bun": [
            home / ".bun" / "bin" / ("bun.exe" if os.name == "nt" else "bun"),
        ],
        "quickjs": [],
    }
    for name, paths in candidates.items():
        found = shutil.which(name)
        if not found:
            for candidate in paths:
                if candidate.is_file():
                    found = str(candidate)
                    break
        runtimes[name] = {"path": found} if found else {}
    return runtimes


def base_ytdlp_options(
    ffmpeg_dir: str,
    cookies: str | None = None,
    proxy: str | None = None,
) -> dict:
    """Opsi dasar yt-dlp agar format YouTube modern terbaca lengkap."""
    options: dict = {
        "ffmpeg_location": ffmpeg_dir,
        "js_runtimes": detect_js_runtimes(),
        "remote_components": ["ejs:github"],
    }
    if cookies:
        options["cookiefile"] = cookies
    if proxy:
        options["proxy"] = proxy
    return options


def video_format_selector(height: int) -> str:
    """Prioritaskan MP4/H.264+AAC agar kompatibel, lalu fallback apa pun."""
    return (
        f"bv*[height<={height}][vcodec^=avc1]+ba[acodec^=mp4a]/"
        f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/"
        f"bv*[height<={height}]+ba/"
        f"b[height<={height}]/"
        f"bv*+ba/b/bv*/ba/best"
    )


def audio_format_selector() -> str:
    """Pilih stream audio terbaik dengan fallback luas."""
    return "ba/ba*/b/best"


def make_options(args, outdir: Path, ffmpeg_dir: str, is_playlist: bool) -> dict:
    reporter = Reporter()
    height = quality_height(args.quality)
    template = (
        "%(playlist_index)03d - %(title)s.%(ext)s"
        if is_playlist
        else "%(title)s.%(ext)s"
    )

    options: dict = {
        **base_ytdlp_options(ffmpeg_dir, args.cookies, args.proxy),
        "outtmpl": str(outdir / template),
        "noplaylist": not args.playlist,
        "windowsfilenames": True,
        "trim_file_name": 180,
        "continuedl": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "consoletitle": False,
        "retries": 10,
        "fragment_retries": 10,
        "concurrent_fragment_downloads": 4,
        "progress_hooks": [reporter.progress],
        "postprocessor_hooks": [reporter.postprocess],
    }
    if args.force:
        options["overwrites"] = True

    postprocessors: list[dict] = []
    if args.audio:
        options["format"] = audio_format_selector()
        postprocessors.append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(args.bitrate),
            }
        )
    else:
        options["format"] = video_format_selector(height)

    if args.embed_metadata:
        postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})
    if args.embed_thumbnail:
        options["writethumbnail"] = True
        postprocessors.append({"key": "EmbedThumbnail"})

    if postprocessors:
        options["postprocessors"] = postprocessors

    return options


def collect_paths(info: dict) -> list[Path]:
    paths: list[Path] = []

    def walk(node: dict) -> None:
        if not node:
            return
        if node.get("_type") == "playlist":
            for entry in node.get("entries") or []:
                walk(entry)
            return
        path = None
        for item in node.get("requested_downloads") or []:
            path = item.get("filepath") or path
        path = path or node.get("filepath") or node.get("_filename")
        if path:
            paths.append(Path(path))

    walk(info)
    return paths


# --------------------------------------------------------------------------
# Error handling
# --------------------------------------------------------------------------
def is_format_unavailable(exc: Exception) -> bool:
    low = str(exc).lower()
    return any(
        needle in low
        for needle in (
            "requested format is not available",
            "no video formats found",
            "only images are available",
        )
    )


def _with_player_client(options: dict, clients: list[str]) -> dict:
    updated = dict(options)
    extractor_args = dict(options.get("extractor_args") or {})
    youtube_args = dict(extractor_args.get("youtube") or {})
    youtube_args["player_client"] = clients
    extractor_args["youtube"] = youtube_args
    updated["extractor_args"] = extractor_args
    return updated


def extract_with_fallback(
    options: dict,
    url: str,
    download: bool,
    audio: bool = False,
):
    """Jalankan yt-dlp, lalu coba player_client/format cadangan bila format gagal."""
    from yt_dlp import YoutubeDL

    try:
        with YoutubeDL(options) as ydl:
            return ydl.extract_info(url, download=download)
    except Exception as exc:  # noqa: BLE001
        if not is_format_unavailable(exc):
            raise
        last_exc = exc

    attempts: list[dict] = []
    if "cookiefile" not in options:
        attempts.append(_with_player_client(options, ["android_vr", "tv", "web"]))
        attempts.append(_with_player_client(options, ["ios", "android", "mweb"]))
    else:
        attempts.append(_with_player_client(options, ["tv", "web_safari", "web"]))

    broad_format = audio_format_selector() if audio else "bv*+ba/b/bv*/ba/best"
    if options.get("format") != broad_format:
        broad_opts = dict(options)
        broad_opts["format"] = broad_format
        attempts.append(broad_opts)

    for attempt in attempts:
        try:
            with YoutubeDL(attempt) as ydl:
                return ydl.extract_info(url, download=download)
        except Exception as exc:  # noqa: BLE001
            if not is_format_unavailable(exc):
                raise
            last_exc = exc

    raise last_exc


def friendly_error(exc: Exception) -> str:
    msg = str(exc).strip()
    low = msg.lower()

    if "ffmpeg" in low and ("not found" in low or "not installed" in low):
        return (
            "FFmpeg tidak ditemukan. FFmpeg wajib ada untuk menggabungkan "
            "video Full HD dan konversi MP3.\n"
            "  Windows : winget install Gyan.FFmpeg\n"
            "  macOS   : brew install ffmpeg\n"
            "  Linux   : sudo apt install ffmpeg"
        )
    if "sign in" in low or "not a bot" in low or "confirm your age" in low:
        return (
            "YouTube meminta verifikasi (login / bukan bot).\n"
            "  Ekspor cookies browser dengan ekstensi 'Get cookies.txt LOCALLY',\n"
            "  lalu jalankan: python pytube.py \"URL\" --cookies cookies.txt"
        )
    if "private video" in low:
        return "Video ini privat dan tidak bisa diunduh."
    if "members-only" in low or "join this channel" in low:
        return "Video khusus member channel. Perlu cookies akun yang berlangganan."
    if "video unavailable" in low or "has been removed" in low or "does not exist" in low:
        return "Video tidak tersedia, dihapus, atau URL-nya salah."
    if "unsupported url" in low:
        return "URL tidak didukung. Pastikan itu tautan video YouTube yang valid."
    if "http error 429" in low or "too many requests" in low:
        return "Terlalu banyak permintaan (HTTP 429). Tunggu beberapa menit lalu coba lagi."
    if "timed out" in low or "connection" in low or "network" in low:
        return "Masalah koneksi internet. Periksa jaringan lalu coba lagi."
    if is_format_unavailable(exc):
        return (
            "Format yang diminta tidak tersedia untuk video ini.\n"
            "  Coba perbarui yt-dlp (pip install -U yt-dlp), pastikan Node.js atau Deno\n"
            "  terpasang, cek --list-formats, atau gunakan --cookies cookies.txt."
        )
    if "is not a valid url" in low:
        return "URL tidak valid."
    return msg or exc.__class__.__name__


# --------------------------------------------------------------------------
# Interactive mode
# --------------------------------------------------------------------------
def _ask(prompt: str, default: str | None = None) -> str:
    try:
        raw = input(prompt).strip()
    except EOFError:
        return default or ""
    if not raw and default is not None:
        return default
    return raw or ""


def interactive_setup(args) -> None:
    print(bold("  Mode interaktif") + dim("  (Ctrl+C untuk batal)"))
    print()

    while True:
        url = _ask("  URL YouTube : ")
        if not url:
            print(yellow("  URL tidak boleh kosong."))
            continue
        url = resolve_url(url)
        if is_youtube(url):
            args.url = url
            break
        print(red("  URL bukan tautan YouTube yang valid. Coba lagi."))

    print()
    print("  Format unduhan:")
    print("   [1] Video MP4  (Full HD)")
    print("   [2] Audio MP3  (320 kbps)")
    choice = _ask("  Pilih [1/2] (default 1): ", "1")
    args.audio = choice == "2"

    if not args.audio:
        print()
        print("  Kualitas video:")
        for index, quality in enumerate(QUALITY_CHOICES, start=1):
            note = "  <- Full HD" if quality == "1080p" else ""
            print(f"   [{index}] {quality}{note}")
        selection = _ask("  Pilih (default 3 = 1080p): ", "3")
        if selection.isdigit() and 1 <= int(selection) <= len(QUALITY_CHOICES):
            args.quality = QUALITY_CHOICES[int(selection) - 1]
        else:
            args.quality = "1080p"
    else:
        print()
        print("  Bitrate MP3:")
        for index, bitrate in enumerate(BITRATE_CHOICES, start=1):
            print(f"   [{index}] {bitrate} kbps")
        selection = _ask("  Pilih (default 4 = 320 kbps): ", "4")
        if selection.isdigit() and 1 <= int(selection) <= len(BITRATE_CHOICES):
            args.bitrate = BITRATE_CHOICES[int(selection) - 1]
        else:
            args.bitrate = "320"

    print()
    args.output = _ask(
        f"  Folder simpan (default {DEFAULT_OUTPUT}): ", str(DEFAULT_OUTPUT)
    )
    print()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pytube",
        description="PyTube - unduh video YouTube (Full HD/4K) atau MP3 dari terminal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Contoh:\n"
            '  python pytube.py "https://youtu.be/VIDEO_ID"\n'
            '  python pytube.py "https://youtu.be/VIDEO_ID" -q 1080p\n'
            '  python pytube.py "https://youtu.be/VIDEO_ID" --audio -b 320\n'
            '  python pytube.py "https://youtu.be/VIDEO_ID" --list-formats\n'
            '  python pytube.py "URL_PLAYLIST" --playlist -q 720p\n'
            "  python pytube.py            # mode interaktif\n"
        ),
    )
    parser.add_argument("url", nargs="?", help="URL video/playlist YouTube")
    parser.add_argument(
        "-a",
        "--audio",
        action="store_true",
        help="unduh audio lalu konversi ke MP3",
    )
    parser.add_argument(
        "-q",
        "--quality",
        default="1080p",
        choices=QUALITY_CHOICES,
        help="resolusi maksimum video (default: 1080p / Full HD)",
    )
    parser.add_argument(
        "-b",
        "--bitrate",
        default="320",
        choices=BITRATE_CHOICES,
        help="bitrate MP3 dalam kbps (default: 320)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=str(DEFAULT_OUTPUT),
        help=f"folder hasil unduhan (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="unduh seluruh video dalam playlist",
    )
    parser.add_argument(
        "--list-formats",
        action="store_true",
        help="tampilkan semua format yang tersedia lalu keluar",
    )
    parser.add_argument(
        "--cookies",
        metavar="FILE",
        help="file cookies.txt (untuk video privat/usia/bot-check)",
    )
    parser.add_argument(
        "--proxy",
        metavar="URL",
        help="proxy, contoh http://127.0.0.1:8080",
    )
    parser.add_argument(
        "--ffmpeg-location",
        metavar="PATH",
        help="lokasi ffmpeg jika tidak ada di PATH",
    )
    parser.add_argument(
        "--embed-thumbnail",
        action="store_true",
        help="sematkan thumbnail ke file hasil",
    )
    parser.add_argument(
        "--embed-metadata",
        action="store_true",
        help="sematkan metadata (judul, artis, dll.)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="timpa file yang sudah ada",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="paksa mode interaktif",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"{APP_NAME} {VERSION}",
    )
    return parser


def run(args) -> int:
    # URL
    if not args.url:
        if args.interactive or sys.stdin.isatty():
            interactive_setup(args)
        else:
            print(red("  URL YouTube diperlukan. Contoh:"))
            print('    python pytube.py "https://youtu.be/VIDEO_ID"')
            return 2
    elif args.interactive:
        interactive_setup(args)

    args.url = resolve_url(args.url)
    if not is_youtube(args.url):
        print(red("  URL tidak dikenali.") + " Masukkan tautan YouTube yang valid.")
        return 2

    # Folder output
    try:
        outdir = Path(args.output).expanduser().resolve()
        outdir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(red("  Gagal membuat folder output: ") + str(exc))
        return 2

    # FFmpeg
    ffmpeg_dir = find_ffmpeg(args.ffmpeg_location)
    if not ffmpeg_dir:
        print()
        print(red("  ✖ FFmpeg tidak ditemukan."))
        print("  FFmpeg dibutuhkan untuk menggabungkan video Full HD dan konversi MP3.")
        print("  Pasang dulu, lalu jalankan ulang:")
        print("    Windows : winget install Gyan.FFmpeg")
        print("    macOS   : brew install ffmpeg")
        print("    Linux   : sudo apt install ffmpeg")
        print("  Atau tunjuk lokasinya: --ffmpeg-location \"C:\\ffmpeg\\bin\"")
        return 1

    try:
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError
    except ImportError:
        print(red("  Modul yt-dlp belum terpasang."))
        print("  Jalankan: pip install -r requirements.txt")
        return 1

    prefetch: dict = {
        **base_ytdlp_options(ffmpeg_dir, args.cookies, args.proxy),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": not args.playlist,
        "skip_download": True,
        "extract_flat": "in_playlist" if args.playlist else False,
        "ignore_no_formats_error": True,
    }

    print()
    print(dim("  Mengambil informasi video..."))
    try:
        with YoutubeDL(prefetch) as ydl:
            info = ydl.extract_info(args.url, download=False)
    except Exception as exc:  # noqa: BLE001
        print(red("\n  ✖ Gagal mengambil info: "))
        print("  " + friendly_error(exc))
        return 1

    if not info:
        print(red("  ✖ Tidak ada data video yang bisa dibaca."))
        return 1

    is_playlist = info.get("_type") == "playlist"
    print()
    print_media_info(info)

    if args.list_formats:
        if is_playlist:
            print(yellow("  --list-formats hanya berlaku untuk satu video."))
            return 0
        print_formats(info)
        return 0

    if args.audio:
        print(f"  {cyan('Format')}   : MP3 {args.bitrate} kbps")
    else:
        print(f"  {cyan('Format')}   : MP4 video maks. {args.quality}")
    print(f"  {cyan('Folder')}   : {outdir}")
    print()
    print(dim("  Memulai unduhan... (Ctrl+C untuk batal)"))
    print()

    options = make_options(args, outdir, ffmpeg_dir, is_playlist)

    try:
        result = extract_with_fallback(
            options, args.url, download=True, audio=args.audio
        )
    except KeyboardInterrupt:
        print()
        print(yellow("  Dibatalkan oleh pengguna."))
        return 130
    except DownloadError as exc:
        print()
        print(red("  ✖ Unduhan gagal."))
        print("  " + friendly_error(exc))
        return 1
    except Exception as exc:  # noqa: BLE001
        print()
        print(red("  ✖ Terjadi kesalahan."))
        print("  " + friendly_error(exc))
        return 1

    paths = collect_paths(result) if result else []
    print()
    if paths:
        print(green("  ✓ Unduhan selesai!"))
        for path in paths:
            try:
                size = human_bytes(path.stat().st_size)
            except OSError:
                size = "?"
            print(f"    • {path}")
            print(dim(f"      {size}"))
    else:
        print(green("  ✓ Unduhan selesai."))
    print(f"  Folder: {outdir}")
    print()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    banner()
    try:
        return run(args)
    except KeyboardInterrupt:
        print()
        print(yellow("  Dibatalkan oleh pengguna."))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
