# Portal Soundboard

A lightweight, self-hosted soundboard for the original **Portal (2007)**. Play GLaDOS, sentry turret and music clips from a mobile or desktop browser over your local network.

Designed for quick access to recognisable voice lines, with curated English labels, automated audio preparation and optional Whisper transcription — without a framework or database.

> [!IMPORTANT]
> **Portal game files are required and are not included in this repository.**
>
> You must obtain a legally acquired copy of the original game and extract the required audio files separately. The installer prepares your existing game audio; it does not download or distribute game assets.

## Preview

<p align="center">
  <img src="docs/screenshot-mobile.png" alt="Portal Soundboard showing the sentry turret voice lines" width="650">
</p>

<p align="center">
  <em>The mobile-friendly soundboard interface, showing the sentry turret voice library.</em>
</p>

## Features

- **Three sound categories** — GLaDOS, Turrets and Music, including the iconic radio loop.
- **421 curated English labels** — combining community dialogue catalogues, Whisper transcription and manual refinement.
- **Instant search** — find clips by their English label or original filename.
- **Favourites** — save frequently used clips locally in your browser.
- **Random playback** — play a random clip from the current selection.
- **Immediate stop control** — interrupt playback at any time.
- **Mobile-friendly interface** — MP3 playback with HTTP byte-range support, including Safari compatibility.
- **Automated installation** — prepare and convert audio from your existing Portal game directory.
- **Optional Whisper transcription** — generate or customise your own dialogue labels.
- **Minimal dependencies** — only standard Python is required to run the finished soundboard.

## Requirements

- Linux; tested on Debian 13 (Trixie). Bash, GNU coreutils and Python 3 (3.9+; tested with 3.13).
- FFmpeg with `libmp3lame` for the initial WAV-to-MP3 conversion.
- An **already extracted, legally obtained copy of the original Portal game audio**. The game directory and sound files are not supplied by this repository and must be obtained separately. A VPK archive alone is not sufficient: extract the relevant audio first.
- A modern browser; a phone and the server must be on the same reachable LAN/Wi-Fi for remote playback.
- Optional: `python3-venv`, faster-whisper and internet access for the initial model download if generating your own transcripts. CPU mode works without a dedicated GPU; the medium model needs more RAM and disk space than the small model.

Only Python is needed to run the finished soundboard. FFmpeg and Whisper are preparation tools.

## Source layout

The installer accepts either a game root containing `portal/sound` or the `portal` directory containing `sound` directly. It expects this structure inside the extracted game:

```text
portal/
└── sound/
    ├── vo/aperture_ai/                 # WAV voice lines
    ├── npc/turret_floor/               # WAV voice lines
    ├── music/                          # MP3 tracks
    └── ambient/music/looping_radio_mix.wav
```

The separate `escape` music folder is intentionally not included; GLaDOS dialogue with `escape_` filenames in `aperture_ai` is included.

## Installation

Download or clone this repository, then run its installer. For Debian, the installer installs missing `python3` and `ffmpeg` packages through APT (using sudo if needed). It does not download game content. Use `--no-apt` if dependencies are already managed separately.

```bash
bash /path/to/portal-soundboard/install.sh --input "/path/to/Portal"
```

Replace the example paths with your actual paths. If you are already in the extracted game root, the input flag can be omitted:

```bash
cd "/path/to/Portal"
bash /path/to/portal-soundboard/install.sh
```

By default, output is `GLaDOS` inside the chosen input directory (the current working directory if no input is specified). To put the library elsewhere:

```bash
bash /path/to/portal-soundboard/install.sh \
    --input "/path/to/Portal" --output "$HOME/GLaDOS"
```

Relative input/output paths are resolved against the directory from which you run the installer. `-i` and `-o` are short aliases. `--help` lists the options.

The installer converts WAVs to 320 kb/s MP3s, copies the music MP3s without re-encoding, converts the radio WAV, and copies the scripts and default labels into the output directory. Existing destination files are skipped, including customised labels and scripts; originals are not modified. Re-running fills missing files. To update a script deliberately, copy the new version over it yourself after making a backup.

```text
GLaDOS/
├── aperture_ai/
├── turret_floor/
├── music/
├── start-soundboard.py
├── generate_labels.py
└── labels.txt
```

The reference library has 344 GLaDOS clips, 64 turret clips and 13 music tracks. Other game versions may differ; unmatched files still play using their filenames as labels.

## Start the soundboard

```bash
cd "$HOME/GLaDOS"                 # or your chosen output directory
python3 start-soundboard.py
```

Open `http://localhost:8000` on the server, or `http://SERVER_LAN_IP:8000` on your phone. On Linux, `hostname -I` can help identify the server's LAN address. Stop with Ctrl+C. Restart after adding files or editing labels.

