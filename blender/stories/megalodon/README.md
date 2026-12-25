# Megalodon

A 12-second, silent, vertical short: a diver against the light, a close pass, and the charge.

- `profile_curves.py`: the shark's proportions, shared by the two scripts below
- `shark.py`: sculpts the shark as one continuous skin and saves `shark.npz`
- `film.py`: skin, water, light, movement and the three shots

```
pip install bpy numpy scipy scikit-image
python shark.py shark.npz
LOOK=skin python film.py shark.npz look 560 560 8 side,head,bite,under,front,all
python film.py shark.npz frames 576 1024 10 0:288:1
ffmpeg -framerate 24 -i frames/f%05d.jpg -vf "scale=1080:1920:flags=lanczos,format=yuv420p" -crf 17 Megalodon.mp4
```

Frames that already exist are skipped, so a stopped render carries on where it left off.
Set `THREADS=1` and run several copies on different frame ranges to use every core.
