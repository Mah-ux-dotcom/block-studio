#!/bin/bash
set -e
MOD="$1"; VDIR="$2"; OUT="$3"
ID=$(basename "$MOD" .py)
RENV=/tmp/claude-0/s/602858269734/scratchpad/render-env/bin/python
W=/tmp/claude-0/s/602858269734/scratchpad/work
cd /home/user/block-studio/paper
$RENV "$ID.py" "$W/$ID.mp4" >/dev/null 2>&1
python3 "$W/make_ass.py" "$VDIR/caps.json" "$VDIR/caps.ass"
VD=$(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$W/$ID.mp4")
AD=$(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$VDIR/voice.wav")
M=$(python3 -c "print(max($VD,$AD)+0.3)")
PAD=$(python3 -c "print(max(0.0,$AD-$VD)+0.3)")
ffmpeg -v error -y -i "$W/$ID.mp4" -i "$VDIR/voice.wav" -filter_complex \
"[0:v]tpad=stop_mode=clone:stop_duration=${PAD},scale=720:-2:flags=lanczos,ass=${VDIR}/caps.ass[v];[1:a]apad=whole_dur=${M}[a]" \
-map "[v]" -map "[a]" -t "$M" -c:v libx264 -preset fast -crf 23 -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart "$OUT"
echo "done $OUT video=${VD}s voice=${AD}s"
