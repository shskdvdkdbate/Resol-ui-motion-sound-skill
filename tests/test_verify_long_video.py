"""QA has to survive a long mix.

`verify.py --png` built a full-length spectrogram at 48 kHz and drew it with pcolormesh: a 60 s mix peaked
at ~970 MB, 120 s at ~1.7 GB, and a 180 s mix was OOM-killed after 6 s with no report at all - so every
video over ~2 minutes shipped unmeasured, which is exactly what SKILL.md says never to do.

The picture now comes from a decimated copy with a capped number of time columns, so the cost is flat.
"""
import json, os, shutil, subprocess, sys, time
import numpy as np
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SK = os.path.join(ROOT, "resolui")
SCRIPTS = os.path.join(SK, "scripts")
have_ffmpeg = shutil.which("ffmpeg") and shutil.which("ffprobe")
needs_ffmpeg = pytest.mark.skipif(not have_ffmpeg, reason="ffmpeg not installed")
needs_proc = pytest.mark.skipif(not os.path.exists("/proc/self/status"), reason="/proc is needed to sample memory")


def sparse_mix(path, seconds, every=1.5):
    """A realistic long mix: quiet bed plus a short hit every `every` seconds, written as 48 kHz stereo."""
    sr = 48000
    n = int(seconds * sr)
    x = np.zeros((n, 2), np.float32)
    t = np.arange(int(0.12 * sr)) / sr
    hit = (np.sin(2 * np.pi * 900 * t) * np.exp(-t / 0.03) * 0.25).astype(np.float32)
    at = 0.5
    while at + 0.12 < seconds:
        i = int(at * sr)
        x[i:i + len(hit)] += hit[:, None]
        at += every
    x += (np.random.default_rng(0).standard_normal((n, 2)) * 0.0005).astype(np.float32)
    from scipy.io import wavfile
    wavfile.write(path, sr, x)
    return path


def peak_rss_mb(cmd):
    """Run cmd, sampling the child's peak RSS (VmHWM) from /proc. Returns (returncode, peak_mb, stdout, stderr)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    peak = 0
    while proc.poll() is None:
        try:
            with open("/proc/%d/status" % proc.pid) as f:
                for line in f:
                    if line.startswith("VmHWM:"):
                        peak = max(peak, int(line.split()[1]) // 1024)
                        break
        except OSError:
            pass
        time.sleep(0.02)
    out, err = proc.communicate()
    return proc.returncode, peak, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


@needs_ffmpeg
@needs_proc
def test_verify_completes_on_a_three_minute_mix(tmp_path):
    """180 s of audio: the QA must finish, stay well under a gigabyte, and still draw the picture."""
    wav = sparse_mix(tmp_path / "long.wav", 180)
    png = tmp_path / "qa.png"
    t0 = time.time()
    rc, peak_mb, out, err = peak_rss_mb([sys.executable, os.path.join(SCRIPTS, "verify.py"), str(wav), "--png", str(png)])
    assert rc == 0, f"verify died on a 180 s mix (rc={rc}, peak {peak_mb} MB)\n{err[-800:]}"
    assert peak_mb < 700, f"verify peaked at {peak_mb} MB on a 180 s mix"
    assert "FLAGS:" in out and "band balance" in out, out
    assert png.exists() and png.stat().st_size > 20_000, "no spectrogram written"
    assert time.time() - t0 < 90


@needs_ffmpeg
def test_verify_still_measures_a_short_mix(tmp_path):
    """The short path keeps its numbers: loudness, bands, flags and the sync table."""
    wav = sparse_mix(tmp_path / "short.wav", 6)
    analysis = tmp_path / "analysis.json"
    json.dump({"duration_s": 6.0, "fps": 30, "motion_peaks": [{"t": 0.5, "energy": 40.0}, {"t": 2.0, "energy": 12.0}]},
              open(analysis, "w"))
    png = tmp_path / "qa.png"
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "verify.py"), str(wav),
                        "--analysis", str(analysis), "--png", str(png)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert "integrated" in r.stdout and "band balance" in r.stdout and "FLAGS:" in r.stdout
    assert "0.50s" in r.stdout and "2.00s" in r.stdout, r.stdout
    assert png.exists()
