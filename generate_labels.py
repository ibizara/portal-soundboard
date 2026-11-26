#!/usr/bin/env python3
"""One-off local transcription of MP3 clips with faster-whisper."""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

FOLDERS = ('aperture_ai', 'turret_floor', 'music')
NON_SPEECH = {
    'aperture_ai/ding_on': 'Announcement start chime',
    'aperture_ai/ding_off': 'Announcement end chime',
    'aperture_ai/escape_02_sphere_death_scream': 'Core death scream',
    'music/looping_radio_mix': 'Radio music',
}


def decode_audio(path):
    """Decode MP3 to Whisper's 16 kHz mono float32 input, bypassing PyAV."""
    import numpy as np
    proc = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
                           "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    audio = np.frombuffer(proc.stdout, dtype="<f4").astype(np.float32, copy=True)
    if not audio.size:
        raise ValueError("Decoded audio is empty")
    return audio


def shorten(text, limit=12, chars=50):
    text = ' '.join(text.split()).strip()
    if not text:
        return ''
    if len(text) <= chars and len(text.split()) <= limit:
        return text
    first = re.split(r'(?<=[.!?])\s+', text, maxsplit=1)[0]
    if len(first) <= chars and len(first.split()) <= limit:
        return first
    words = ' '.join(first.split()[:limit])
    return textwrap.shorten(words, width=chars, placeholder='…') if len(words) > chars else words.rstrip(',.!?;:')[:chars-1] + '…'


def read_mapping(path):
    lines = path.read_text(encoding='utf-8-sig').splitlines() if path.exists() else []
    result = {}
    for line in lines:
        if line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition(':')
        if sep:
            key = key.strip()
            if key.lower().endswith('.mp3'):
                key = key[:-4]
            result[key] = value.strip()
    return lines, result


def write_mapping(path, lines, updates):
    # Preserve comments, manual edits, and entries outside the current library.
    remaining = dict(updates)
    out = []
    for line in lines:
        key, sep, _ = line.partition(':')
        key = key.strip()
        if key.lower().endswith('.mp3'):
            key = key[:-4]
        if sep and not line.lstrip().startswith('#') and key in remaining:
            out.append(f'{key}: {remaining.pop(key)}')
        else:
            out.append(line)
    out.extend(f'{key}: {value}' for key, value in remaining.items())
    temp = path.with_suffix('.txt.tmp')
    temp.write_text('\n'.join(out)+'\n', encoding='utf-8')
    temp.replace(path)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--model', default='small.en', help='Whisper model (small.en is a CPU-friendly default; medium.en may be more accurate)')
    parser.add_argument('--limit', type=int, help='Process at most this many remaining voice clips')
    parser.add_argument('--all', action='store_true', help='Replace existing voice labels in selected folders')
    parser.add_argument('--only', choices=('aperture_ai', 'turret_floor'), help='Transcribe just this voice folder')
    parser.add_argument('--output', type=Path, default=Path('labels.txt'), help='Output mapping file, relative to the audio root unless absolute')
    parser.add_argument('--verbatim', action='store_true', help='Keep complete recognised wording without shortening')
    parser.add_argument('--words', type=int, default=12, help='Maximum words per shortened label')
    parser.add_argument('--chars', type=int, default=50, help='Maximum characters per shortened label')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    if args.chars < 5:
        parser.error('--chars must be at least 5')
    if args.words < 1:
        parser.error('--words must be positive')
    root = args.folder.expanduser().resolve()
    if not root.is_dir():
        parser.error(f'No such folder: {root}')
    path = root / args.output
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() and path != root / 'labels.txt' and (root / 'labels.txt').exists():
        shutil.copyfile(root / 'labels.txt', path)
    lines, existing = read_mapping(path)
    clips = [(f'{folder}/{p.stem}', p) for folder in FOLDERS for p in sorted((root/folder).glob('*')) if p.is_file() and p.suffix.lower() == '.mp3']
    if not clips:
        parser.error('No MP3 clips found in the three audio folders.')
    if args.all and path.exists():
        with tempfile.NamedTemporaryFile(prefix=path.stem + '.before-', suffix='.txt', dir=path.parent, delete=False) as backup:
            backup.write(path.read_bytes())
        print(f'Backup: {backup.name}')
    # Music is labelled from filenames, never sent to speech recognition.
    # Existing manual labels always take precedence during a normal run.
    updates = {}
    for key, p in clips:
        if args.only and not key.startswith(args.only + '/'):
            continue
        if existing.get(key) or existing.get(p.stem):
            continue
        if key.startswith('music/'):
            updates[key] = NON_SPEECH.get(key, p.stem.removeprefix('portal_').replace('_', ' ').title())
    if updates:
        lines = write_mapping(path, lines, updates)
        existing.update(updates)
        print(f'Added {len(updates)} starter/music labels.', flush=True)
    jobs = [(key,p) for key,p in clips if not key.startswith('music/') and
            (not args.only or key.startswith(args.only + '/')) and
            (args.all or not (existing.get(key) or existing.get(p.stem)))]
    if not jobs:
        print('All clips already have labels. Nothing to do.'); return
    if not shutil.which('ffmpeg'):
        parser.error('FFmpeg not found. Install it with sudo apt install ffmpeg.')
    if args.limit is not None:
        jobs = jobs[:args.limit]
    print(f'{len(jobs)} clips to process. Existing labels are preserved unless --all is used.', flush=True)
    model = None
    failures = 0
    consecutive_failures = 0
    saved = 0
    for i, (key, p) in enumerate(jobs, 1):
        label = NON_SPEECH.get(key)
        if key.startswith('aperture_ai/escape_02_sphere_anger-'):
            label = existing.get(key) or ('Anger Core — ' + key.rsplit('-', 1)[1])
        if label is None:
            if model is None:
                try:
                    from faster_whisper import WhisperModel
                except ImportError:
                    parser.error('Install faster-whisper in a Python virtual environment first.')
                model = WhisperModel(args.model, device='cpu', compute_type='int8', cpu_threads=min(8, os.cpu_count() or 4))
            try:
                segments, _ = model.transcribe(decode_audio(p), language='en', beam_size=5, condition_on_previous_text=False, vad_filter=False)
                parts = [s.text for s in segments if s.no_speech_prob < 0.75 and s.avg_logprob > -1.5]
                label = ' '.join(' '.join(parts).split()) if args.verbatim else shorten(' '.join(parts), args.words, args.chars)
            except Exception as e:
                failures += 1
                consecutive_failures += 1
                print(f'[{i}/{len(jobs)}] {key}: error: {e}', flush=True)
                if consecutive_failures >= 3:
                    print('Stopping after three consecutive errors; check the errors above.', file=sys.stderr)
                    return 1
                continue
        consecutive_failures = 0
        if not label:
            print(f'[{i}/{len(jobs)}] {key}: no reliable text; left unchanged', flush=True)
            continue
        lines = write_mapping(path, lines, {key: label})
        saved += 1
        print(f'[{i}/{len(jobs)}] {key}: {label}', flush=True)
    print(f'Saved {saved} transcribed/descriptive labels; {failures} errors. Review {path}, then restart the soundboard.')
    return int(failures > 0)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nStopped. Labels saved so far are retained; review the output before resuming; --all reprocesses existing labels.')