Optional arguments:

```bash
python3 start-soundboard.py /path/to/GLaDOS --port 8080
python3 start-soundboard.py --host 127.0.0.1
```

The default bind is `0.0.0.0` on port 8000. This is a basic HTTP server without authentication or TLS: use only on a trusted local network. Do not forward the port to the public internet. Restrict access using the host firewall if necessary. Only scanned MP3s and the soundboard page are served.

## Labels and optional transcription

The included mapping uses UTF-8 text, with one entry per line. Keys are folder-qualified filenames without `.mp3`. Short spoken phrases are preferred; longer dialogue uses a recognisable excerpt, usually under 50 characters. Non-verbal sounds have descriptive labels. Edit the text after the first colon; restart the server to see changes.

```text
turret_floor/turret_active_7: There you are.
music/looping_radio_mix: Radio music
```

Whisper is not required to use the supplied labels. To install it during setup, add `--whisper`:

```bash
bash /path/to/portal-soundboard/install.sh -i /path/to/Portal -o "$HOME/GLaDOS" --whisper
```

Or install it later in a virtual environment:

```bash
cd "$HOME/GLaDOS"
sudo apt install python3-venv ffmpeg
python3 -m venv .venv
source .venv/bin/activate
python -m pip install faster-whisper==1.2.1
```

The merged `generate_labels.py` defaults to filling missing labels with `small.en`. It decodes with FFmpeg to avoid the PyAV `metadata_errors` incompatibility encountered with faster-whisper 1.2.1. Model files are fetched from Hugging Face on first use; a token is normally unnecessary for public models.

```bash
python generate_labels.py
# Re-transcribe all turrets into a separate mapping, preserving full wording:
python generate_labels.py --model medium.en --only turret_floor --all --verbatim --output labels-turrets-medium.txt
# Re-transcribe GLaDOS into another file:
python generate_labels.py --model medium.en --only aperture_ai --all --verbatim --output labels-glados-medium.txt
# Test five clips with short labels:
python generate_labels.py --model medium.en --only turret_floor --all --limit 5 --chars 50 --output labels-test.txt
```

`--all` replaces existing voice labels in the chosen output and creates a uniquely named backup. A new alternate output starts from `labels.txt` if available. `--only` selects one voice folder; music is never transcribed. Known non-verbal sounds are labelled descriptively. `--words`, `--chars`, `--limit`, `--verbatim` and an optional positional audio directory are supported. Progress is saved after each successful clip; failed or empty transcripts leave existing labels unchanged. Review the results before replacing `labels.txt`. With curated labels already present, a default run will typically have nothing to do.

## Dialogue references and attribution

The supplied labels were developed from the original game recordings, local Whisper results, custom editing and selected checks against community-maintained filename catalogues:

- [GLaDOS dialogue (Portal) — Combine OverWiki](https://combineoverwiki.net/wiki/GLaDOS/Quotes/Portal)
- [Aperture Science Sentry Turret quotes — Combine OverWiki](https://combineoverwiki.net/wiki/Aperture_Science_Sentry_Turret/Quotes)
- [Personality Construct quotes — Combine OverWiki](https://combineoverwiki.net/wiki/Aperture_Science_Personality_Construct/Quotes)
- [Turret voice lines — Portal Wiki](https://theportalwiki.com/wiki/Turret_voice_lines)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)

Labels are not a verified verbatim transcript; community catalogues and game builds can differ. Contributions correcting labels are welcome; provide filenames and do not upload game audio.

## Copyright and scope

Portal, its characters, music, dialogue and original game assets belong to their respective rights holders, including Valve. This is an unofficial fan project, not affiliated with or endorsed by Valve. No game audio, game archives or model weights are distributed here. Obtain the game files separately and comply with applicable licence terms. The label file contains short dialogue excerpts and descriptive cues, not a claim of ownership over the underlying dialogue. Do not commit extracted audio, even if you own the game.

No software licence has been selected yet; the repository maintainer should choose one for the original code before publishing if they want to grant reuse rights. Any such licence should not purport to cover third-party game content or community material.

## Testing

The preparation workflow was smoke-tested on Debian 13 (Trixie), Python 3.13.5 and FFmpeg 7.1.5 using synthetic audio: default and custom paths (including spaces), repeated installs, MP3 conversion, lossless copying of existing MP3 files, HTTP range responses and JavaScript syntax. The 421 mapping keys were checked against the reference MP3 library. The merged transcription utility was tested with real FFmpeg decoding and a simulated recogniser; an end-to-end Whisper model download and inference run, APT installation of missing dependencies, and fresh iPhone playback were not repeated for this release.
