"""take_screenshots.py - PNG screenshots of the Metabase dashboards (headless Microsoft Edge).

Dashboards normally need a login, so this script (as the Metabase admin) switches public
links on for a moment, takes the screenshots, then deletes the links and switches public
sharing off again - nothing stays reachable without a login.
"""
import json
import subprocess
import tempfile
from pathlib import Path

import setup_metabase as mb

HERE = Path(__file__).resolve().parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
SIZES = {"executive": 1160, "department": 1520, "operational": 1500, "olap": 2400, "dept_computer": 1180}


def main():
    boards = {k: v["id"] for k, v in json.loads((HERE / "metabase_links.json").read_text())["dashboards"].items()
              if k in SIZES}
    mb.login()
    mb.api("PUT", "/setting/enable-public-sharing", json={"value": True})
    out = HERE / "screenshots"
    out.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory() as profile:
            for name, did in boards.items():
                uuid = mb.api("POST", f"/dashboard/{did}/public_link")["uuid"]
                png = out / f"metabase_{name}.png"
                subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
                                f"--window-size=1600,{SIZES[name]}", "--virtual-time-budget=30000",
                                f"--screenshot={png}", f"{mb.URL}/public/dashboard/{uuid}"], check=True, timeout=180,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print(png.name, png.stat().st_size)
    finally:
        mb.disable_public_links(boards.values())


if __name__ == "__main__":
    main()
