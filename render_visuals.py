"""Render the cover and replay actual CLI output without external video tools."""

import os
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
INK, MINT, GOLD, WHITE = "#071525", "#78eed7", "#ffc57b", "#eff6ff"


def font(size, bold=False):
    names = (
        ["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"]
        if bold
        else ["DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc", "Courier New.ttf"]
    )
    for name in names:
        for directory in [
            Path("."),
            Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts",
            Path("/System/Library/Fonts/Supplemental"),
            Path("/usr/share/fonts/truetype/dejavu"),
        ]:
            try:
                return ImageFont.truetype(str(directory / name), size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def cover():
    img = Image.new("RGB", (1600, 900), INK)
    d = ImageDraw.Draw(img)
    for i in range(0, 1600, 50):
        d.line((i, 0, i, 900), "#11273c")
        d.line((0, i, 1600, i), "#11273c")
    d.text((93, 95), "[OPEN-SOURCE SECURITY SYSTEM]", MINT, font(29))
    d.text((85, 287), "Frame Ledger", WHITE, font(116, True))
    d.text((95, 463), "DOM sandbox permission review", MINT, font(44))
    for i, label in enumerate(["Python 3.12", "FastAPI", "Typer", "Docker"]):
        x = 95 + i * 222
        d.rounded_rectangle(
            (x, 709, x + 200, 771), 10, fill="#10293c", outline="#315565"
        )
        d.text((x + 100, 740), label, WHITE, font(24), anchor="mm")
    for i in range(4):
        x, y = 1020 + i * 66, 190 + i * 84
        color = GOLD if i == 3 else ["#285071", "#408a9c", MINT][i]
        d.rounded_rectangle((x, y, x + 277, y + 252), 14, INK, color, 5)
        d.line((x, y + 44, x + 277, y + 44), color, 4)
        for j in range(3):
            d.ellipse((x + 20 + j * 20, y + 18, x + 29 + j * 20, y + 27), color)
    img.save(ROOT / "cover_article.png")


def demo():
    args = ["cli.py", "scan", "--simulate"]
    output = subprocess.check_output(
        [sys.executable, *args],
        cwd=ROOT,
        text=True,
        env={**os.environ, "NO_COLOR": "1", "COLUMNS": "90"},
        stderr=subprocess.PIPE,
    )
    rows = output.strip().splitlines()
    command = "$ python " + " ".join(args)
    frames = []
    for step in range(18 + len(rows)):
        img = Image.new("RGB", (1120, 570), INK)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((32, 34, 1088, 534), 18, "#0f2135", outline="#375069")
        d.text((75, 72), "FRAME LEDGER    /    LOCAL REPLAY", MINT, font(23))
        d.line((74, 126, 1040, 126), "#375069", 2)
        d.text((75, 159), command[: 2 * step] + "_", WHITE, font(30))
        for i, row in enumerate(rows[: max(0, step - 17)]):
            d.text(
                (75, 233 + i * 52),
                row,
                GOLD if row.startswith("REVIEW") else MINT,
                font(28),
            )
        frames.append(img)
    frames[0].save(
        ROOT / "cli_demo.gif",
        save_all=True,
        append_images=frames[1:],
        duration=[85] * 17 + [290] * len(rows) + [3400],
        loop=0,
    )


if __name__ == "__main__":
    cover()
    demo()
