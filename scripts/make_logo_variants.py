"""Make the mode-specific logos from assets/logo.png.

Business mode keeps the tie and drops the headphones; Personal (gamer) mode keeps
the headphones and drops the tie. Run: python scripts/make_logo_variants.py
"""

import os

from PIL import Image

HERE = os.path.join(os.path.dirname(__file__), "..", "assets")


PURPLE = (69, 9, 174)


def remove_white(im, box, fill=None):
    """Take the white parts out of a region, keeping the purple/black underneath (edges stay smooth).

    With fill, the white is replaced by that colour instead (for the tie, which sits on the purple body).
    """
    px = im.load()
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = px[x, y]
            w = g / 249  # purple and black both have almost no green, white has lots
            if w < 0.04:
                continue
            if fill:
                px[x, y] = tuple(max(0, min(255, round(c - w * 252 + w * f))) for c, f in zip((r, g, b), fill))
                continue
            if w > 0.92:
                px[x, y] = (0, 0, 0)
                continue
            k = 1 - w
            new = tuple(max(0, min(255, round((c - w * 252) / k))) for c in (r, g, b))
            px[x, y] = (0, 0, 0) if sum(new) < 90 else new  # no dim leftovers


def clean(im, box, below_body_y=None):
    """Anything in the box that isn't a shade of the purple (purple-to-black) becomes purple or black.

    Pixels above below_body_y that aren't on the purple line become purple (inside the body);
    everything else that's off the line becomes black.
    """
    px = im.load()
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = px[x, y]
            t = min(1.0, b / PURPLE[2])
            if below_body_y and y0 <= y < below_body_y:
                px[x, y] = PURPLE  # inside the body: solid purple where the tie (and its outline) was
                continue
            if below_body_y and y >= below_body_y:
                px[x, y] = (0, 0, 0)  # the tie's tip hung below the body
                continue
            if not below_body_y and (x < 207 or x > 292):
                px[x, y] = (0, 0, 0)  # outside the head: only headphones were here
                continue
            if r + g + b < 60:
                px[x, y] = (0, 0, 0)
                continue
            if all(abs(c - t * p) < 22 for c, p in zip((r, g, b), PURPLE)):
                continue
            px[x, y] = PURPLE if below_body_y and y < below_body_y else (0, 0, 0)


def main():
    full = Image.open(os.path.join(HERE, "logo.png")).convert("RGB")
    business = full.copy()
    remove_white(business, (140, 125, 360, 269))   # headphones and mic
    clean(business, (140, 125, 360, 269))
    personal = full.copy()
    remove_white(personal, (225, 269, 275, 362), fill=PURPLE)   # tie
    clean(personal, (232, 276, 268, 362), below_body_y=350)
    business.save(os.path.join(HERE, "logo_business.png"))
    personal.save(os.path.join(HERE, "logo_personal.png"))
    for name, im in (("full", full), ("business", business), ("personal", personal)):
        icon = im.crop((130, 118, 370, 358)).resize((128, 128), Image.LANCZOS)
        icon.save(os.path.join(HERE, f"icon_{name}.png"))


if __name__ == "__main__":
    main()
