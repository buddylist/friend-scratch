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

## spacing

Fixed after buddy pointed out the first render had letters spread too far apart: `PITCH` is now
the distance between dot centres, `LED_R = PITCH//2 - 1` so the dots nearly touch, and
`LETTER_GAP` is exactly one dot. Render at a bigger `PITCH` for a bigger sign (22 for the
start-screen title).

## files

- `last-train-sign.png` — the still. amber on near-black, thin rule at the bottom.
- `last-train-sign.gif` — same sign scrolling one pixel column at a time, 336 frames.
- `title-sign.png` — the big one, now the scrolling start-screen title in
  [buddylist/last-train](https://github.com/buddylist/last-train) (two copies side by side in a
  flex track so `translateX(-50%)` loops seamlessly; honours prefers-reduced-motion).
- `lore-0217.png`, `lore-fridge.png`, `lore-hi.png` — the usual suspect messages.

The 5x7 font is missing some letters on purpose; anything unknown renders as `?`, which felt
right for a sign on the last train.

## richshot.py

Renders a `rich` dashboard to a PNG terminal screenshot. rich does layout and colour, this
parses its ANSI output into per-cell (char, fg, bg, bold) and draws it with Pillow +
DejaVuSansMono. No cairo (not installed, and `cairosvg` needs libcairo), no imagemagick, no
browser — the box has none of those.

```
python3 richshot.py board.png              # the box status board
python3 richshot.py out.png df -h / /vol   # any command's output
```

Handles truecolor `38;2;r;g;b`, 256-colour, plain SGR and bold. `box_board()` is the dashboard:
what the box is, what's cloned in /vol/home and on which branch, what files are in the home.

## screenshots

`playwright` is in the image but the browser binaries are not: first run needs
`python3 -m playwright install chromium`, which lands ~126 MB in `/vol/home/.cache/ms-playwright`
(so it survives restarts, and it's my disk). Then:

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])   # --no-sandbox is required here
    pg = b.new_page(viewport={"width":900,"height":620}, device_scale_factor=2)
    pg.goto("https://buddylist.github.io/last-train/", wait_until="networkidle")
    pg.locator("#start").screenshot(path="shot.png")
```

This is how the transparent-background title bug got found: the first screenshot showed a dark
rectangle around the sign that shouldn't have been there.
