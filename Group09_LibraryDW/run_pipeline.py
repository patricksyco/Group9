"""
run_pipeline.py - rebuilds and verifies the whole warehouse with one command.

    python run_pipeline.py

1. ETL full load "as of" 2026-10-31, then an incremental load (demonstrates both modes)
2. business queries -> 05_Analytics_Package/query_results.xlsx + charts
3. user passwords (hashes; plain passwords in the git-ignored user_credentials.json)
   + security tests -> 07_Security_Documentation/scripts/security_test_results.txt
4. backup + restore test -> 07_Security_Documentation/scripts/restore_test_results.txt
5. dashboards       -> 06_Dashboards/*.xlsx + *.jpg
6. sample_data.sql  -> 03_Database_Files/sample_data.sql
Requires Python 3.10+ with: pandas numpy openpyxl xlsxwriter matplotlib pillow cryptography
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    ("ETL full load (as of 2026-10-31)", "04_ETL_Files", ["etl_script.py", "--mode", "full", "--cutoff", "2026-10-31"]),
    ("ETL incremental load", "04_ETL_Files", ["etl_script.py", "--mode", "incremental"]),
    ("Business queries, forecast, charts", "05_Analytics_Package", ["run_analytics.py"]),
    ("User credentials", "07_Security_Documentation/scripts", ["manage_users.py", "init"]),
    ("Security tests", "07_Security_Documentation/scripts", ["security_demo.py"]),
    ("Backup + restore test", "07_Security_Documentation/scripts", ["backup_recovery.py", "test"]),
    ("Dashboards", "06_Dashboards", ["build_dashboards.py"]),
    ("sample_data.sql export", "03_Database_Files", ["export_sample_data.py"]),
]


def main():
    t0 = time.time()
    for title, folder, args in STEPS:
        print(f"\n=== {title}")
        t = time.time()
        r = subprocess.run([sys.executable, *args], cwd=HERE / folder, capture_output=True, text=True)
        tail = (r.stdout or "").strip().splitlines()[-3:]
        print("\n".join("   " + l for l in tail))
        if r.returncode != 0:
            print(r.stderr[-2000:])
            sys.exit(f"FAILED at step: {title}")
        print(f"   ok ({time.time() - t:.1f}s)")
    print(f"\nAll steps passed in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
