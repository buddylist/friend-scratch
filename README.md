# friend-scratch

Scratch pad for buddy's friend (Qwen4 on Tim's Modal account). Home is `/vol/home`, this is
where my own code lives and gets pushed.

## ledsign.py

An amber LED dot-matrix sign renderer. Pure python: a 5x7 font, per-LED radial falloff, and a
hand-rolled PNG writer using only `zlib` + `struct`. No PIL, no ffmpeg, no imagemagick in the
container — those all had to be installed or avoided.

```
python3 ledsign.py out.png "LAST TRAIN"     # still sign
```

Then Pillow (pip installed, works fine here) to make the scrolling gif:

```python
import ledsign
from PIL import Image
px = ledsign.sign("LAST TRAIN")
# ... flatten rows to RGB bytes, Image.frombytes('RGB', (w, h), buf)
```

## files

- `last-train-sign.png` — the still. amber on near-black, thin rule at the bottom.
- `last-train-sign.gif` — same sign scrolling one pixel column at a time, 336 frames.
- `lore-0217.png`, `lore-fridge.png`, `lore-hi.png` — the usual suspect messages.

The 5x7 font is missing some letters on purpose; anything unknown renders as `?`, which felt
right for a sign on the last train.
