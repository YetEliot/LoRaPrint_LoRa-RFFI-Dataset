#!/usr/bin/env python3
"""Certified extraction of LoRa preambles from the receiver windows of Frames/.

For an observation with window w = Frames/<set>.h5:data[frames_row] and preamble start
t = preamble_start_in_window, the preamble is

    concat(w[t : t + 8192], w[80000 + t : 80000 + t + 8192])

(I samples, then Q samples, float32). There is no other transformation. Every extracted preamble
is checked against preamble_blake2b in Metadata/observations.csv (BLAKE2b, 32-byte digest, of the
float32 bytes); the extraction stops on any mismatch. The preambles of the benchmark files are
the same bytes.

Select the observations with one of:
  --split NAME        a partition of Metadata/splits.csv (e.g. val_known, test_shift_known)
  --full-shift        the full channel-shift population (full_shift = 1)
  --acquisition-set S every observation of one acquisition set (e.g. nlos_corridor)
  --ids FILE          a text file with one observation_id per line
  --all               the 46,711 observations
Optional filters: --role (KNOWN, UNKNOWN_test, UNKNOWN_cal, ROGUE); --acquisition-set (alone, it
selects the whole set; with another option, it restricts the selection).

Output: an HDF5 file (datasets data, label, observation_id, same layout as the benchmark files) or,
if the name ends in .npz, a NumPy archive with the same arrays.

Examples:
  python code/extract_preambles.py --split val_known --out val_known.h5
  python code/extract_preambles.py --full-shift --acquisition-set nlos_lab3 --role ROGUE --out r.npz
Requirements: Python 3.8+, numpy, h5py.
"""
import argparse
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

import h5py
import numpy as np

N_PRE, N_WIN = 8192, 80000


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dataset", type=Path, default=Path(__file__).resolve().parents[1],
                    help="root of the dataset (default: the folder that contains code/)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--split")
    g.add_argument("--full-shift", action="store_true")
    g.add_argument("--ids", type=Path)
    g.add_argument("--all", action="store_true")
    ap.add_argument("--acquisition-set")
    ap.add_argument("--role")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if not (a.split or a.full_shift or a.ids or a.all or a.acquisition_set):
        ap.error("select observations with --split, --full-shift, --ids, --all or --acquisition-set")
    if a.out.exists():
        sys.exit(f"{a.out} exists; refusing to overwrite")

    meta = a.dataset / "Metadata"
    obs = {r["observation_id"]: r for r in csv.DictReader((meta / "observations.csv").open())}
    spl = {r["observation_id"]: r for r in csv.DictReader((meta / "splits.csv").open())}
    if a.ids:
        ids = [l.strip() for l in a.ids.read_text().splitlines() if l.strip()]
        unknown = [i for i in ids if i not in obs]
        if unknown:
            sys.exit(f"unknown observation_id: {unknown[:5]}")
    else:
        ids = [i for i in obs if a.all or (a.split and spl[i]["split"] == a.split)
               or (a.full_shift and spl[i]["full_shift"] == "1")
               or (not a.split and not a.full_shift and not a.all and a.acquisition_set)]
    if a.acquisition_set:
        ids = [i for i in ids if obs[i]["acquisition_set"] == a.acquisition_set]
    if a.role:
        ids = [i for i in ids if spl[i]["role"] == a.role]
    if not ids:
        sys.exit("no observation selected")

    by_file = defaultdict(list)
    for k, i in enumerate(ids):
        by_file[obs[i]["frames_file"]].append(k)
    data = np.empty((len(ids), 2 * N_PRE), dtype=np.float32)
    for f, ks in by_file.items():
        with h5py.File(a.dataset / f, "r") as h:
            for k in ks:
                o = obs[ids[k]]
                w = h["data"][int(o["frames_row"])]
                t = int(o["preamble_start_in_window"])
                if h["observation_id"][int(o["frames_row"])].decode() != o["observation_id"]:
                    sys.exit(f"frames_row mismatch for {o['observation_id']}")
                p = np.concatenate([w[t:t + N_PRE], w[N_WIN + t:N_WIN + t + N_PRE]])
                if hashlib.blake2b(p.tobytes(), digest_size=32).hexdigest() != o["preamble_blake2b"]:
                    sys.exit(f"digest mismatch for {o['observation_id']}: extraction stopped")
                data[k] = p
    label = np.array([[int(obs[i]["physical_device_id"])] for i in ids], dtype=np.int32)
    oid = np.array([i.encode("ascii") for i in ids])
    if a.out.suffix == ".npz":
        np.savez(a.out, data=data, label=label, observation_id=oid)
    else:
        with h5py.File(a.out, "w") as h:
            h.create_dataset("data", data=data, chunks=(1, 2 * N_PRE), compression="gzip",
                             compression_opts=4, shuffle=True)
            h.create_dataset("label", data=label)
            h.create_dataset("observation_id", data=oid)
            h.attrs["layout"] = "data[i] = I[0:8192] then Q[0:8192], float32"
    print(f"{len(ids)} preambles extracted and verified -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
