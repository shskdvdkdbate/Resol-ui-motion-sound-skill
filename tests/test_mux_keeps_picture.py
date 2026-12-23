"""The mux step must never shorten the picture.

`master_mux.py --video` used `-shortest`, so a sound sheet shorter than the clip silently cut the video
down to the length of the sound (an 8 s clip with a 3 s sheet came out 3 s long, 89 of 240 frames left).
The picture is the user's own footage: it keeps its full length, and the audio is padded instead.
"""
import json, os, shutil, subprocess, sys
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SK = os.path.join(ROOT, "resolui")
SCRIPTS = os.path.join(SK, "scripts")
have_ffmpeg = shutil.which("ffmpeg") and shutil.which("ffprobe")
needs_ffmpeg = pytest.mark.skipif(not have_ffmpeg, reason="ffmpeg not installed")


def probe_duration(path):
    """Whole-file duration in seconds."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def picture_duration(path):
    """Video duration in seconds from the packet count (mp4 stream headers often say N/A)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                        "-show_entries", "stream=nb_read_packets,r_frame_rate", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    rate, packets = r.stdout.strip().split(",")
    num, den = rate.split("/")
    return int(packets) / (float(num) / float(den))


def audio_duration(path):
    """Audio stream duration in seconds."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                        "-show_entries", "stream=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def make_video(path, seconds):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"testsrc2=size=320x180:rate=30:duration={seconds}", "-pix_fmt", "yuv420p", str(path)],
                   check=True, capture_output=True)


def render_sheet(tmp_path, seconds):
    """A tiny valid event sheet of the requested length -> raw wav."""
    sheet = tmp_path / "events.json"
    json.dump({"meta": {"duration": seconds, "palette": "soft_gear", "seed": 2026},
               "events": [{"t": 0.5, "fx": "bell", "db": -20, "note": "D5"}]},
              open(sheet, "w"))
    raw = tmp_path / "raw.wav"
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "render.py"), "--project", str(sheet),
                    "--out", str(raw)], check=True, capture_output=True)
    return raw


def master(tmp_path, raw, video, name):
    out_wav, out_video = tmp_path / f"{name}.wav", tmp_path / f"{name}.mp4"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "master_mux.py"), "--raw", str(raw),
                        "--out-wav", str(out_wav), "--video", str(video), "--out-video", str(out_video)],
                       check=True, capture_output=True, text=True)
    return out_video, r.stdout


@needs_ffmpeg
def test_short_sound_sheet_does_not_cut_the_picture(tmp_path):
    """A 3 s sheet on an 8 s clip: the video must come out 8 s, with the sound padded."""
    video = tmp_path / "clip8.mp4"
    make_video(video, 8)
    raw = render_sheet(tmp_path, 3.0)
    out, stdout = master(tmp_path, raw, video, "out")
    assert abs(probe_duration(str(video)) - 8.0) < 0.05
    assert abs(picture_duration(str(out)) - 8.0) < 0.1, \
        f"picture was cut: {picture_duration(str(out)):.2f} s of 8.00 s left"
    assert abs(audio_duration(str(out)) - 8.0) < 0.2, "audio was not padded to the picture"
    assert "padded" in stdout.lower()


@needs_ffmpeg
def test_longer_sound_sheet_is_trimmed_to_the_picture(tmp_path):
    """A sheet longer than the clip still ends with the picture (no trailing silence)."""
    video = tmp_path / "clip4.mp4"
    make_video(video, 4)
    raw = render_sheet(tmp_path, 9.0)
    out, _ = master(tmp_path, raw, video, "out2")
    assert abs(picture_duration(str(out)) - 4.0) < 0.1
    assert probe_duration(str(out)) < 4.2
