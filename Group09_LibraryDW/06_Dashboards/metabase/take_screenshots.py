"""take_screenshots.py - PNG screenshots of the Metabase dashboards (headless Microsoft Edge, public links)."""
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
SIZES = {"executive": 1160, "department": 1520, "operational": 1500, "olap": 2400}


def main():
    links = json.loads((HERE / "metabase_links.json").read_text())
    out = HERE / "screenshots"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        for name, l in links.items():
            png = out / f"metabase_{name}.png"
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
                            f"--window-size=1600,{SIZES[name]}", "--virtual-time-budget=30000",
                            f"--screenshot={png}", l["public_url"]], check=True, timeout=180,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(png.name, png.stat().st_size)


if __name__ == "__main__":
    main()
