#!/usr/bin/env python3
"""Objective QA of a finished mix. Prints loudness/peak/band balance, checks that audio transients line up with
motion peaks, draws a spectrogram.   python scripts/verify.py final.wav --analysis work/analysis/analysis.json --png qa.png

Everything that only feeds the picture (the waveform, the spectrogram, the transient envelope) runs on a
decimated copy with a capped number of time columns, so a long mix costs the same memory as a short one.
"""
import argparse, json, re, subprocess
import numpy as np
import scipy.signal as sg

PLOT_SR = 24000          # the QA bands stop at 12 kHz, so 24 kHz sampling shows everything they judge
PLOT_COLUMNS = 2000      # hard cap on time columns: memory and PNG size stay flat at any duration


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", "48000", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2), 48000


def decimate(x, sr, target=PLOT_SR):
    """A cheap copy for pictures: at 48 kHz a 3-minute mix needs ~1 GB for a full-length spectrogram."""
    factor = max(1, int(sr // target))
    if factor == 1:
        return x, sr
    return sg.decimate(x, factor, ftype="fir", zero_phase=True), sr // factor


def spectrogram(y, sr):
    """Spectrogram of an already-decimated signal, time axis max-pooled to at most PLOT_COLUMNS columns."""
    nperseg = min(1024, len(y))
    f, t, S = sg.spectrogram(y, sr, nperseg=nperseg, noverlap=max(0, nperseg - 256))
    if S.shape[1] > PLOT_COLUMNS:
        k = int(np.ceil(S.shape[1] / PLOT_COLUMNS))
        n = (S.shape[1] // k) * k
        S = S[:, :n].reshape(S.shape[0], -1, k).max(axis=2)
        t = t[:n].reshape(-1, k).mean(axis=1)
    return f, t, S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio"); ap.add_argument("--analysis"); ap.add_argument("--png")
    ap.add_argument("--target-lufs", type=float, default=-16.5)
    a = ap.parse_args()
    x, sr = load(a.audio); m = x.mean(axis=1)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.audio, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    t = r.stderr.split("Summary:")[-1]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", t).group(1)); TP = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", t).group(1))
    LRA = float(re.search(r"LRA:\s+([\d.]+) LU", t).group(1))
    f, P = sg.welch(m, sr, nperseg=8192); tot = P.sum()
    bands = {k: round(10 * np.log10(P[(f >= lo) & (f < hi)].sum() / tot + 1e-12), 1) for k, (lo, hi) in
             {"80-300": (80, 300), "300-1k": (300, 1000), "1k-4k": (1000, 4000), "4k-12k": (4000, 12000)}.items()}
    print(f"duration {len(m)/sr:.2f}s | integrated {I:.1f} LUFS (target {a.target_lufs}) | LRA {LRA:.1f} LU | true-peak {TP:.1f} dBFS")
    print("band balance (dB rel. total):", bands)
    sub = 10 * np.log10(P[f < 80].sum() / tot + 1e-12)
    flags = []
    if abs(I - a.target_lufs) > 1.0: flags.append("loudness off target")
    if TP > -1.0: flags.append("peak too hot (> -1 dBFS)")
    if sub > -14: flags.append("too much energy < 80 Hz (phone speakers cannot play it)")
    if bands["4k-12k"] > -12: flags.append("very bright - may feel harsh, not 'soft'")
    if LRA > 9: flags.append("dynamic range large - some moments may jump out")
    # transient alignment (envelope on the decimated copy: it is low-passed to 300 Hz anyway)
    if a.analysis:
        peaks = json.load(open(a.analysis))["motion_peaks"]
        env, esr = decimate(m, sr)
        env = np.abs(sg.hilbert(env)); env = sg.sosfiltfilt(sg.butter(2, 300, 'low', fs=esr, output='sos'), env)
        print("\nmotion peak -> strongest audio envelope within [-80ms, +120ms]  (offset in ms; +ve = audio after picture)")
        late = 0
        for p in peaks:
            if p["energy"] < 3: continue
            s = int((p["t"] - .08) * esr); w = env[max(0, s):s + int(.2 * esr)]
            if not len(w): continue
            off = (np.argmax(w) / esr - .08) * 1000
            if off > 70: late += 1
            print(f"  {p['t']:6.2f}s  energy {p['energy']:6.1f}   audio {off:+5.0f} ms")
        if late > len(peaks) / 2: flags.append("most hits land >70ms late - recheck event times")
    print("\nFLAGS:", flags if flags else "none - looks healthy")
    if a.png:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        y, psr = decimate(m, sr)
        ff, tt, S = spectrogram(y, psr)
        fig, ax = plt.subplots(2, 1, figsize=(14, 7), gridspec_kw={"height_ratios": [1, 2]})
        ax[0].plot(np.arange(len(y)) / psr, y, lw=.3); ax[0].set_xlim(0, len(y) / psr)
        ax[1].imshow(10 * np.log10(S + 1e-12), aspect="auto", origin="lower",
                     extent=[tt[0], tt[-1], ff[0], ff[-1]], vmin=-120, vmax=-45)
        ax[1].set_ylim(0, min(12000, psr / 2))
        plt.tight_layout(); plt.savefig(a.png, dpi=70); print("spectrogram ->", a.png)


if __name__ == "__main__":
    main()
