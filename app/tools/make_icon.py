"""Generate the app icon: an original, generic handheld-console mark.

Dark console body with detachable side controllers (blue accent on
the left, red accent on the right) and a circular update arrow on
the screen.  No Nintendo logo or trademark artwork is used; the
shapes are drawn from scratch with PIL primitives.

Usage:
    python app/tools/make_icon.py

Outputs (next to this script's parent, i.e. app/):
    icon.ico            multi-size ICO (16/32/48/64/128/256)
    icon.png            512x512 PNG
    icons/icon-<n>.png  individual PNG sizes

Requires Pillow (build-time only; not needed to run the app).
"""

from __future__ import annotations

import io
import math
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

APP_DIR = Path(__file__).resolve().parent.parent
SIZES = (16, 32, 48, 64, 128, 256)
SS = 1024  # supersampled master canvas

BODY = (27, 30, 38, 255)        # charcoal console body
BODY_EDGE = (52, 58, 72, 255)
BLUE = (47, 143, 232, 255)      # left controller accent
RED = (232, 72, 72, 255)        # right controller accent
STICK = (12, 13, 17, 255)
STICK_RING = (90, 98, 115, 255)
BUTTON = (200, 208, 220, 255)
WHITE = (255, 255, 255, 255)


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


def _screen_gradient(w, h):
    """Diagonal teal -> blue gradient for the screen."""
    top = (18, 184, 196)
    bottom = (32, 84, 214)
    grad = Image.new("RGB", (w, h))
    px = grad.load()
    for y in range(h):
        for x in range(0, w, 4):
            c = _lerp(top, bottom, (x / w * 0.45 + y / h * 0.55))
            for dx in range(4):
                if x + dx < w:
                    px[x + dx, y] = c[:3]
    return grad.convert("RGBA")


def draw_master() -> Image.Image:
    img = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))

    # Soft drop shadow under the console.
    shadow = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([96, 330, 928, 760], radius=110,
                         fill=(0, 0, 0, 110))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(28)))

    d = ImageDraw.Draw(img)

    # Side controllers (drawn first, body overlaps their inner edge).
    # Left controller: rounded outer side, blue inner rail.
    d.rounded_rectangle([88, 296, 300, 728], radius=104, fill=BODY,
                        outline=BODY_EDGE, width=6)
    d.rectangle([252, 296, 300, 728], fill=BLUE)
    # Right controller: red inner rail.
    d.rounded_rectangle([724, 296, 936, 728], radius=104, fill=BODY,
                        outline=BODY_EDGE, width=6)
    d.rectangle([724, 296, 772, 728], fill=RED)

    # Center body / screen bezel.
    d.rounded_rectangle([268, 272, 756, 752], radius=64, fill=BODY,
                        outline=BODY_EDGE, width=6)

    # Screen with gradient, clipped to a rounded rect.
    scr = [308, 316, 716, 708]
    mask = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle(scr, radius=36, fill=255)
    grad = _screen_gradient(scr[2] - scr[0], scr[3] - scr[1])
    layer = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    layer.paste(grad, (scr[0], scr[1]))
    img.paste(layer, (0, 0), mask)
    d = ImageDraw.Draw(img)

    # Screen gloss (subtle diagonal highlight).
    gloss = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    gd.polygon([(340, 708), (520, 316), (640, 316), (460, 708)],
               fill=(255, 255, 255, 34))
    img.paste(gloss, (0, 0), Image.composite(
        mask, Image.new("L", (SS, SS), 0), gloss.split()[3]))
    d = ImageDraw.Draw(img)

    # Circular update arrow on the screen (white, bold for small sizes).
    cx, cy, r = 512, 512, 118
    d.arc([cx - r, cy - r, cx + r, cy + r], start=-38, end=292,
          fill=WHITE, width=44)
    # Arrowhead at the arc's open end (top right, pointing clockwise).
    ang = math.radians(-38)
    ax, ay = cx + r * math.cos(ang), cy + r * math.sin(ang)
    d.polygon([(ax + 58, ay - 6), (ax - 34, ay - 62), (ax - 40, ay + 52)],
              fill=WHITE)
    # Center dot.
    d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=WHITE)

    # Left stick + D-pad dots.
    d.ellipse([140, 372, 232, 464], fill=STICK, outline=STICK_RING,
              width=8)
    d.ellipse([168, 400, 204, 436], fill=(38, 42, 52, 255))
    for dx, dy in ((0, -34), (0, 34), (-34, 0), (34, 0)):
        x, y = 186 + dx, 576 + dy
        d.ellipse([x - 17, y - 17, x + 17, y + 17], fill=BUTTON)

    # Right buttons (diamond) + stick.
    for dx, dy in ((0, -38), (0, 38), (-38, 0), (38, 0)):
        x, y = 838 + dx, 448 + dy
        d.ellipse([x - 19, y - 19, x + 19, y + 19], fill=BUTTON)
    d.ellipse([792, 560, 884, 652], fill=STICK, outline=STICK_RING,
              width=8)
    d.ellipse([820, 588, 856, 624], fill=(38, 42, 52, 255))

    return img


def _dib_entry(img: Image.Image) -> bytes:
    """One ICO BMP entry: BITMAPINFOHEADER + BGRA + AND mask."""
    w, h = img.size
    header = struct.pack(
        "<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0,
        w * h * 4, 0, 0, 0, 0)
    rgba = img.convert("RGBA")
    bgra = bytearray()
    px = rgba.load()
    for y in range(h - 1, -1, -1):  # bottom-up
        for x in range(w):
            r, g, b, a = px[x, y]
            bgra += bytes((b, g, r, a))
    mask_row = ((w + 31) // 32) * 4  # 1bpp, DWORD-aligned
    mask = bytes(mask_row * h)  # all zero: use alpha channel
    return header + bytes(bgra) + mask


def write_ico(path: Path, images: dict) -> None:
    entries = []
    for size in SIZES:
        if size == 256:
            buf = io.BytesIO()
            images[size].save(buf, format="PNG")
            data = buf.getvalue()
        else:
            data = _dib_entry(images[size])
        entries.append((size, data))
    offset = 6 + 16 * len(entries)
    out = bytearray(struct.pack("<HHH", 0, 1, len(entries)))
    for size, data in entries:
        out += struct.pack(
            "<BBBBHHII", size % 256, size % 256, 0, 0,
            1, 32, len(data), offset)
        offset += len(data)
    for _size, data in entries:
        out += data
    path.write_bytes(bytes(out))


def main() -> None:
    master = draw_master()
    icons_dir = APP_DIR / "icons"
    icons_dir.mkdir(exist_ok=True)

    images = {}
    for size in SIZES:
        im = master.resize((size, size), Image.LANCZOS)
        images[size] = im
        im.save(icons_dir / f"icon-{size}.png")

    master.resize((512, 512), Image.LANCZOS).save(APP_DIR / "icon.png")

    # Multi-size ICO, classic layout: BMP/DIB entries for
    # 16..128 and a PNG entry only for 256.  Pillow's default
    # (PNG-compressed entries at every size) is valid Vista+,
    # but some PyInstaller winresource / Explorer paths handle
    # the classic layout more reliably, and a silently ignored
    # exe icon is exactly the failure we are avoiding.
    write_ico(APP_DIR / "icon.ico", images)
    print(f"wrote {APP_DIR / 'icon.ico'} "
          f"({(APP_DIR / 'icon.ico').stat().st_size} bytes), "
          f"{APP_DIR / 'icon.png'}, icons/ {SIZES}")


if __name__ == "__main__":
    main()
