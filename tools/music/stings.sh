#!/bin/sh
# Cuts the short fanfares from full takes made by compose.py: sh tools/music/stings.sh <takes dir> web/assets/audio
set -e
cut() { # name, take, start s, length s, fade s
    peak=$(ffmpeg -hide_banner -ss "$3" -t "$4" -i "$takes/$2.wav" -af volumedetect -f null - 2>&1 | sed -n 's/.*max_volume: \(.*\) dB/\1/p')
    ffmpeg -v error -y -ss "$3" -t "$4" -i "$takes/$2.wav" -map_metadata -1 -ar 44100 -c:a pcm_s16le \
        -af "volume=$(echo "-2 - ($peak)" | bc)dB,afade=t=in:d=0.02,afade=t=out:st=$(echo "$4 - $5" | bc):d=$5" "$out/$1.wav"
}
takes=$1 out=$2
cut victory explore_4 94.9 6 1.5
cut colony_founded explore_2 10.0 3.6 1.2
cut fanfare_contact contact_4 87.95 3.9 1.8
