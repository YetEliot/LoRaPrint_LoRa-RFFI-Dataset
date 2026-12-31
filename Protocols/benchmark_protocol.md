# LoRaPrint benchmark protocol

Version 1.0

This document defines the reference partition of the dataset and the rules for using it. The partition is fixed by `Metadata/splits.csv` and by the HDF5 files of `Train/`, `Calibration/` and `Test/`. It was defined before any model was trained or evaluated on it.

## 1. Purpose and principles

The benchmark supports four evaluations of radio-frequency fingerprint identification (RFFI) of LoRa transmitters:
1. recognition of known devices;
2. enrolment and authentication of devices absent from training;
3. rejection of unauthorised (rogue) transmitters;
4. robustness of all three to a change of channel.

It does not prescribe a model, a validation scheme or an enrolment strategy.

**Principles:**
1. **Equal number of packets per device** in every file, so that each file is described by one "packets per device" figure. Where a device did not transmit enough packets in an acquisition set, it contributes all of them. The shortfall is declared (§4.3).
2. **Labels recorded at acquisition.** A packet enters a benchmark file only if the identity of its physical board was recorded at acquisition time.
3. **Separation.**
   - No device has two roles.
   - No packet is in two files.
   - Packets whose receiver windows share samples are always in the same file.
   - The five channel-shift acquisition sets are never used for training, model selection or calibration.
4. **No selection on signal properties.** No packet is selected or removed on the basis of SNR, CFO, phase, received power, signal quality or model outcome. Membership depends only on device identity, acquisition set, the overlap of receiver windows, and a fixed pseudo-random order.

The experimental unit is one received frame (`observation_id`). The target label is the physical board identity (`label` in the HDF5 files, `physical_device_id` in the metadata). The identifier carried in the payload is never used as a label or as a model input.

## 2. Devices and roles

| role | count | device IDs | use |
|---|---|---|---|
| KNOWN | 20 | 1, 3, 5, 7, 9, 10, 12, 14, 16, 17, 18, 19, 21, 25, 26, 30, 32, 33, 34, 35 | identities to learn and recognise |
| UNKNOWN, test | 5 | 8, 11, 23, 24, 31 | devices absent from training, enrolled and authenticated at test time |
| UNKNOWN, calibration | 5 | 4, 6, 13, 15, 27 | unknown devices for threshold calibration |
| ROGUE | 5 | 2, 20, 22, 28, 29 | unauthorised transmitters, final evaluation only |

The KNOWN devices cover every board model; the smaller groups do not. The roles were fixed from the hardware inventory and were not chosen from performance results.

## 3. Eligibility

A packet is eligible for the benchmark files unless:
- its physical identity was not recorded at acquisition (93 packets); or
- its receiver window shares samples with a packet of another role, of another UNKNOWN group or of another acquisition set (729 packets).

These 821 packets (one is in both cases) are in no benchmark file, and they remain available in `Frames/`.

## 4. Files and quotas

### 4.1 Reference acquisition set (`los_near_ref`)

| partition | file | role | devices | packets per device | total |
|---|---|---|---|---|---|
| `train_known` | `Train/train_original.h5` | KNOWN | 20 | 400 | 8,000 |
| `val_known` | none (extract from `Frames/`) | KNOWN | 20 | 60 | 1,200 |
| `cal_known` | `Calibration/cal_known.h5` | KNOWN | 20 | 60 | 1,200 |
| `test_id_known` | `Test/test_known.h5` | KNOWN | 20 | 80 | 1,600 |
| `test_id_unknown` | `Test/test_unknown.h5` | UNKNOWN test | 5 | 380 | 1,900 |
| `cal_unknown` | `Calibration/cal_unknown.h5` | UNKNOWN calibration | 5 | 380 | 1,900 |
| `test_id_rogue` | `Test/test_rogue.h5` | ROGUE | 5 | 300 | 1,500 |

