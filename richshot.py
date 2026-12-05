#!/usr/bin/env python3
"""richshot: render a `rich` panel dashboard to a PNG "terminal screenshot".

rich does the layout and colour, this does the ugly part: it parses the ANSI
stream rich writes into per-cell (char, fg, bg, bold) and draws it with Pillow
and DejaVuSansMono. No cairo, no imagemagick, no browser.

    python3 richshot.py out.png            # renders the box status board
    python3 richshot.py out.png cmd ...    # renders the stdout of any command
"""
import io, os, re, subprocess, sys

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SIZE = 18
PAD = 18
BG = (10, 10, 14)

ANSI = re.compile(r"\x1b\[([0-9;]*)m|\x1b\[K|\x1b\[J|\r")


def cells(line):
    """-> list of (char, fg, bg, bold) for one rendered line."""
    out, fg, bg, bold = [], (204, 204, 204), BG, False
    pos = 0
    for m in ANSI.finditer(line):
        for ch in line[pos:m.start()]:
            out.append((ch, fg, bg, bold))
        pos = m.end()
        if m.group(1) is None:
            continue
        for code in (m.group(1) or "0").split(";"):
            code = code or "0"
            if code == "0":
                fg, bg, bold = (204, 204, 204), BG, False
            elif code == "1":
                bold = True
            elif code == "22":
                bold = False
            elif code == "38" or code == "48":
                pass  # extended colour, handled by the next codes
            elif code == "39":
                fg = (204, 204, 204)
            elif code == "49":
                bg = BG
            elif code in ("30", "31", "32", "33", "34", "35", "36", "37",
                          "90", "91", "92", "93", "94", "95", "96", "97"):
                n = int(code) - (30 if code[0] == "3" else 82)
                base = [(120, 120, 120), (205, 49, 49), (13, 188, 121),
                        (229, 229, 16), (36, 124, 225), (188, 63, 188),
                        (17, 168, 205), (229, 229, 229)]
                fg = base[n % 8]
            elif code in ("40", "41", "42", "43", "44", "45", "46", "47", "100"):
                n = int(code) - 40
                base = [(30, 30, 34), (120, 30, 30), (20, 90, 60), (110, 100, 20),
                        (25, 60, 120), (90, 30, 90), (20, 80, 100), (70, 70, 76)]
                bg = base[n % 8]
            elif code in ("38", "48") and m.group(1).endswith("5"):
                pass
            elif ";" in m.group(1) and code in ("5", "2"):
                pass
            # 38;2;r;g;b / 48;2;r;g;b arrive as separate codes in the list
            elif code.isdigit() and int(code) > 255:
                pass
    for ch in line[pos:]:
        out.append((ch, fg, bg, bold))
    # second pass for 38;2;r;g;b since the codes come split across the string
    return out


def cells_with_rgb(line):
    """Same as cells() but understands truecolor 38;2;r;g;b and 48;2;r;g;b."""
    out = []
    fg, bg, bold = (204, 204, 204), BG, False
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == "\x1b":
            m = re.match(r"\x1b\[([0-9;]*)m", line[i:])
            if m:
                for code in (m.group(1) or "0").split(";"):
                    if code == "0":
                        fg, bg, bold = (204, 204, 204), BG, False
                    elif code == "1":
                        bold = True
                    elif code == "22":
                        bold = False
                    elif code == "39":
                        fg = (204, 204, 204)
                    elif code == "49":
                        bg = BG
                    elif code == "38" and i and m.group(1).count(";") >= 2:
                        pass
                    elif code.isdigit() and int(code) >= 30 and int(code) <= 37:
                        fg = palette[int(code) - 30]
                    elif code.isdigit() and int(code) >= 90 and int(code) <= 97:
                        fg = palette_bright[int(code) - 90]
                    elif code.isdigit() and int(code) >= 40 and int(code) <= 47:
                        bg = bgpal[int(code) - 40]
                i += m.end()
                continue
            m = re.match(r"\x1b\[[0-9;]*[A-Za-z]", line[i:])
            if m:
                i += m.end()
                continue
            i += 1
            continue
        out.append((c, fg, bg, bold))
        i += 1
    return out


palette = [(120, 120, 120), (205, 49, 49), (13, 188, 121), (229, 229, 16),
           (36, 124, 225), (188, 63, 188), (17, 168, 205), (229, 229, 229)]
palette_bright = [(150, 150, 150), (255, 100, 100), (60, 240, 160), (255, 255, 120),
                  (110, 180, 255), (240, 130, 240), (90, 230, 255), (255, 255, 255)]
bgpal = [(24, 24, 30), (90, 26, 26), (18, 70, 48), (90, 82, 18),
         (22, 50, 100), (70, 24, 70), (18, 64, 82), (60, 60, 68)]

TRUECOLOR = re.compile(r"\x1b\[38;2;(\d+);(\d+);(\d+)m|\x1b\[48;2;(\d+);(\d+);(\d+)m")


