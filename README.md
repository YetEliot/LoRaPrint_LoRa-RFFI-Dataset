# LoRaPrint

**A multi-device LoRa IQ dataset with benchmark splits for open-set RF fingerprinting under acquisition shift**

Version 1.0.0 · DOI: 10.5281/zenodo.25842258

LoRaPrint contains LoRa transmissions from 35 commercial transmitters, recorded with a software-defined radio receiver, for radio-frequency fingerprint identification (RFFI). It provides:

- **46,711 received LoRa frames.** Each frame is released as an 80 ms receiver window, and its preamble can be extracted exactly. The frames come from six acquisition sets: line-of-sight and non-line-of-sight, in three laboratories and a corridor of one floor.
- **A reference benchmark partition**, ready to use as HDF5 files of preambles for:
  - training;
  - open-set threshold calibration;
  - test on known devices, devices absent from training, and unauthorised (rogue) transmitters;
  - test of all three under a change of channel.
- **An optional augmented training file**, with synthetic noise and multipath transformations of the training preambles, documented row by row.
- **Per-packet metadata**: device identity, acquisition conditions, decoded payload and uncalibrated receiver measurements.

The partition does not impose a model or an experimental design. Users choose their own validation split, enrolment strategy and evaluation design.

## At a glance

| item | value |
|---|---|
| transmitters | 35 boards of 6 models (SX1276-based and STM32WL55) |
| frames | 46,711, one LoRa frame per row, all decoded with a valid CRC |
| acquisition sets | 6 (one reference set and five channel-shift sets) |
| LoRa settings | 915 MHz, SF7, 125 kHz, CR 4/5, explicit header, CRC, 10-byte payload, 8 preamble symbols, 20 dBm |
| receiver | Ettus Research USRP B210, 1 MS/s complex baseband, gain 45 dB, 30 dB attenuator |
| preamble | 8,192 complex samples (8.192 ms), cut directly from the receiver window |
| signal processing | none: samples are stored as delivered by the receiver driver (UHD), with no software filtering, resampling, CFO or phase compensation, or amplitude normalisation |
| benchmark files | 29,443 distinct measured preambles in 21 files, plus `train_augmented.h5` (the 8,000 training preambles and 12,000 synthetic preambles) |
| size | about 17 GB (HDF5, gzip) |

## Getting the data

The dataset has two parts:

| where | content |
|---|---|
| GitHub (this repository) | documentation, `Protocols/`, `code/`, licence, citation, and a copy of `Metadata/` and `SHA256SUMS` |
| Zenodo, DOI 10.5281/zenodo.25842258 | the data: `LoRaPrint-1.0.0_metadata.zip` (`Metadata/`, `SHA256SUMS`), `LoRaPrint-1.0.0_benchmark.zip` (`Train/`, `Calibration/`, `Test/`, about 2 GB) and one `LoRaPrint-1.0.0_frames_<set>.zip` per acquisition set (`Frames/`, about 15 GB in total) |

The metadata and `SHA256SUMS` of this repository are identical to those of the Zenodo record, which is the reference version.

1. Clone or download this repository.
2. Download the archives from Zenodo. The `frames` archives are needed only for the receiver windows, for packets outside the benchmark files (such as `val_known`), or for regenerating the augmented file.
3. Extract them into the repository root, so that `Train/`, `Calibration/`, `Test/` and `Frames/` sit next to `Metadata/`.
4. Check the files with `sha256sum -c SHA256SUMS`, or with `python code/verify_checksums.py` (any OS). The script checks the files that are present and reports the missing ones.

## Folder structure

