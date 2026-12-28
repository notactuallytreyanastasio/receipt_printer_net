"""Draw a pocket-sized mountain range. Try changing the coordinates!"""

from random import Random

from PIL import Image, ImageDraw


def mountains():
    rng = Random(7)
    img = Image.new("1", (160, 86), 255)
    draw = ImageDraw.Draw(img)
    ink = 0
    draw.ellipse((93, 5, 123, 35), outline=ink, width=2)
    for y in range(8, 35, 3):
        dx = int((225 - (y - 20) ** 2) ** 0.5)
        draw.line((108 - dx, y, 108 + dx, y), ink)
    for x, y in [(8, 16), (51, 8), (124, 18)]:
        draw.polygon(
            [
                (x, y),
                (x + 6, y),
                (x + 6, y - 3),
                (x + 10, y - 3),
                (x + 10, y - 6),
                (x + 18, y - 6),
                (x + 18, y - 3),
                (x + 23, y - 3),
                (x + 23, y),
                (x + 28, y),
                (x + 28, y + 1),
                (x, y + 1),
            ],
            ink,
        )
    for x, y, w in [(23, 26, 36), (121, 27, 42), (91, 22, 43), (58, 13, 50)]:
        draw.polygon([(x - w, y + w), (x, y), (x + w, y + w)], ink)
        draw.polygon(
            [
                (x - w + 5, y + w - 2),
                (x, y + 3),
                (x + 11, y + 14),
                (x + 3, y + 10),
                (x + 6, y + 16),
                (x - 2, y + 11),
                (x - 8, y + 23),
                (x - 8, y + 17),
            ],
            255,
        )
        for i in range(35):
            a = rng.randint(12, w - 2)
            b = rng.randint(0, a - 1)
            draw.point((x + b, y + a), 255)
    draw.rectangle((0, 55, 159, 85), 255)
    for i in range(95):
        x, y = rng.randrange(160), rng.randrange(56, 86)
        draw.line((x, y, x + rng.randrange(1, 11), y), ink)
    for edge, sign in [(0, 1), (159, -1)]:
        for x in range(65, -1, -2):
            base = 85 - x // 2
            h = int((65 - x) * rng.random() * 0.72) + 6
            cx = edge + x * sign
            draw.line((cx, base - h, cx, 85), ink, width=2)
            for k in range(2, 7):
                y = base - h + k * h // 7
                r = k * h // 31
                draw.polygon([(cx, y - h // 4), (cx - r, y), (cx + r, y)], ink)
    return img.resize((480, 258), Image.Resampling.NEAREST)


if __name__ == "__main__":
    mountains().save("moon.png")
