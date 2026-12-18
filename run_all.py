"""
run_all.py - rebuilds EVERYTHING from scratch (data, warehouse, analytics, dashboards, documents,
presentation) and packs Group09_LibraryDW.zip.

    python run_all.py              # keep the existing source data
    python run_all.py --new-data   # also regenerate the synthetic source files

Documents need Microsoft Word (Windows); the presentation needs Node.js (npm install in build_tools).
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT / "Group09_LibraryDW"
BT = ROOT / "build_tools"
EXCLUDE_PARTS = {"backups", "__pycache__"}
EXCLUDE_NAMES = {"backup.key", "restored_library_dw.db", "user_credentials.json"}


def run(args, cwd):
    print(">", " ".join(str(a) for a in args))
    subprocess.run(args, cwd=cwd, check=True)


def make_zip():
    out = ROOT / "Group09_LibraryDW.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(PKG.rglob("*")):
            rel = p.relative_to(ROOT)
            if p.is_dir() or EXCLUDE_PARTS & set(rel.parts) or p.name in EXCLUDE_NAMES:
                continue
            z.write(p, rel.as_posix())
    print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB")


def main():
    py = sys.executable
    if "--new-data" in sys.argv:
        run([py, "generate_source_data.py"], BT)
    run([py, "run_pipeline.py"], PKG)
    mb = PKG / "06_Dashboards" / "metabase"
    try:                                       # refresh Metabase + screenshots when Metabase is running
        import requests
        requests.get("http://localhost:3000/api/health", timeout=3).raise_for_status()
        run([py, "setup_metabase.py", "--refresh"], mb)
        run([py, "take_screenshots.py"], mb)
    except Exception as e:
        print("Metabase not running - keeping existing Metabase screenshots:", type(e).__name__)
    run([py, "make_diagrams.py"], BT)
    run([py, "build_docs_a.py"], BT)
    run([py, "build_docs_b.py"], BT)
    run([py, "export_deck_data.py"], BT)
    run(["node", "build_presentation.js"], BT)
    make_zip()


if __name__ == "__main__":
    if sys.argv[1:] == ["--zip-only"]:
        make_zip()
    else:
        main()
