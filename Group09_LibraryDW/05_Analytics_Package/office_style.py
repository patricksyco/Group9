"""Group 9 branding for every Excel workbook: RP Huye College logo, member line, Times New Roman."""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
LOGO = ASSETS / "rp_huye_logo.png"
EMBLEM = ASSETS / "rp_emblem.png"
FONT = "Times New Roman"
GROUP = "Group 9"
MEMBERS = [("HAKIZIMANA Daniel", "26RP00437"), ("MUHIZI SHYAKA Patrick", "26RP20491"),
           ("NIKUZWE Marie Mercie", "26RP00265")]
MEMBER_LINE = (f"{GROUP}: " + "  ·  ".join(f"{n} ({i})" for n, i in MEMBERS)
               + "  ·  Rwanda Polytechnic - Huye College")


def add_logo(ws, cell: str, scale: float = 0.3):
    """Insert the RP Huye College banner (921 x 125 px) at `cell`."""
    ws.insert_image(cell, str(LOGO), {"x_scale": scale, "y_scale": scale, "object_position": 3,
                                      "description": "Rwanda Polytechnic - Huye College logo"})


def apply_font(path: Path, font: str = FONT):
    """Post-process an .xlsx so that cells, the theme (and so every chart) use `font`."""
    path = Path(path)
    fd, name = tempfile.mkstemp(suffix=".xlsx")
    os.close(fd)
    tmp = Path(name)
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/styles.xml":
                t = data.decode("utf-8")
                t = re.sub(r'<name val="[^"]+"/>', f'<name val="{font}"/>', t)
                t = t.replace('<scheme val="minor"/>', "").replace('<scheme val="major"/>', "")
                data = t.encode("utf-8")
            elif item.filename.startswith("xl/theme/"):
                t = data.decode("utf-8")
                t = re.sub(r'(<a:(?:major|minor)Font><a:latin typeface=")[^"]+(")', rf"\g<1>{font}\g<2>", t)
                data = t.encode("utf-8")
            elif item.filename.startswith("xl/charts/"):
                t = data.decode("utf-8")
                t = re.sub(r'<a:latin typeface="[^"]+"', f'<a:latin typeface="{font}"', t)
                data = t.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(tmp, path)
