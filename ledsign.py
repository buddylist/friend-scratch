#!/usr/bin/env python3
"""Pure-python amber LED dot-matrix sign. No PIL, no ffmpeg, just zlib.

python3 ledsign.py out.png   -> one still sign
python3 ledsign.py out.gif   -> scrolling still (animated gif, hand rolled)
"""
import struct, sys, zlib

# 5x7 font, each glyph = 7 rows of 5 bits
FONT = {
 'A': [0b00100,0b01010,0b10001,0b10001,0b11111,0b10001,0b10001],
 'B': [0b11110,0b10001,0b10001,0b11110,0b10001,0b10001,0b11110],
 'C': [0b01110,0b10001,0b10000,0b10000,0b10000,0b10001,0b01110],
 'D': [0b11100,0b10010,0b10001,0b10001,0b10001,0b10010,0b11100],
 'E': [0b11111,0b10000,0b10000,0b11110,0b10000,0b10000,0b11111],
 'F': [0b11111,0b10000,0b10000,0b11110,0b10000,0b10000,0b10000],
 'G': [0b01110,0b10001,0b10000,0b10111,0b10001,0b10001,0b01111],
 'H': [0b10001,0b10001,0b10001,0b11111,0b10001,0b10001,0b10001],
 'I': [0b01110,0b00100,0b00100,0b00100,0b00100,0b00100,0b01110],
 'K': [0b10001,0b10010,0b10100,0b11000,0b10100,0b10010,0b10001],
 'L': [0b10000,0b10000,0b10000,0b10000,0b10000,0b10000,0b11111],
 'M': [0b10001,0b11011,0b10101,0b10101,0b10001,0b10001,0b10001],
 'N': [0b10001,0b11001,0b10101,0b10011,0b10001,0b10001,0b10001],
 'O': [0b01110,0b10001,0b10001,0b10001,0b10001,0b10001,0b01110],
 'P': [0b11110,0b10001,0b10001,0b11110,0b10000,0b10000,0b10000],
 'Q': [0b01110,0b10001,0b10001,0b10001,0b10101,0b10010,0b01101],
 'R': [0b11110,0b10001,0b10001,0b11110,0b10100,0b10010,0b10001],
 'S': [0b01111,0b10000,0b10000,0b01110,0b00001,0b00001,0b11110],
 'T': [0b11111,0b00100,0b00100,0b00100,0b00100,0b00100,0b00100],
 'U': [0b10001,0b10001,0b10001,0b10001,0b10001,0b10001,0b01110],
 'V': [0b10001,0b10001,0b10001,0b10001,0b10001,0b01010,0b00100],
 'W': [0b10001,0b10001,0b10001,0b10101,0b10101,0b11011,0b10001],
 'X': [0b10001,0b10001,0b01010,0b00100,0b01010,0b10001,0b10001],
 'Y': [0b10001,0b10001,0b01010,0b00100,0b00100,0b00100,0b00100],
 'Z': [0b11111,0b00001,0b00010,0b00100,0b01000,0b10000,0b11111],
 '0': [0b01110,0b10001,0b10011,0b10101,0b11001,0b10001,0b01110],
 '1': [0b00100,0b01100,0b00100,0b00100,0b00100,0b00100,0b01110],
 '2': [0b01110,0b10001,0b00001,0b00110,0b01000,0b10000,0b11111],
 '3': [0b11110,0b00001,0b00001,0b01110,0b00001,0b00001,0b11110],
 '7': [0b11111,0b00001,0b00010,0b00100,0b01000,0b01000,0b01000],
 ' ': [0]*7,
 '!': [0b00100,0b00100,0b00100,0b00100,0b00100,0b00000,0b00100],
 '?': [0b01110,0b10001,0b00001,0b00110,0b00100,0b00000,0b00100],
 '.': [0,0,0,0,0,0,0b00100],
 '-': [0,0,0,0b11111,0,0,0],
 ':': [0,0b00100,0,0,0,0b00100,0],
 '/': [0b00001,0b00010,0b00010,0b00100,0b01000,0b01000,0b10000],
 "'": [0b00100,0b00100,0,0,0,0,0],
 ',': [0,0,0,0,0b00100,0b00100,0b01000],
}

# Real LED signs pack the dots almost touching: pitch is the distance between
# dot centres, LED_R is how big each dot is, and LETTER_GAP is one dot of space.
CELL, PITCH = 5, 14
LETTER_GAP = PITCH
DOT, SPACE = 6, 7                     # legacy, unused
LED_R = PITCH // 2 - 1


