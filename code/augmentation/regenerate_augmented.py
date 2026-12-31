#!/usr/bin/env python3
"""Regenerate the synthetic rows of Train/train_augmented.h5 and check them bit for bit.

For each synthetic row (device d, index k), the script:
  1. takes the parent order of device d from its ORIG rows (in file order) and checks that the
     parent is order[k mod 400], that the transformation is (AWGN, TDL, COMPOSITE)[k mod 3], and
     that the seed is the first 128 bits of SHA-256("aug-1.1|20261123|d|k");
  2. reads the parent's receiver window from Frames/los_near_ref.h5;
  3. applies channel_models.transform with numpy.random.Generator(PCG64(seed));
  4. compares the float32 output preamble with the stored row and with preamble_blake2b of
     Metadata/train_augmented.csv.
ORIG rows are compared with Train/train_original.h5.

Bit-for-bit identity is expected with NumPy 2.3.5 (the version used to build the file); other
NumPy versions may differ in the last bits of some floating-point operations.

Usage (from the dataset root):
  python code/augmentation/regenerate_augmented.py                 # all 12,000 synthetic rows
  python code/augmentation/regenerate_augmented.py --device 1      # one device (600 rows)
Requirements: Python 3.8+, numpy, h5py, pyyaml.
"""
import argparse
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

import h5py
import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import channel_models as cm  # noqa: E402

CFG = yaml.safe_load((HERE / "augmentation_config.yaml").read_text())
NP_, NW = 8192, 80000


def b2(a):
    return hashlib.blake2b(np.ascontiguousarray(a).tobytes(), digest_size=32).hexdigest()


def main():
    ap = argparse.ArgumentParser(description="Regenerate and check train_augmented.h5")
    ap.add_argument("--dataset", type=Path, default=HERE.parents[1])
    ap.add_argument("--device", type=int, help="check one device only")
    a = ap.parse_args()
    ds = a.dataset
    rows = list(csv.DictReader((ds / "Metadata/train_augmented.csv").open()))
    obs = {r["observation_id"]: r for r in csv.DictReader((ds / "Metadata/observations.csv").open())}
    tag = CFG["seed_tag"]

    order = defaultdict(list)                       # parent order = order of the device's ORIG rows
    for r in rows:
        if r["transform_code"] == "ORIG":
            order[int(r["physical_device_id"])].append(r["parent_observation_id"])

    with h5py.File(ds / "Train/train_original.h5", "r") as f:
        orig = {oid.decode(): i for i, oid in enumerate(f["observation_id"][:])}
    n_ok = n_bad = 0
    with h5py.File(ds / "Train/train_augmented.h5", "r") as h, h5py.File(ds / "Frames/los_near_ref.h5", "r") as fr, \
            h5py.File(ds / "Train/train_original.h5", "r") as to:
        for i, r in enumerate(rows):
            d = int(r["physical_device_id"])
            if a.device and d != a.device:
                continue
            stored = h["data"][i]
            if r["transform_code"] == "ORIG":
                good = np.array_equal(stored.view(np.uint32), to["data"][orig[r["sample_id"]]].view(np.uint32))
            else:
                k = int(r["sample_id"].split(":")[-1])
                seed = int.from_bytes(hashlib.sha256(f"{tag}|{d}|{k}".encode()).digest()[:16], "big")
                code = CFG["allocation"]["codes_cycle"][k % 3]
                o = obs[r["parent_observation_id"]]
                good = (r["parent_observation_id"] == order[d][k % 400] and r["transform_code"] == code
                        and int(r["simulation_seed"], 16) == seed)
                w = fr["data"][int(o["frames_row"])]
                t = int(o["preamble_start_in_window"])
                v = w[:NW].astype(np.float64) + 1j * w[NW:].astype(np.float64)
                y, _ = cm.transform(code, v, t, np.random.Generator(np.random.PCG64(seed)), CFG)
                out = np.concatenate([y[t:t + NP_].real, y[t:t + NP_].imag]).astype(np.float32)
                good = good and np.array_equal(out.view(np.uint32), stored.view(np.uint32))
            good = good and b2(stored) == r["preamble_blake2b"]
            n_ok += good
            n_bad += not good
            if not good and n_bad <= 10:
                print("mismatch:", r["sample_id"])
    print(f"rows checked: {n_ok + n_bad}, identical: {n_ok}, mismatches: {n_bad} (numpy {np.__version__})")
    return 0 if n_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