`val_known` is an optional reference validation partition. It has the same use as any validation split that users take from `train_known` (§6). The `split` column of `Metadata/splits.csv` identifies it.

### 4.2 Channel-shift acquisition sets (`Test/channel_shift/`)

Each of the five other acquisition sets gives one file per role. The three roles of a set share one quota per device.

| set | environment, condition | packets per device | `_known` (20) | `_unknown` (5) | `_rogue` (5) |
|---|---|---|---|---|---|
| `los_near` | lab, LOS | 100 | 2,000 | 500 | 500 |
| `los_far` | lab, LOS | 100 | 2,000 | 500 | 500 |
| `nlos_lab2` | lab, NLOS | 100 | 2,000 | 500 | 500 |
| `nlos_lab3` | lab, NLOS | 75 | 1,500 | 336 † | 280 † |
| `nlos_corridor` | corridor, NLOS | 80 | 1,600 | 383 † | 244 † |

The UNKNOWN calibration devices are not used in these sets, because they serve to calibrate the threshold.

### 4.3 Declared shortfalls (†)

| file | device | packets | treatment |
|---|---|---|---|
| `nlos_lab3_unknown` | 8 | 38 | all its packets |
| `nlos_lab3_unknown` | 31 | 73 | all its packets |
| `nlos_lab3_rogue` | 2 | 55 | all its packets |
| `nlos_lab3_rogue` | 29 | 0 | absent from the set |
| `nlos_corridor_unknown` | 8 | 63 | all its packets |
| `nlos_corridor_rogue` | 2 | 4 | all its packets |
| `nlos_corridor_rogue` | 29 | 0 | absent from the set |

There are no other deviations from the quotas.

### 4.4 Totals

| group of files | packets |
|---|---|
| reference set, distributed files | 16,100 |
| reference set, with `val_known` | 17,300 |
| `*_known` channel-shift files | 9,100 |
| `*_unknown` channel-shift files | 2,219 |
| `*_rogue` channel-shift files | 2,024 |
| **benchmark partition** | **30,643** |

Eligible packets that are not selected by the quotas remain in `Frames/`, with an empty `split`.

## 5. Assignment

Membership is fixed by `Metadata/splits.csv`. It was computed deterministically, as follows.
1. The eligible packets of each acquisition set and role are taken in a fixed pseudo-random order. This order is given by a SHA-256 hash of a fixed seed and of the packet identifier, so that packets with overlapping windows share one position in the order.
2. The packets are placed in that order until every device reaches its quota.
3. In the reference set, the KNOWN packets are distributed among `train_known`, `val_known`, `cal_known` and `test_id_known` in proportion to their quotas.

The order uses no signal property. In each HDF5 file, rows are sorted by device ID, then by this order, so the first *n* rows of a device form a pseudo-random subset of its packets.

## 6. Rules of use

| partition | allowed use |
|---|---|
| `train_known` | training the identity model, and fitting any data-driven preprocessing (normalisation statistics, PCA, augmentation). Model selection uses this partition only, through a validation scheme chosen by the user, for example an internal split or pseudo-unknown devices drawn from the KNOWN devices |
| `val_known` | optional reference validation partition, with the same use as an internal validation split of `train_known` |
| `cal_known`, `cal_unknown` | calibration of scores and rejection threshold, after the model and its scoring method are fixed. Never used to train or select the model |
| test files | final evaluation only |

**Independence of selection and calibration.**
- The model and its open-set scoring method are chosen before the calibration files are read.
- The calibration files are not used to compare models or scoring methods.
- No test file, and in particular no UNKNOWN test packet, is used to select or calibrate a method whose results are reported on it.

### 6.1 Closed-set identification

Train on `train_known`. Report top-1 accuracy and macro recall on `test_known` and on each `channel_shift/<set>_known` file. Since every file is balanced except where declared, the two are close. Both are reported.

