# Changelog
All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versions follow [SemVer](https://semver.org/).

## Unreleased
- Skill: new `references/craft.md` (client understanding, finishing) and `references/sources.md`; the Arabic theory guide moved to `docs/guides/`.
- `verify.py`: the QA report now survives long mixes. The waveform, the spectrogram and the transient envelope
  are drawn from a decimated copy with a capped number of time columns, so a 3-minute mix finishes in seconds
  (~600 MB) instead of being OOM-killed with no report at all. The printed loudness, bands, offsets and flags
  are unchanged.
- Docs grouped by type (`start/`, `guides/`, `project/`), one folder per language under `docs/i18n/`; getting started translated into all languages.
- Website rebuilt as pre-rendered static pages: faster first paint, scroll-adaptive background without blur filters, seamless before/after player, grouped docs sidebar, highlighted code.
- `analyze_video.py`: the motion pass streams frames from `ffmpeg` instead of buffering the clip, so peak memory
  stays flat (~220 MB) at any length: a 2-minute clip used to be OOM-killed. A video `ffprobe` cannot read now
  exits with a clear message instead of a `KeyError`.

## [1.0.0] — 2026-12-21
### Added
- **Resolui** brand: logo (light/dark, SVG + PNG, outlined text), mark, app icon, social preview, brand sheet.
- Repository restructured around an installable skill folder `resolui/` (`SKILL.md`, `references/`, `palettes/`, `scripts/`).
- Multilingual README (13 languages) generated from one template (`tools/build_readmes.py`).
- Example: silent source video + result with sound + sound map + event sheet + original scripts.
- "How the example was made" write-up (English, Arabic), getting started, architecture, brand guidelines.
- Smoke tests and GitHub Actions CI; issue/PR templates; contributing, security and conduct documents.

### Engine (from the pre-release prototype)
- Event-sheet renderer with 5 identity palettes, depth layer, pad bed, generators (`typed`, `text_burst`, `ratchet_decel`, `progress`, `pulses`).
- Tools: `analyze_video`, `draft_events`, `render`, `master_mux` (LUFS + limiter + mux), `verify` (spectrum, sync offsets, flags).
