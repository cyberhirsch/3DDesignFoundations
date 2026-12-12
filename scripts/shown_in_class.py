"""Replace teaching-only images in an exported Dek deck with a "Shown in class only" placeholder.

    python scripts/shown_in_class.py [--no-credits] <export.html> <out.html> <image> [<image> ...]

--no-credits leaves out the line that points to a credits page.

Each image is a file from the deck's Assets folder. The export embeds it as base64;
it is swapped for an SVG placeholder in the same aspect ratio, so the slide layout stays.
"""
import base64, re, struct, sys
from pathlib import Path

LINES_WIDE = ["This image is copyrighted, so the public slides leave it out.",
              "Its maker and source are on the credits page."]
LINES_NARROW = ["This image is copyrighted,", "so the public slides", "leave it out.",
                "Its maker and source are", "on the credits page."]


def image_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data):
            if data[i] != 0xFF:
                i += 1; continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9]); return w, h
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        if data[12:16] == b"VP8X":
            return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
    raise ValueError("unknown image format")


CREDITS = True


def placeholder(w, h):
    """An SVG of w x h units: dashed frame, crossed-out picture icon, title and note."""
    s = min(w, h * 16 / 9) / 1200          # scale relative to the 1200-wide original design
    narrow = w / h < 1.2
    lines = LINES_NARROW if narrow else LINES_WIDE
    if not CREDITS:
        lines = lines[:3] if narrow else lines[:1]
    fs = (min(w, h) / 675 * 26) if narrow else 26 * s
    fs = min(fs, 0.85 * min(w, 1.2 * h) / (0.62 * max(len(l) for l in lines)))  # fits even when a gallery crops the sides
    title = (min(w, h) / 675 * 56) if narrow else 60 * s
    icon = (min(w, h) / 675) if narrow else s
    block = 150 * icon + title * 1.4 + fs * 1.6 * len(lines)
    y0 = (h - block) / 2
    cx = w / 2
    m = max(8, 24 * min(w, h) / 675)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           f'aria-label="Shown in class only. This image is copyrighted, so the public slides leave it out.'
           + (' Its maker and source are on the credits page.' if CREDITS else '') + '">',
           f'<rect width="{w}" height="{h}" fill="#11171c"/>',
           f'<rect x="{m:.1f}" y="{m:.1f}" width="{w-2*m:.1f}" height="{h-2*m:.1f}" rx="{m*0.66:.1f}" fill="none" '
           f'stroke="#e6ecf2" stroke-opacity="0.25" stroke-width="{max(1.5, 3*icon):.1f}" stroke-dasharray="{14*icon:.1f} {12*icon:.1f}"/>',
           f'<g fill="none" stroke="#7fc7ff" stroke-width="5" stroke-linejoin="round" '
           f'transform="translate({cx:.1f} {y0 + 60*icon:.1f}) scale({icon:.3f})">'
           '<rect x="-70" y="-50" width="140" height="100" rx="10"/><circle cx="-28" cy="-12" r="13"/>'
           '<path d="M-70 38 L-18 -2 L14 24 L36 8 L70 34"/><line x1="-90" y1="70" x2="90" y2="-70" stroke="#ffb474"/></g>']
    y = y0 + 150 * icon + title
    out.append(f'<text x="{cx:.1f}" y="{y:.1f}" text-anchor="middle" font-family="Georgia, \'Times New Roman\', serif" '
               f'font-style="italic" font-size="{title:.1f}" fill="#e6ecf2">Shown in class only</text>')
    y += title * 0.4 + fs * 1.3
    for line in lines:
        out.append(f'<text x="{cx:.1f}" y="{y:.1f}" text-anchor="middle" font-family="Consolas, \'Courier New\', monospace" '
                   f'font-size="{fs:.1f}" fill="#b5c1cb">{line}</text>')
        y += fs * 1.6
    out.append("</svg>")
    return "".join(out)


def main(src, dst, images):
    h = Path(src).read_text(encoding="utf-8")
    for img in images:
        data = Path(img).read_bytes()
        w, hh = image_size(data)
        b = base64.b64encode(data).decode()
        pat = re.compile(r"data:image/[a-z+]+;(?:[^,;\"']*;)*base64," + re.escape(b))
        n = len(pat.findall(h))
        if n == 0:
            print(f"{Path(img).name}: not in the export, skipped")
            continue
        svg = "data:image/svg+xml;base64," + base64.b64encode(placeholder(w, hh).encode()).decode()
        h = pat.sub(lambda m: svg, h)
        print(f"{Path(img).name}: {w} x {hh} replaced ({n}x)")
    Path(dst).write_text(h, encoding="utf-8", newline="")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--no-credits":
        CREDITS = False
        args = args[1:]
    if len(args) < 3:
        raise SystemExit(__doc__)
    main(args[0], args[1], args[2:])
