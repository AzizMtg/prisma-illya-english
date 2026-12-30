#!/bin/sh
# Build the English patch folder: build.sh <romfs from extract_rom.py> <out dir>
set -e
here=$(dirname "$0"); src=$1/scripts; out=$2/romfs/scripts
rm -rf "$2/romfs"
python "$here/story.py" build "$src" "$out" "$1/fonts/default.bcfnt"
python "$here/patch_engine.py" "$src" "$out"
python "$here/menus.py" build "$src" "$out"
python "$here/patch_code.py" "$1/../exefs/code.dec.bin" "$2/code.ips"
python "$here/images.py" "$1" "$2"