### 6.2 Enrolment of new devices

- The five UNKNOWN test devices are enrolled with packets of `test_unknown.h5` only. They are not used for retraining, unless this is declared.
- Users choose and report:
  - the number of enrolment packets per device;
  - the rule used to choose them (for example, the first *n* rows of each device);
  - whether the model is fine-tuned.
- The remaining packets of `test_unknown.h5` are the authentication queries.
- After enrolment, the gallery has 25 identities.
- In each channel-shift set, the devices enrolled in the reference set are authenticated on `<set>_unknown.h5`, without adaptation to the new channel.

### 6.3 Open-set recognition and rogue detection

1. Learn identities on KNOWN devices only.
2. Fix the model and its scoring method on the training data (§6).
3. Calibrate the rejection threshold on `cal_known` and `cal_unknown` with the rule below, before any test file is read. If enrolled UNKNOWN test devices are part of the gallery, calibrate the threshold for that gallery on the calibration files with the same gallery, never on test queries.
4. Evaluate on the KNOWN, UNKNOWN test (after enrolment) and ROGUE test files, for each acquisition set.

**Threshold rule (reference operating point: FAR ≤ 1 % on `cal_unknown`).**
- **Score.** The method outputs one scalar acceptance score *s* per packet, computed in float64, where larger means "more likely an enrolled device". A packet is **accepted if and only if s > τ**, and an accepted packet receives the identity predicted by the classifier.
- **Calibration quantities.** FAR_cal(τ) is the fraction of `cal_unknown` packets with *s > τ*. CAR_cal(τ) is the fraction of `cal_known` packets with *s > τ*.
- **Threshold.** τ* maximises CAR_cal subject to FAR_cal ≤ 0.01. With N_u = 1,900 and k = ⌊0.01 · N_u⌋ = 19, sort the `cal_unknown` scores in decreasing order; then **τ\* = s₍ₖ₊₁₎**, the 20th largest score.
- **Ties.** Ties at τ* are rejected. τ* is therefore unique for a given set of scores.
- **Report** τ*, FAR_cal(τ*), CAR_cal(τ*), the number of `cal_unknown` scores tied at τ*, and the calibration scores. Any other operating point is secondary and must be declared before the test files are read.

**Metrics:**
- novelty AUROC;
- OSCR;
- acceptance rate of legitimate devices, for KNOWN and enrolled UNKNOWN test devices separately;
- rogue false-acceptance rate at the frozen threshold;
- identification accuracy among accepted packets.

### 6.4 Aggregation and uncertainty

- Report per-device counts and metrics, then per acquisition set and per role.
- The per-device results of device 2 in `nlos_corridor` (4 packets) are reported, marked as statistically uninformative, and not omitted.
- Confidence intervals use a bootstrap over devices. Packets are not treated as independent subjects.
- An equal quota per device across acquisition sets does not make their uncertainties equal, because radio conditions, device variability and temporal dependence differ between sets.

## 7. Full channel-shift population (supplementary)

`full_shift = 1` in `Metadata/splits.csv` marks every eligible KNOWN, UNKNOWN test and ROGUE packet of the five channel-shift sets. There are 20,730 such packets, extracted from `Frames/` with `code/extract_preambles.py --full-shift`.
- The same frozen model, enrolment and threshold may be evaluated on them, to show performance on every eligible packet, including the unequal coverage of devices.
- This population contains the 13,343 official channel-shift packets, so it is not an independent test set.
- Its results are supplementary. They never replace the official results and are never pooled with them.

## 8. Augmentation track

`Train/train_augmented.h5` adds 600 synthetic packets per KNOWN device to the 400 of `train_known` (`Protocols/augmentation_protocol.md`). Its `ORIG` rows are the `train_known` preambles, so it replaces `train_original.h5` and is not combined with it. Results obtained with it form a separate track and must also be reported without augmentation. No calibration or test file contains synthetic data.
