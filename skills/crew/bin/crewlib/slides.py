"""slides: turn carousel copy into ready-to-upload slide images and a PDF.

Input is plain text, one slide per block, blocks separated by a line with ---.
  # Big headline line
  Supporting line one
  Supporting line two

Writes slide-01.svg ... and slides.html. If Google Chrome or Chromium is
installed it also writes slides.pdf (LinkedIn document posts) and, with --png,
PNG files (Instagram carousels). Nothing is uploaded anywhere.
"""

import html
import os
import shutil
import subprocess

from . import common
from .data import profile_value

SIZES = {"portrait": (1080, 1350), "square": (1080, 1080)}
CHROME_PATHS = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "C:/Program Files/Google/Chrome/Application/chrome.exe",
                "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"]


def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    return next((p for p in CHROME_PATHS if os.path.exists(p)), None)


def wrap(text, max_chars):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
            cur = f"{cur} {w}".strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def parse(text):
    slides = []
    for block in [b.strip() for b in text.replace("\r", "").split("\n---") if b.strip()]:
        lines = [l.strip() for l in block.lstrip("-").strip().split("\n") if l.strip()]
        head = next((l[1:].strip() for l in lines if l.startswith("#")), lines[0] if lines else "")
        body = [l for l in lines if l.lstrip("#").strip() != head]
        slides.append((head.lstrip("#").strip(), body))
    return slides


def render_svg(i, total, head, body, size, color, font, handle, dark):
    w, h = size
    bg, ink, muted = ("#111318", "#f4f5f8", "#b7bccb") if dark else ("#fbfbfd", "#15161c", "#4a4f5e")
    pad = 100
    first, last = i == 1, i == total and total > 1
    head_size = (96 if len(head) < 34 else 78) if first else (76 if len(head) < 34 else 62)
    head_lines = wrap(head, int((w - pad * 2) / (head_size * 0.56)))
    body_size = 44 if first else 42
    body_lines = []
    for para in body:
        body_lines += wrap(para.lstrip("-* ").strip(), int((w - pad * 2) / (body_size * 0.53))) + [""]
    if body_lines:
        body_lines.pop()
    block = len(head_lines) * head_size * 1.12 + 56 + sum(body_size * 1.45 if l else body_size * 0.7 for l in body_lines)
    y = max(pad + 160, (h - block) / 2 + head_size * 0.8)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
             f'<rect width="{w}" height="{h}" fill="{bg}"/>',
             f'<circle cx="{w - 40}" cy="40" r="260" fill="{color}" opacity="0.10"/>',
             f'<rect x="{pad}" y="{pad}" width="84" height="10" rx="5" fill="{color}"/>',
             f'<g font-family="{html.escape(font)}">']
    if not first and not last:
        parts.append(f'<text x="{w - pad}" y="{pad + 130}" font-size="150" font-weight="800" fill="{color}" '
                     f'opacity="0.18" text-anchor="end">{i - 1:02d}</text>')
    for line in head_lines:
        parts.append(f'<text x="{pad}" y="{y:.0f}" font-size="{head_size}" font-weight="800" fill="{ink}" '
                     f'letter-spacing="-1">{html.escape(line)}</text>')
        y += head_size * 1.12
    y += 56
    for line in body_lines:
        if line:
            parts.append(f'<text x="{pad}" y="{y:.0f}" font-size="{body_size}" fill="{muted}">{html.escape(line)}</text>')
        y += body_size * 1.45 if line else body_size * 0.7
    if last:
        parts.append(f'<rect x="{pad}" y="{y + 10:.0f}" width="{w - pad * 2}" height="6" rx="3" fill="{color}" opacity="0.6"/>')
    parts.append(f'<text x="{pad}" y="{h - 80}" font-size="32" font-weight="700" fill="{color}">{html.escape(handle)}</text>')
    if total > 1:
        label = f"{i}/{total}" + ("   swipe \u2192" if first else "")
        parts.append(f'<text x="{w - pad}" y="{h - 80}" font-size="32" fill="{muted}" text-anchor="end">{label}</text>')
    parts.append("</g></svg>")
    overflow = y > h - 150
    return "\n".join(parts), overflow


def cmd_slides(args):
    slides = parse(common.read_input(args.file))
    if not slides:
        print("No slides found. Separate slides with a line containing ---")
        return 1
    size = SIZES[args.size]
    color = args.color or profile_value("brand_color", "#6d4aff")
    font = profile_value("brand_font") or "Inter, Helvetica, Arial, sans-serif"
    handle = args.handle or profile_value("handle_instagram") or profile_value("handle_linkedin") or ""
    out = args.out
    os.makedirs(out, exist_ok=True)
    files, warnings = [], []
    for i, (head, body) in enumerate(slides, 1):
        svg, overflow = render_svg(i, len(slides), head, body, size, color, font, handle, args.dark)
        name = f"slide-{i:02d}.svg"
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            fh.write(svg)
        files.append(name)
        if overflow:
            warnings.append(f"slide {i}: text runs past the safe area - cut words")
        if len(" ".join(body).split()) > 45:
            warnings.append(f"slide {i}: {len(' '.join(body).split())} words - aim for 30 or fewer")
    w, h = size
    page = ["<!doctype html><html><head><meta charset='utf-8'><style>",
            f"@page {{ size: {w}px {h}px; margin: 0 }} body {{ margin: 0 }}",
            f"img {{ display: block; width: {w}px; height: {h}px; page-break-after: always }}",
            "</style></head><body>"] + [f"<img src='{f}'>" for f in files] + ["</body></html>"]
    html_path = os.path.join(out, "slides.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(page))
    made = [f"{len(files)} SVG slides", "slides.html"]
    chrome = find_chrome()
    if chrome and not args.no_render:
        try:
            subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--print-to-pdf={os.path.abspath(os.path.join(out, 'slides.pdf'))}",
                            "file://" + os.path.abspath(html_path)], check=True, capture_output=True, timeout=90)
            made.append("slides.pdf")
            if args.png:
                for f in files:
                    png = os.path.abspath(os.path.join(out, f.replace(".svg", ".png")))
                    cmd = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                           f"--window-size={w},{h}", f"--screenshot={png}",
                           "file://" + os.path.abspath(os.path.join(out, f))]
                    for attempt in (1, 2):  # Chrome occasionally stalls on first launch
                        try:
                            subprocess.run(cmd, check=True, capture_output=True, timeout=60 * attempt)
                            break
                        except subprocess.TimeoutExpired:
                            if attempt == 2:
                                raise
                made.append(f"{len(files)} PNG slides")
        except (subprocess.SubprocessError, OSError) as exc:
            warnings.append(f"could not render with Chrome ({exc.__class__.__name__}); open slides.html and print to PDF")
    elif not chrome:
        warnings.append("Chrome not found: open slides.html in a browser and use Print > Save as PDF")
    print(f"SLIDES  {len(slides)} slides ({w}x{h}) -> {os.path.abspath(out)}")
    print("  made: " + ", ".join(made))
    for wmsg in warnings:
        print(f"  - {wmsg}")
    print("  LinkedIn: upload slides.pdf as a document post. Instagram: upload the PNGs as a carousel.")
    return 0