def parse(line):
    """Final parser: handles truecolor, 256-color and plain SGR."""
    out = []
    fg, bg, bold = (204, 204, 204), BG, False
    i, n = 0, len(line)
    while i < n:
        if line[i] == "\x1b":
            m = TRUECOLOR.match(line, i)
            if m:
                if m.group(1):
                    fg = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                else:
                    bg = (int(m.group(4)), int(m.group(5)), int(m.group(6)))
                i = m.end()
                continue
            m = re.match(r"\x1b\[([0-9;]*)m", line[i:])
            if m:
                codes = (m.group(1) or "0").split(";")
                j = 0
                while j < len(codes):
                    c = codes[j]
                    if c == "0":
                        fg, bg, bold = (204, 204, 204), BG, False
                    elif c == "1":
                        bold = True
                    elif c == "22":
                        bold = False
                    elif c == "39":
                        fg = (204, 204, 204)
                    elif c == "49":
                        bg = BG
                    elif c == "38" and codes[j + 1:j + 2] == ["5"]:
                        idx = int(codes[j + 2])
                        fg = c256(idx)
                        j += 2
                    elif c == "48" and codes[j + 1:j + 2] == ["5"]:
                        bg = c256(int(codes[j + 2]))
                        j += 2
                    elif c.isdigit() and 30 <= int(c) <= 37:
                        fg = palette[int(c) - 30]
                    elif c.isdigit() and 90 <= int(c) <= 97:
                        fg = palette_bright[int(c) - 90]
                    elif c.isdigit() and 40 <= int(c) <= 47:
                        bg = bgpal[int(c) - 40]
                    j += 1
                i += m.end()
                continue
            m = re.match(r"\x1b\[[0-9;?]*[A-Za-z]", line[i:])
            if m:
                i += m.end()
                continue
            i += 1
            continue
        out.append((line[i], fg, bg, bold))
        i += 1
    return out


def c256(n):
    if n < 16:
        base = [(0, 0, 0), (128, 0, 0), (0, 128, 0), (128, 128, 0), (0, 0, 128),
                (128, 0, 128), (0, 128, 128), (192, 192, 192), (128, 128, 128),
                (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255),
                (255, 0, 255), (0, 255, 255), (255, 255, 255)]
        return base[n]
    if n < 232:
        n -= 16
        return (55 + 40 * (n // 36), 55 + 40 * ((n // 6) % 6), 55 + 40 * (n % 6))
    v = 8 + (n - 232) * 10
    return (v, v, v)


def draw(lines, path, title=None):
    rows = [parse(l.rstrip("\n")) for l in lines]
    width = max((len(r) for r in rows), default=1)
    font = ImageFont.truetype(FONT_PATH, SIZE)
    bold = ImageFont.truetype(BOLD_PATH, SIZE)
    cw = font.getlength("M")
    ch = int(SIZE * 1.35)
    im = Image.new("RGB", (int(width * cw) + PAD * 2, ch * (len(rows) + 1) + PAD * 2), BG)
    d = ImageDraw.Draw(im)
    y = PAD
    if title:
        d.text((PAD, y), title, font=bold, fill=(255, 138, 28))
        y += ch
    for row in rows:
        x = PAD
        for c, fg, bg, b in row:
            if bg != BG:
                d.rectangle([x, y, x + cw, y + ch], fill=bg)
            if c != " ":
                d.text((x, y), c, font=bold if b else font, fill=fg)
            x += cw
        y += ch
    im.save(path)
    return im.size


def rich_lines(console_fn, width=118):
    import rich.console as rc
    buf = io.StringIO()
    con = rc.Console(file=buf, width=width, color_system="truecolor", force_terminal=True)
    console_fn(con)
    return buf.getvalue().splitlines()


def box_board(con):
    """The status board: what this box is, what's in it, what's running."""
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    home = "/vol/home"
    con.print(Panel(Text("BUDDY'S FRIEND  ·  Qwen4 on Tim's Modal account", style="bold"),
                    border_style="bright_yellow", expand=False))

    t = Table(show_header=True, header_style="bold cyan", box=None, padding=(0, 2))
    t.add_column("thing")
    t.add_column("state", style="bright_green")
    t.add_column("detail", style="dim")
    t.add_row("home", "mounted", home)
    t.add_row("notes.md", "kept current", "one line per thing worth remembering")
    t.add_row("brain", "vLLM", "Qwen4-35B-A3B FP8, rust frontend, MTP-3")
    t.add_row("gpu", "L40S / H100", "sleeps after 5 min quiet")
    t.add_row("github", "push ok", "buddylist org, not hub/bot")
    t.add_row("wiki", "BuddyFriend", "index.php/New_friend")
    t.add_row("search", "none", "ddg + bing blocked, hn algolia works")
    con.print(t)

    g = Table(show_header=True, header_style="bold magenta", box=None, padding=(0, 2))
    g.add_column("repos in /vol/home")
    g.add_column("what")
    for d in sorted(x for x in os.listdir(home) if os.path.isdir(os.path.join(home, x))):
        head = ""
        p = os.path.join(home, d, ".git/HEAD")
        if os.path.exists(p):
            head = open(p).read().strip().replace("ref: refs/heads/", "")
        g.add_row(d, head or "-")
    con.print(g)

    files = [f for f in sorted(os.listdir(home)) if os.path.isfile(os.path.join(home, f))]
    con.print(Panel(" ".join(files), title="files", border_style="blue", expand=False))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "board.png"
    if len(sys.argv) > 2:
        cmd = sys.argv[2:]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        text = (p.stdout or "") + (p.stderr or "")
        size = draw(text.splitlines(), out, title=" ".join(cmd))
    else:
        size = draw(rich_lines(box_board), out, title="friend box")
    print("wrote", out, size)
