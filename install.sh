#!/usr/bin/env bash
# Prepare a local soundboard from an already extracted Portal installation.
set -euo pipefail
shopt -s nullglob nocaseglob
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
input=$PWD
output=''
whisper=0
apt_ok=1
usage() {
    cat <<'HELP'
Usage: install.sh [-i INPUT_DIR] [-o OUTPUT_DIR] [--whisper] [--no-apt]
  -i, --input DIR    Extracted game root (default: current directory)
  -o, --output DIR   Destination (default: INPUT_DIR/GLaDOS)
      --whisper      Also install faster-whisper in OUTPUT_DIR/.venv
      --no-apt       Check dependencies without installing system packages
  -h, --help        Show this help
Existing MP3s, scripts and labels are preserved. No game files are downloaded.
HELP
}
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
while (($#)); do
    case "$1" in
        -i|--input) (($# >= 2)) || fail "$1 requires a directory"; input=$2; shift 2;;
        -o|--output) (($# >= 2)) || fail "$1 requires a directory"; output=$2; shift 2;;
        --whisper) whisper=1; shift;;
        --no-apt) apt_ok=0; shift;;
        -h|--help) usage; exit 0;;
        *) fail "Unknown option: $1 (see --help)";;
    esac
done
[[ -d "$input" ]] || fail "Input directory not found: $input"
input=$(cd -- "$input" && pwd -P)
if [[ -d "$input/portal/sound" ]]; then sound=$input/portal/sound
elif [[ -d "$input/sound" ]]; then sound=$input/sound
else fail "Cannot find portal/sound or sound under $input. Extract the game audio first."
fi
sound=$(cd -- "$sound" && pwd -P)
voice=("$sound/vo/aperture_ai/"*.wav)
turrets=("$sound/npc/turret_floor/"*.wav)
music=("$sound/music/"*.mp3)
radio="$sound/ambient/music/looping_radio_mix.wav"
((${#voice[@]})) || fail "No WAV files in $sound/vo/aperture_ai"
((${#turrets[@]})) || fail "No WAV files in $sound/npc/turret_floor"
((${#music[@]})) || fail "No MP3 files in $sound/music"
[[ -f "$radio" ]] || fail "Radio WAV missing: $radio"
output=$(realpath -m -- "${output:-$input/GLaDOS}")
[[ "$output" != "$sound" && "$output" != "$sound/"* ]] || fail 'Output must not be inside the source sound directory.'
packages=()
command -v python3 >/dev/null || packages+=(python3)
command -v ffmpeg >/dev/null || packages+=(ffmpeg)
if ((whisper)) && ! dpkg-query -W -f='${Status}' python3-venv 2>/dev/null | grep -qx 'install ok installed'; then
    packages+=(python3-venv)
fi
if ((${#packages[@]})); then
    ((apt_ok)) || fail "Missing dependencies: ${packages[*]}"
    command -v apt-get >/dev/null || fail "Install these packages manually: ${packages[*]}"
    elevate=()
    if ((EUID != 0)); then command -v sudo >/dev/null || fail 'sudo not found; install dependencies as root first.'; elevate=(sudo); fi
    "${elevate[@]}" apt-get update
    "${elevate[@]}" apt-get install -y "${packages[@]}"
fi
mkdir -p -- "$output"/{aperture_ai,turret_floor,music}
# Never write through an existing output subdirectory symlink.
for category in aperture_ai turret_floor music; do
    [[ ! -L "$output/$category" ]] || fail "Output folder is a symlink: $output/$category"
done
converted=0; copied=0; skipped=0
scratch=''
trap '[[ -z "$scratch" ]] || rm -f -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
convert() {
    local src=$1 dir=$2 name dest
    name=${src##*/}; dest="$dir/${name%.*}.mp3"
    if [[ -e "$dest" || -L "$dest" ]]; then ((skipped+=1)); return; fi
    scratch=$(mktemp -- "$dir/.convert-XXXXXXXX.mp3")
    printf 'Converting %s\n' "$name"
    ffmpeg -nostdin -hide_banner -loglevel error -y -i "$src" -vn -c:a libmp3lame -b:a 320k "$scratch"
    mv -n -- "$scratch" "$dest"
    rm -f -- "$scratch"; scratch=''
    ((converted+=1))
}
copy_once() {
    local src=$1 dest=$2
    if [[ -e "$dest" || -L "$dest" ]]; then ((skipped+=1)); return; fi
    cp -n -- "$src" "$dest"
    ((copied+=1))
}
printf 'Input:  %s\nOutput: %s\n' "$input" "$output"
for f in "${voice[@]}"; do convert "$f" "$output/aperture_ai"; done
for f in "${turrets[@]}"; do convert "$f" "$output/turret_floor"; done
for f in "${music[@]}"; do copy_once "$f" "$output/music/${f##*/}"; done
convert "$radio" "$output/music"
for f in start-soundboard.py generate_labels.py labels.txt; do
    [[ "$repo/$f" == "$output/$f" ]] || copy_once "$repo/$f" "$output/$f"
done
if ((whisper)); then
    python3 -m venv "$output/.venv"
    "$output/.venv/bin/python" -m pip install -r "$repo/requirements-whisper.txt"
fi
printf '\nFinished: %s converted, %s copied, %s existing files skipped.\n' "$converted" "$copied" "$skipped"
printf 'Start: python3 %q\n' "$output/start-soundboard.py"
