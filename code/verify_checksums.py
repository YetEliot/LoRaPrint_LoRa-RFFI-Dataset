#!/usr/bin/env python3
"""Check the files of the dataset against SHA256SUMS (works on any OS).

Files listed in SHA256SUMS but absent (for example parts not downloaded from Zenodo) are reported
as missing, not as errors. Exit status 1 if any present file has a wrong digest.
Usage (from the dataset root): python code/verify_checksums.py [--root DIR]
"""
import argparse
import hashlib
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="Check files against SHA256SUMS")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    a = ap.parse_args()
    ok = bad = missing = 0
    for line in (a.root / "SHA256SUMS").read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split(maxsplit=1)
        p = a.root / name.lstrip("*")
        if not p.exists():
            missing += 1
            continue
        h = hashlib.sha256()
        with p.open("rb") as f:
            while b := f.read(1 << 24):
                h.update(b)
        if h.hexdigest() == digest:
            ok += 1
        else:
            bad += 1
            print("WRONG DIGEST:", name)
    print(f"verified: {ok}, wrong: {bad}, not present: {missing}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
