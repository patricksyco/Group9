"""
backup_recovery.py - backup and recovery for the Library DW (SQLite prototype).

Backup types
    full          consistent online copy of the whole database (SQLite backup API),
                  gzip-compressed, AES-encrypted (Fernet), SHA-256 checksum in a manifest
    incremental   logical backup of the fact rows written by ETL batches AFTER the last
                  backup (any type) + the small dimension/control tables in full
    differential  same as incremental, but everything since the last FULL backup

Restore = last full + (latest differential | every incremental since that full), in order.

    python backup_recovery.py full
    python backup_recovery.py incremental
    python backup_recovery.py restore --target restored.db
    python backup_recovery.py test          # automated restore test (writes restore_test_results.txt)

The encryption key is read from LIBDW_BACKUP_KEY, or from backup.key next to this script
(created on first use).  In production the key lives in a key vault, never with the backups.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet

HERE = Path(__file__).resolve().parent
DB = HERE.parents[1] / "03_Database_Files" / "library_dw.db"
BACKUP_DIR = HERE / "backups"
MANIFEST = BACKUP_DIR / "manifest.json"
FACTS = ["fact_book_loan", "fact_digital_usage", "fact_room_booking"]


def key() -> bytes:
    k = os.environ.get("LIBDW_BACKUP_KEY")
    if k:
        return k.encode()
    kf = HERE / "backup.key"
    if not kf.exists():
        kf.write_bytes(Fernet.generate_key())
    return kf.read_bytes()


def manifest() -> list[dict]:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []


def save_manifest(m):
    BACKUP_DIR.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=2))


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def audit(action, detail, db=DB):
    c = sqlite3.connect(db)
    c.execute("INSERT INTO sec_audit_log VALUES ((SELECT COALESCE(MAX(audit_id),0)+1 FROM sec_audit_log),"
              "?, 'backup_service', 'admin', ?, 'library_dw', ?, NULL, 'ALLOWED')",
              (datetime.now().isoformat(sep=" ", timespec="seconds"), action, detail))
    c.commit()
    c.close()


def write_encrypted(name: str, raw: bytes) -> dict:
    BACKUP_DIR.mkdir(exist_ok=True)
    blob = Fernet(key()).encrypt(gzip.compress(raw, 6))
    path = BACKUP_DIR / name
    path.write_bytes(blob)
    return dict(file=name, bytes_raw=len(raw), bytes_stored=len(blob), sha256_raw=sha256(raw), sha256_file=sha256(blob))


def read_encrypted(entry: dict) -> bytes:
    blob = (BACKUP_DIR / entry["file"]).read_bytes()
    if sha256(blob) != entry["sha256_file"]:
        raise IOError(f"{entry['file']}: file checksum mismatch - backup corrupted")
    raw = gzip.decompress(Fernet(key()).decrypt(blob))
    if sha256(raw) != entry["sha256_raw"]:
        raise IOError(f"{entry['file']}: content checksum mismatch")
    return raw


def max_batch(conn) -> int:
    return conn.execute("SELECT COALESCE(MAX(batch_id),0) FROM etl_batch_log WHERE status='SUCCESS'").fetchone()[0]


# ------------------------------------------------------------------------- backups
def backup_full(db=DB) -> dict:
    t0 = time.time()
    src = sqlite3.connect(db)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "snap.db"
        dst = sqlite3.connect(tmp)
        src.backup(dst)                     # consistent snapshot while the DB stays online
        dst.close()
        raw = tmp.read_bytes()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    e = write_encrypted(f"full_{stamp}.db.gz.enc", raw)
    e.update(type="full", created=stamp, up_to_batch=max_batch(src), seconds=round(time.time() - t0, 2))
    src.close()
    m = manifest()
    m.append(e)
    save_manifest(m)
    audit("BACKUP", f"full backup {e['file']} up to batch {e['up_to_batch']}", db)
    return e


def backup_logical(kind: str, db=DB, since_batch: int | None = None) -> dict:
    """incremental / differential: fact rows of batches > since_batch, + all small tables."""
    m = manifest()
    if since_batch is None:
        fulls = [x for x in m if x["type"] == "full"]
        if not fulls:
            raise SystemExit("take a full backup first")
        since_batch = (m[-1] if kind == "incremental" else fulls[-1])["up_to_batch"]
    t0 = time.time()
    conn = sqlite3.connect(db)
    payload = {"since_batch": since_batch, "tables": {}}
    small = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND "
                                        "(name LIKE 'dim\\_%' ESCAPE '\\' OR name LIKE 'sec\\_%' ESCAPE '\\' "
                                        "OR name LIKE 'etl\\_%' ESCAPE '\\')")]
    for t in small + FACTS:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
        where = f" WHERE batch_id > {since_batch}" if t in FACTS else ""
        rows = conn.execute(f"SELECT * FROM {t}{where}").fetchall()
        payload["tables"][t] = {"columns": cols, "rows": rows, "replace_all": t not in FACTS}
    raw = json.dumps(payload, default=str).encode()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    e = write_encrypted(f"{kind}_{stamp}.json.gz.enc", raw)
    e.update(type=kind, created=stamp, since_batch=since_batch, up_to_batch=max_batch(conn),
             fact_rows={t: len(payload["tables"][t]["rows"]) for t in FACTS}, seconds=round(time.time() - t0, 2))
    conn.close()
    m.append(e)
    save_manifest(m)
    audit("BACKUP", f"{kind} backup {e['file']} batches {since_batch + 1}..{e['up_to_batch']}", db)
    return e


# ------------------------------------------------------------------------- restore
def apply_logical(conn, raw: bytes):
    p = json.loads(raw)
    conn.execute("PRAGMA foreign_keys = OFF")
    for t, d in p["tables"].items():
        if d["replace_all"]:
            conn.execute(f"DELETE FROM {t}")
        cols = d["columns"]
        conn.executemany(f"INSERT OR REPLACE INTO {t} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                         [tuple(r) for r in d["rows"]])
    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")


def restore(target: Path, chain: list[dict] | None = None) -> list[str]:
    m = manifest()
    if chain is None:
        fulls = [i for i, x in enumerate(m) if x["type"] == "full"]
        if not fulls:
            raise SystemExit("no full backup")
        start = fulls[-1]
        after = m[start + 1:]
        diffs = [x for x in after if x["type"] == "differential"]
        chain = [m[start]] + ([diffs[-1]] if diffs else [x for x in after if x["type"] == "incremental"])
    target.write_bytes(read_encrypted(chain[0]))
    conn = sqlite3.connect(target)
    for e in chain[1:]:
        apply_logical(conn, read_encrypted(e))
    problems = conn.execute("PRAGMA foreign_key_check").fetchall()
    ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()
    if problems or ok != "ok":
        raise IOError(f"restored DB failed checks: fk={problems[:3]} integrity={ok}")
    return [e["file"] for e in chain]


def fingerprint(db: Path) -> dict:
    """row count + content hash of every warehouse table (used to prove a restore is exact)."""
    c = sqlite3.connect(db)
    tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'stg\\_%' "
                                    "ESCAPE '\\' AND name NOT IN ('sec_audit_log') ORDER BY name")]
    out = {}
    for t in tabs:
        rows = c.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
        out[t] = (len(rows), sha256(repr(rows).encode())[:16])
    c.close()
    return out


# ------------------------------------------------------------------------- test
def restore_test() -> bool:
    """1) full backup + exact restore; 2) point-in-time chain: older full + incremental replay."""
    lines = ["RESTORE TEST - Library DW", "=" * 90, f"run at {datetime.now():%Y-%m-%d %H:%M:%S}", ""]
    live = fingerprint(DB)
    all_ok = True
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # --- Test 1: full backup -> simulated disk loss -> restore -> compare
        e = backup_full()
        lines.append(f"TEST 1  full backup {e['file']}: {e['bytes_raw']:,} bytes -> {e['bytes_stored']:,} stored "
                     f"(gzip + AES), {e['seconds']} s")
        t0 = time.time()
        restore(td / "t1.db", [e])
        rto = time.time() - t0
        fp = fingerprint(td / "t1.db")
        same = fp == live
        all_ok &= same
        lines.append(f"        restore time {rto:.2f} s; {len(fp)} tables compared (row counts + SHA-256 of content): "
                     f"{'IDENTICAL - PASS' if same else 'DIFFERENT - FAIL'}")
        # --- Test 2: older state + incremental replay
        # Build the state "as of batch 1" (what a full backup taken after batch 1 contains)
        old = td / "as_of_batch1.db"
        shutil.copy(DB, old)
        c = sqlite3.connect(old)
        last = max_batch(c)
        for t in FACTS:
            c.execute(f"DELETE FROM {t} WHERE batch_id > 1")
        c.commit()
        c.close()
        e_old = backup_full(old)
        e_old["up_to_batch"] = 1
        m = manifest()
        m[-1] = e_old
        save_manifest(m)
        e_inc = backup_logical("incremental", DB, since_batch=1)
        lines.append("")
        lines.append(f"TEST 2  point-in-time chain: full backup as of batch 1 + incremental {e_inc['file']} "
                     f"(batches 2..{last}: {e_inc['fact_rows']})")
        t0 = time.time()
        files = restore(td / "t2.db", [e_old, e_inc])
        rto2 = time.time() - t0
        fp2 = fingerprint(td / "t2.db")
        same2 = fp2 == live
        all_ok &= same2
        lines.append(f"        applied {files}")
        lines.append(f"        restore time {rto2:.2f} s; result vs live warehouse: "
                     f"{'IDENTICAL - PASS' if same2 else 'DIFFERENT - FAIL'}")
        if not same2:
            for t in live:
                if live[t] != fp2.get(t):
                    lines.append(f"          {t}: live {live[t]} restored {fp2.get(t)}")
        # --- Test 3: tampered backup is detected
        bad = BACKUP_DIR / e["file"]
        blob = bytearray(bad.read_bytes())
        blob[100] ^= 0xFF
        tampered = BACKUP_DIR / ("tampered_" + e["file"])
        tampered.write_bytes(bytes(blob))
        try:
            restore(td / "t3.db", [dict(e, file=tampered.name)])
            lines += ["", "TEST 3  tampered backup was NOT detected - FAIL"]
            all_ok = False
        except IOError as ex:
            lines += ["", f"TEST 3  corrupted backup file rejected before restore - PASS ({ex})"]
        tampered.unlink()
    lines += ["", "TABLE FINGERPRINTS (rows, content hash) of the live warehouse", "-" * 90]
    lines += [f"  {t:<28} {n:>7,} rows  {h}" for t, (n, h) in live.items()]
    lines += ["", f"OVERALL: {'PASS' if all_ok else 'FAIL'}"]
    (HERE / "restore_test_results.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    audit("RESTORE", f"restore test {'PASS' if all_ok else 'FAIL'}")
    print("\n".join(lines))
    return all_ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["full", "incremental", "differential", "restore", "test"])
    ap.add_argument("--target", type=Path, default=HERE / "restored_library_dw.db")
    a = ap.parse_args()
    if a.action == "full":
        print(backup_full())
    elif a.action in ("incremental", "differential"):
        print(backup_logical(a.action))
    elif a.action == "restore":
        print("restored from", restore(a.target), "->", a.target)
    else:
        raise SystemExit(0 if restore_test() else 1)


if __name__ == "__main__":
    main()
