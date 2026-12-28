import io
import os
import sys
import threading
from pathlib import Path

import usb.core
import usb.util
from PIL import Image, ImageDraw, ImageFont, ImageOps

WIDTH = int(os.getenv("PAPERPAL_WIDTH", "512"))
if WIDTH not in (360, 384, 420, 512, 576):
    raise ValueError("Unsupported PAPERPAL_WIDTH")
MAX_HEIGHT = 2400
LOCK = threading.RLock()
IDS = dict(idVendor=0x04B8, idProduct=0x0202)


def font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "DejaVuSansMono.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def render(text="", photo=None, size=30, align="center", dither=True):
    if not isinstance(text, str) or len(text) > 1200 or size not in (24, 30, 42):
        raise ValueError("Choose a text size and use up to 1,200 characters.")
    if align not in ("left", "center", "right"):
        raise ValueError("Unknown alignment")
    face = font(size)
    lines = []
    for paragraph in text.strip().expandtabs(2).split("\n") if text.strip() else []:
        while face.getlength(paragraph) > WIDTH - 32:
            end = 1
            while (
                end < len(paragraph)
                and face.getlength(paragraph[: end + 1]) <= WIDTH - 32
            ):
                end += 1
            end = (
                paragraph.rfind(" ", 1, end + 1)
                if " " in paragraph[1 : end + 1]
                else end
            )
            lines.append(paragraph[:end])
            paragraph = paragraph[end:].lstrip()
            if len(lines) > 80:
                raise ValueError("Shorten your note.")
        lines.append(paragraph)
    step = int(size * 1.4)
    y = 26 + step * len(lines)
    picture = None
    if photo:
        with Image.open(photo, formats=["PNG", "JPEG", "WEBP"]) as src:
            if src.width * src.height > 20000000:
                raise ValueError("Use an image under 20 megapixels.")
            rgba = ImageOps.exif_transpose(src).convert("RGBA")
            gray = Image.new("L", rgba.size, 255)
            gray.paste(rgba, mask=rgba.getchannel("A"))
            w = WIDTH - 32
            h = max(1, round(gray.height * w / gray.width))
            if h > 1300:
                w, h = max(1, round(w * 1300 / h)), 1300
            picture = gray.resize((w, h), Image.Resampling.LANCZOS).convert(
                "1", dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
            )
            if lines:
                y += 20
    height = y + (picture.height if picture else 0) + 26
    if height > MAX_HEIGHT:
        raise ValueError("This receipt is too long. Shorten your message.")
    if not lines and not picture:
        raise ValueError("Write a message or add a picture.")
    page = Image.new("1", (WIDTH, height), 1)
    pen = ImageDraw.Draw(page)
    x, anchor = {
        "left": (16, "lt"),
        "center": (WIDTH // 2, "mt"),
        "right": (WIDTH - 16, "rt"),
    }[align]
    for index, line in enumerate(lines):
        pen.text((x, 26 + index * step), line, font=face, anchor=anchor, fill=0)
    if picture:
        page.paste(picture, ((WIDTH - picture.width) // 2, y))
    return page


def png(page):
    data = io.BytesIO()
    page.save(data, "PNG")
    return data.getvalue()


def decode(data):
    with Image.open(io.BytesIO(data), formats=["PNG"]) as page:
        if page.mode != "1" or page.width > 576 or page.height > MAX_HEIGHT:
            raise ValueError("Invalid receipt")
        page.load()
        page.info.clear()
        return page.copy()


def commands(page):
    if page.width > WIDTH:
        page = page.resize((WIDTH, round(page.height * WIDTH / page.width)))
    yield b"\x1b@\x1ba\x01"
    for y in range(0, page.height, 128):
        strip = page.crop((0, y, page.width, min(y + 128, page.height)))
        row = (strip.width + 7) // 8
        black = Image.new("1", (row * 8, strip.height), 0)
        black.paste(ImageOps.invert(strip.convert("L")).convert("1"), (0, 0))
        yield (
            b"\x1dv0\x00"
            + row.to_bytes(2, "little")
            + strip.height.to_bytes(2, "little")
            + black.tobytes()
        )
    yield b"\n\n\x1dVB\x00"


def device():
    devices = list(usb.core.find(find_all=True, **IDS))
    if len(devices) != 1:
        raise ValueError("Connect one Epson TM-T88V by USB.")
    return devices[0]


def print_image(page):
    with LOCK:
        dev = device()
        detached = False
        try:
            if sys.platform.startswith("linux") and dev.is_kernel_driver_active(0):
                dev.detach_kernel_driver(0)
                detached = True
            cfg = dev.get_active_configuration()
            out = next((e for e in cfg[(0, 0)] if e.bEndpointAddress == 1), None)
            if out is None:
                raise ValueError("Missing Epson USB output.")
            for chunk in commands(page):
                if out.write(chunk, timeout=10000) != len(chunk):
                    raise IOError("Incomplete USB write. Check paper before retrying.")
        finally:
            usb.util.dispose_resources(dev)
            if detached:
                dev.attach_kernel_driver(0)
                usb.util.dispose_resources(dev)


class Printer:
    def preview(self, text="", image=None, **style):
        return render(text, image, **style)

    def print(self, text="", image=None, **style):
        print_image(self.preview(text, image, **style))

    def text(self, message, **style):
        self.print(message, **style)

    def image(self, path, **style):
        self.print(image=Path(path), **style)