```text
LoRaPrint/
├── README.md
├── LICENSE
├── CITATION.cff
├── CHANGELOG.md
├── SHA256SUMS                    SHA-256 of every HDF5 file and metadata table
├── Train/
│   ├── train_original.h5         20 KNOWN devices × 400 preambles
│   └── train_augmented.h5        20 KNOWN devices × 1,000 (the 400 of train_original.h5 + 600 synthetic)
├── Calibration/
│   ├── cal_known.h5              20 KNOWN devices × 60
│   └── cal_unknown.h5            5 UNKNOWN calibration devices × 380
├── Test/
│   ├── test_known.h5             20 KNOWN devices × 80
│   ├── test_unknown.h5           5 UNKNOWN test devices × 380
│   ├── test_rogue.h5             5 ROGUE devices × 300
│   └── channel_shift/
│       └── <set>_known.h5, <set>_unknown.h5, <set>_rogue.h5
│                                 <set> ∈ {los_near, los_far, nlos_lab2, nlos_lab3, nlos_corridor}
├── Frames/                       full corpus: one 80 ms receiver window per frame
│   └── los_near_ref.h5, los_near.h5, los_far.h5, nlos_lab2.h5, nlos_lab3.h5, nlos_corridor.h5
├── Metadata/
│   ├── devices.csv  acquisitions.csv  observations.csv
│   ├── radio_measurements.csv  packet_annotations.csv
│   ├── splits.csv
│   └── train_augmented.csv
├── Protocols/
│   ├── benchmark_protocol.md     partition, rules of use, threshold rule, metrics
│   └── augmentation_protocol.md  synthetic transformations and validation
└── code/
    ├── extract_preambles.py      certified extraction of any preamble from Frames/
    ├── verify_checksums.py       checks the files against SHA256SUMS
    └── augmentation/             channel models, settings and bit-exact regeneration of train_augmented.h5
```

## Devices and roles

Device IDs (1–35) are those of the hardware inventory. They are not renumbered, and the `label` of every file is this physical ID (not zero-based).

| IDs | board | MCU | radio |
|---|---|---|---|
| 1–9 | Adafruit Feather M0 | ATSAMD21G18 | Semtech SX1276 (RFM95W) |
| 10–17 | Adafruit Feather 32u4 | ATmega32U4 | Semtech SX1276 (RFM95W) |
| 18–24 | Arduino MKR WAN 1310 | ATSAMD21G18 | Murata CMWX1ZZABZ-078 (SX1276) |
| 25 | Arduino MKR WAN 1300 | ATSAMD21G18 | Murata CMWX1ZZABZ-078 (SX1276) |
| 26–29 | The Things Uno | ATmega32U4 | Microchip RN2903 (SX1276) |
| 30–35 | STM32 Nucleo-WL55 | STM32WL55JC | SX126x-class radio integrated in the SoC |

The MCU and radio of every unit are listed in `Metadata/devices.csv`.

Each device has one fixed role. No device appears in two roles.

| role | devices | files |
|---|---|---|
| KNOWN (20) | 1, 3, 5, 7, 9, 10, 12, 14, 16, 17, 18, 19, 21, 25, 26, 30, 32, 33, 34, 35 | training, `cal_known`, `test_known`, `channel_shift/*_known` |
| UNKNOWN, test (5) | 8, 11, 23, 24, 31 | `test_unknown`, `channel_shift/*_unknown` |
| UNKNOWN, calibration (5) | 4, 6, 13, 15, 27 | `cal_unknown` only |
| ROGUE (5) | 2, 20, 22, 28, 29 | `test_rogue`, `channel_shift/*_rogue` |

## Acquisition sets

| set | condition | transmitter location | frames | median online SNR (5th percentile) |
|---|---|---|---|---|
| `los_near_ref` | LOS | receiver's laboratory, near position | 22,490 | 37.4 dB (8.2 dB) |
| `los_near` | LOS | receiver's laboratory, near position | 7,890 | 45.1 dB (11.1 dB) |
| `los_far` | LOS | receiver's laboratory, far position | 5,599 | 38.3 dB (8.7 dB) |
| `nlos_lab2` | NLOS | second laboratory | 4,034 | 34.9 dB (3.7 dB) |
| `nlos_lab3` | NLOS | third laboratory | 2,765 | 24.9 dB (1.6 dB) |
| `nlos_corridor` | NLOS | end of the corridor | 3,933 | 8.8 dB (−3.3 dB) |

**Reference set.** `los_near_ref` is the reference set. All training and calibration data come from it.

**Positions.** The receiver and the `los_near_ref`, `los_near` and `los_far` supports were in one laboratory; `nlos_lab2` and `nlos_lab3` were in the two laboratories next to it, and `nlos_corridor` at the end of the corridor. `los_near_ref` and `los_near` share one position.

