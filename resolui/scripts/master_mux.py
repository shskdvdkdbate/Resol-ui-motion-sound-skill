#!/usr/bin/env python3
"""Master a raw render to a target loudness (gain + true-peak-safe limiter), then optionally mux onto the video.
   python scripts/master_mux.py --raw /tmp/raw.wav --video in.mp4 --out-wav out.wav --out-video out.mp4 --lufs -16.5
   python scripts/master_mux.py --raw /tmp/raw.wav --out-wav out.wav --palette premium_dark   # -17 LUFS from the palette"""
import argparse, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soundkit.render import load_palette

DEFAULT_LUFS, DEFAULT_LIMIT = -16.5, 0.84


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def duration(path):
    """Container duration in seconds, or None when it cannot be read."""
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def measure(path):
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr.split("Summary:")[-1]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    LRA = float(re.search(r"LRA:\s+([\d.]+) LU", tail).group(1))
    TP = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    return I, LRA, TP


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out-wav", required=True)
    ap.add_argument("--video"); ap.add_argument("--out-video")
    ap.add_argument("--palette", default=None, help="palette name (palettes/<name>.json) or a path; its master.lufs and master.limit become the defaults")
    ap.add_argument("--lufs", type=float, default=None, help="integrated target in LUFS (default: the palette's master.lufs, else -16.5)")
    ap.add_argument("--limit", type=float, default=None, help="linear ceiling (default: the palette's master.limit, else 0.84 = -1.5 dBFS)")
    a = ap.parse_args()
    pal = load_palette(a.palette, os.path.join(os.path.dirname(__file__), "..", "palettes")) if a.palette else None
    master = (pal or {}).get("master", {})
    lufs = a.lufs if a.lufs is not None else master.get("lufs", DEFAULT_LUFS)
    limit = a.limit if a.limit is not None else master.get("limit", DEFAULT_LIMIT)
    src = "flag" if a.lufs is not None else ("palette " + pal["name"] if pal else "default")
    I, _, _ = measure(a.raw)
    gain = round(lufs - I, 2)
    r = run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", a.raw, "-af",
             f"volume={gain}dB,alimiter=limit={limit}:attack=4:release=80:level=disabled",
             "-c:a", "pcm_s24le", "-ar", "48000", a.out_wav])
    if r.returncode: sys.exit(r.stderr)
    I2, LRA, TP = measure(a.out_wav)
    print(f"raw {I:.1f} LUFS -> gain {gain:+.2f} dB -> final {I2:.1f} LUFS, LRA {LRA:.1f} LU, peak {TP:.1f} dBFS "
          f"(target {lufs:.1f} LUFS from {src}, limit {limit:g})")
    if a.video and a.out_video:
        vdur, adur = duration(a.video), duration(a.out_wav)
        if vdur and adur:
            if adur < vdur - 0.02:
                print(f"sound {adur:.2f}s, picture {vdur:.2f}s -> audio padded with silence; the picture is not cut")
            elif adur > vdur + 0.02:
                print(f"sound {adur:.2f}s, picture {vdur:.2f}s -> audio trimmed to the picture")
        # apad: the sound keeps running as silence past its own end, so -shortest ends on the PICTURE.
        # Without it a sound sheet shorter than the clip cut the video down to the length of the sound.
        r = run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", a.video, "-i", a.out_wav, "-map", "0:v", "-map", "1:a",
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-af", "apad", "-shortest",
                 "-movflags", "+faststart", a.out_video])
        if r.returncode: sys.exit(r.stderr)
        print("muxed ->", a.out_video, "(video stream copied, original audio replaced)")


main()
