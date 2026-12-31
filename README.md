# LoRaPrint

**A multi-device LoRa IQ dataset with benchmark splits for open-set RF fingerprinting under acquisition shift**

Version 1.0.0 · Data: [10.5281/zenodo.25842258](https://doi.org/10.5281/zenodo.25842258)

LoRaPrint contains 46,711 LoRa frames transmitted by 35 commercial boards of six models and recorded as raw IQ samples with one software-defined radio receiver, for radio-frequency fingerprint identification (RFFI). The frames form one reference acquisition set and five shifted sets, in line-of-sight and non-line-of-sight indoor conditions. The dataset includes benchmark splits for training, open-set threshold calibration and testing under acquisition shift.

This repository holds the documentation, the protocols, the metadata and the code. The HDF5 files are on Zenodo.

## Overview

| item | value |
|---|---|
| transmitters | 35 boards of 6 models (SX1276-based and STM32WL55), IDs 1–35 |
| LoRa settings | 915 MHz, SF7, 125 kHz, CR 4/5, 10-byte payload, 20 dBm |
| receiver | Ettus Research USRP B210, 1 MS/s complex baseband |
| signal processing | none: no filtering, resampling, CFO or phase compensation, or normalisation |
| benchmark files | 29,443 preambles of 8,192 complex samples, in 21 HDF5 files |
| full corpus | 46,711 receiver windows of 80,000 complex samples (80 ms), in `Frames/` |
| acquisition sets | `los_near_ref` (reference), `los_near`, `los_far`, `nlos_lab2`, `nlos_lab3`, `nlos_corridor` |

## Getting the data

1. Clone this repository.
2. Download the archives from [Zenodo](https://doi.org/10.5281/zenodo.25842258): `benchmark.zip` (about 2 GB) for the benchmark files, and the `frames_<set>.zip` archives (about 15 GB in total) only if you need the receiver windows.
3. Extract them into the repository root.
4. Check the files: `sha256sum -c SHA256SUMS` or `python code/verify_checksums.py`.

```text
LoRaPrint/
├── Train/          train_original.h5, train_augmented.h5
├── Calibration/    cal_known.h5, cal_unknown.h5
├── Test/           test_known.h5, test_unknown.h5, test_rogue.h5
│   └── channel_shift/   <set>_known.h5, <set>_unknown.h5, <set>_rogue.h5
├── Frames/         <set>.h5, one receiver window per frame
├── Metadata/       per-packet metadata (CSV)
├── Protocols/      benchmark_protocol.md, augmentation_protocol.md
└── code/           extract_preambles.py, verify_checksums.py, augmentation/
```

## Device roles

| role | devices | files |
|---|---|---|
| KNOWN (20) | 1, 3, 5, 7, 9, 10, 12, 14, 16, 17, 18, 19, 21, 25, 26, 30, 32, 33, 34, 35 | `train_*`, `cal_known`, `test_known`, `channel_shift/*_known` |
| UNKNOWN, test (5) | 8, 11, 23, 24, 31 | `test_unknown`, `channel_shift/*_unknown` |
| UNKNOWN, calibration (5) | 4, 6, 13, 15, 27 | `cal_unknown` |
| ROGUE (5) | 2, 20, 22, 28, 29 | `test_rogue`, `channel_shift/*_rogue` |

Training, calibration and the reference test files come from `los_near_ref`. The `channel_shift/` files come from the five other sets, and are used for testing only. Packets per device and the rules of use are given in [Protocols/benchmark_protocol.md](Protocols/benchmark_protocol.md).

`train_augmented.h5` contains the 8,000 preambles of `train_original.h5` and 12,000 synthetic ones ([Protocols/augmentation_protocol.md](Protocols/augmentation_protocol.md)). Use one file or the other, not both.

## Data format

Every HDF5 file holds `data` (float32, I samples then Q samples), `label` (physical device ID, 1–35) and, except in `train_augmented.h5`, `observation_id`, the key to `Metadata/`.

```python
import h5py

with h5py.File("Train/train_original.h5", "r") as f:
    x = f["data"][:]                      # (8000, 16384)
    y = f["label"][:, 0]
iq = x[:, :8192] + 1j * x[:, 8192:]       # complex preambles
```

Any preamble can be extracted from `Frames/` with `code/extract_preambles.py`, which checks it against its digest in `Metadata/observations.csv`.

The payload, the transmitted identifier, the sequence number and the position slot in `Metadata/` reveal the device identity. Do not use them as model inputs.

## License

The data, the metadata and the documentation are released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The code in `code/` is released under the MIT License.

## Citation

If this dataset or code contributes to your work, please cite:

```bibtex
@dataset{toe2026loraprint,
  author    = {Toe, Elisée and Steiger, Thomas and Ferrier, Laurent and Jaafar, Fehmi},
  title     = {{LoRaPrint}: A multi-device {LoRa} {IQ} dataset with benchmark splits for open-set {RF} fingerprinting under acquisition shift},
  year      = {2026},
  publisher = {Zenodo},
  version   = {1.0.0},
  doi       = {10.5281/zenodo.25842258}
}
```

The layout of the benchmark files follows the LoRa RFFI datasets of Shen et al. ([gxhen/LoRa_RFFI](https://github.com/gxhen/LoRa_RFFI)).