**SNR values.** They are uncalibrated online estimates over the full 1 MHz band (`Metadata/radio_measurements.csv`).

## Benchmark files

Every benchmark file contains preambles. Every device of a file has the same number of packets, except where a device did not transmit enough packets in that acquisition set (marked †).

### Reference set (`los_near_ref`)

| file | devices | packets per device | packets | purpose |
|---|---|---|---|---|
| `Train/train_original.h5` | KNOWN (20) | 400 | 8,000 | training |
| `Train/train_augmented.h5` | KNOWN (20) | 1,000 (400 `ORIG` + 200 `AWGN` + 200 `TDL` + 200 `COMPOSITE`) | 20,000 | training with synthetic augmentation (optional) |
| `Calibration/cal_known.h5` | KNOWN (20) | 60 | 1,200 | open-set threshold calibration, known side |
| `Calibration/cal_unknown.h5` | UNKNOWN calibration (5) | 380 | 1,900 | open-set threshold calibration, unknown side |
| `Test/test_known.h5` | KNOWN (20) | 80 | 1,600 | recognition of known devices |
| `Test/test_unknown.h5` | UNKNOWN test (5) | 380 | 1,900 | devices absent from training: enrolment and authentication |
| `Test/test_rogue.h5` | ROGUE (5) | 300 | 1,500 | rejection of unauthorised transmitters |

**`train_augmented.h5` contains `train_original.h5`.** Its 400 `ORIG` rows per device are the same measured preambles, bit for bit, with the same identifiers (`parent_observation_id`); only the row order differs. Use one file or the other. Combining them would count every measured training preamble twice.

`test_unknown.h5` is not split into enrolment and query packets. Users choose how many packets of each device they use for enrolment, and report that choice.

### Channel shift (`Test/channel_shift/`)

No model is trained, selected or calibrated on these sets. Devices are enrolled in the reference set and tested here without adaptation. The three roles of a set share one quota per device.

| set | packets per device | `_known` (20 devices) | `_unknown` (5 devices) | `_rogue` (5 devices) |
|---|---|---|---|---|
| `los_near` | 100 | 2,000 | 500 | 500 |
| `los_far` | 100 | 2,000 | 500 | 500 |
| `nlos_lab2` | 100 | 2,000 | 500 | 500 |
| `nlos_lab3` | 75 | 1,500 | 336 † | 280 † |
| `nlos_corridor` | 80 | 1,600 | 383 † | 244 † |

† Devices below the quota contribute all their packets:
- `nlos_lab3`: device 8 has 38 packets, device 31 has 73, device 2 has 55, and device 29 is absent;
- `nlos_corridor`: device 8 has 63 packets, device 2 has 4, and device 29 is absent.

**Totals:**
- 16,100 measured preambles in the reference-set files, `train_augmented.h5` excluded;
- 13,343 in the channel-shift files;
- 29,443 distinct measured preambles in all benchmark files;
- 12,000 synthetic preambles, in `train_augmented.h5` only.

## Data format

All files are HDF5, compressed with gzip (deflate, level 4) and shuffle. These filters are built into h5py, MATLAB and the HDF5 C library.

| dataset | shape, type | content |
|---|---|---|
| `data` | (N, 16384) float32 in benchmark files; (N, 160000) float32 in `Frames/` | I samples, then Q samples |
| `label` | (N, 1) int32 | physical device ID, 1–35 |
| `observation_id` | (N,) ASCII string | key to `Metadata/*.csv` (not in `train_augmented.h5`) |
| `preamble_start` | (N,) int32, `Frames/` only | index of the preamble in the window |
| `sample_id`, `parent_observation_id`, `transform_code`, `is_synthetic` | (N,), `train_augmented.h5` only | row identifier, measured parent, `ORIG`/`AWGN`/`TDL`/`COMPOSITE`, 0/1 |

**File attributes:** dataset name and version, sample rate, centre frequency, spreading factor, bandwidth, coding rate, receiver, data layout and acquisition set.

**Row order in benchmark files.** Rows are sorted by device ID, then by a fixed pseudo-random order. The first *n* rows of each device are therefore a pseudo-random subset of that device's packets, as in the `pkt_range` convention of Shen et al.

**Loading in Python:**