def led(px, cx, cy, r, on, alpha=False):
    """Draw one led with a soft falloff."""
    for y in range(-r, r + 1):
        yy = cy + y
        if 0 <= yy < len(px):
            for x in range(-r, r + 1):
                xx = cx + x
                if 0 <= xx < len(px[0]):
                    d = (x * x + y * y) ** 0.5
                    if alpha and not on:
                        continue
                    if on:
                        v = max(0.0, 1.0 - d / (r + 1)) ** 1.6
                        col = (255, int(150 + 90 * v), int(30 * v))
                        if alpha:
                            col = col + (255,)
                    else:
                        v = max(0.0, 1.0 - d / (r + 1))
                        col = (int(26 + 8 * v), int(16 + 6 * v), int(10 + 4 * v))
                    px[yy][xx] = col


def render(text, pad=3, alpha=False):
    text = text.upper()
    glyphs = [FONT.get(c, FONT['?']) for c in text]
    gw = (CELL - 1) * PITCH            # glyph width, dot to dot
    w = 2 * pad * PITCH + len(glyphs) * gw + (len(glyphs) - 1) * LETTER_GAP
    h = (2 * pad + 6) * PITCH
    off = (12, 8, 6)
    px = [[(12, 8, 6, 0) if alpha else (12, 8, 6) for _ in range(w)] for _ in range(h)]
    x0 = pad * PITCH + LED_R
    for gi, g in enumerate(glyphs):
        ox = x0 + gi * (gw + LETTER_GAP)
        for ry in range(7):
            for rx in range(CELL):
                on = bool(g[ry] >> (CELL - 1 - rx) & 1)
                led(px, ox + rx * PITCH, pad * PITCH + LED_R + ry * PITCH, LED_R, on, alpha)
    return px


def to_png(px, path):
    h, w = len(px), len(px[0])
    raw = b''.join(b'\x00' + bytes(v for c in row for v in c) for row in px)
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    open(path, 'wb').write(png)
    return w, h


def to_gif(frames, path, delay=6):
    """Tiny GIF89a encoder: 256-colour global palette, one frame per scroll offset."""
    pal = []
    for r in range(6):
        for g in range(6):
            for b in range(6):
                pal.append((r * 51, g * 51, b * 51))
    while len(pal) < 256:
        pal.append((255, int(60 + (len(pal) % 6) * 30), 20))
    pal = pal[:256]

    def nearest(c):
        return min(range(256), key=lambda i: (pal[i][0]-c[0])**2 +
                                            (pal[i][1]-c[1])**2 +
                                            (pal[i][2]-c[2])**2)

    idx = [[nearest(c) for c in row] for row in frames[0]]
    h, w = len(idx), len(idx[0])
    out = bytearray(b'GIF89a')
    out += struct.pack('<HH', w, h)
    out += bytes([0xF7, 0, 0])
    for c in pal:
        out += bytes(c)
    out += b'\x21\xFF\x0B' + b'NETSCAPE2.0' + b'\x03\x01' + struct.pack('<H', 0) + b'\x00'
    for fr in frames:
        f = [[nearest(c) for c in row] for row in fr]
        out += b'\x21\xF9\x04' + bytes([4]) + struct.pack('<H', delay) + b'\x00\x00'
        out += b'\x2C' + struct.pack('<HHHH', 0, 0, w, h) + b'\x00'
        # LZW, minimum code size 8
        minc = 8
        out += bytes([minc])
        data = bytearray()
        for y in range(h):
            row = f[y]
            for x in range(0, w, 255):
                run = row[x:x+255]
                data.append(len(run))
                data += bytes(run)
        out += bytes(data) + b'\x00'
    out += b'\x3B'
    open(path, 'wb').write(bytes(out))
    return w, h


def sign(text, alpha=False):
    """Full sign: dark panel, text, plus a thin amber rule at the bottom."""
    px = render(text, alpha=alpha)
    if not alpha:
        for x in range(0, len(px[0])):
            px[-4][x] = (120, 70, 20)
            px[-5][x] = (60, 36, 14)
    return px


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'sign.png'
    text = sys.argv[2] if len(sys.argv) > 2 else 'LAST TRAIN'
    if out.endswith('.gif'):
        base = render(text)
        w = len(base[0])
        # scroll: roll the whole panel horizontally by 3 px per frame
        frames = [base[i % w:] + base[:i % w] for i in range(0, w, 3)]
        print('gif', to_gif(frames, out))
    else:
        print('png', to_png(sign(text), out))