```python
import h5py, numpy as np

with h5py.File("Train/train_original.h5", "r") as f:     # from the repository root
    x = f["data"][:]                      # (8000, 16384) float32
    y = f["label"][:, 0]                  # physical device IDs
    ids = f["observation_id"][:].astype(str)
iq = x[:, :8192] + 1j * x[:, 8192:]       # complex preambles, (8000, 8192)
```

**Loading in MATLAB:** HDF5 is row-major and MATLAB is column-major, so the dimensions appear transposed.

```matlab
x = h5read('Train/train_original.h5', '/data');    % 16384 x 8000 single
y = h5read('Train/train_original.h5', '/label');   % 1 x 8000 int32
iq = double(x(1:8192, :)) + 1i * double(x(8193:end, :));   % 8192 x 8000
```

## Full corpus (`Frames/`) and extraction

The benchmark files contain 29,443 of the 46,711 frames. `Frames/` releases all of them as receiver windows of 80,000 complex samples (80 ms), one file per acquisition set and one window per frame.

The preamble of window *w* starts at index τ (`preamble_start`), and it is

```text
preamble = concat(w[τ : τ+8192], w[80000+τ : 80000+τ+8192])      (I, then Q)
```

`code/extract_preambles.py` extracts any subset and checks every preamble against `preamble_blake2b` in `Metadata/observations.csv`:

```bash
python code/extract_preambles.py --split val_known --out val_known.h5
python code/extract_preambles.py --acquisition-set los_near_ref --role UNKNOWN_cal --out cal_more.npz
```

**Other uses of the windows** include the payload, the full frame, noise estimation, and other alignments or lengths. Because traffic was ALOHA, a window may contain parts of other transmissions. Windows of transmissions close in time may overlap; `reception_time_utc` lets users keep such packets together when building their own splits.

## Metadata

| file | rows | content |
|---|---|---|
| `devices.csv` | 35 | board, MCU, radio, role, transmitted identifier per set, packets per set, notes |
| `acquisitions.csv` | 24 (one per run) | condition, environment, LoRa and receiver settings, time span |
| `observations.csv` | 46,711 | set, run, location in `Frames/` (`frames_file`, `frames_row`), preamble start, position slot, physical and transmitted IDs, label basis, sequence number, reception time, digests |
| `radio_measurements.csv` | 46,711 | uncalibrated online active power, noise and SNR (full band), CFO estimate |
| `packet_annotations.csv` | 46,711 | decoded identifier, sequence number, payload, CRC |
| `splits.csv` | 46,711 | role, benchmark partition (`split`), benchmark file (`file`), `full_shift` (`Protocols/benchmark_protocol.md`, §7) |
| `train_augmented.csv` | 20,000 | provenance, seed and parameters of every row of `train_augmented.h5` |

The identity of every frame is available in two forms:
- **`physical_device_id`**: the physical board, which is the label;
- **`transmitted_device_id`**: the identifier carried in the payload, decoded with a valid CRC.

**Identity leaks.** The payload, the transmitted identifier, the sequence number and the position slot reveal the device identity. They must not be used as model inputs in fingerprinting experiments.

## Integrity

`SHA256SUMS` lists the SHA-256 of every HDF5 file and of every metadata table. Every preamble and every window also has a BLAKE2b digest (32 bytes, over the float32 bytes) in `Metadata/observations.csv`, so that any row can be checked individually.

```bash
sha256sum -c SHA256SUMS
```

## Licence

- Data, metadata and documentation: Creative Commons Attribution 4.0 International (CC BY 4.0).
- Source code in `code/`: MIT License.

See `LICENSE`.

## Citation

Toe, E., Steger, T., Ferrier, L., Jaafar, F. (2026). *LoRaPrint: A multi-device LoRa IQ dataset with benchmark splits for open-set RF fingerprinting under acquisition shift* (version 1.0.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.25842258

Please cite both the data article and the dataset DOI. `CITATION.cff` gives the machine-readable form.

## Related work

This layout follows the LoRa RFFI datasets of Shen et al. (github.com/gxhen/LoRa_RFFI), and adds:
- calibration files;
- a file of devices absent from training;
- channel-shift files for the three roles;
- the full corpus as receiver windows, with a certified extractor;
- per-packet metadata.
