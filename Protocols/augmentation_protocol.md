# Augmentation protocol

This document describes how `Train/train_augmented.h5` was produced and validated, and what it can and cannot be used for. The procedure, its settings, its seeds and its acceptance criteria were fixed before any synthetic signal was generated. The parameter distributions come from the literature on channel-robust LoRa fingerprinting (Shen et al., 2022, 2023). They were not tuned on any calibration or test data.

## 1. Scope and principles

1. **Training only.** Augmentation concerns training data only. No calibration or test file contains synthetic data.
2. **Parents.** The parents are the 8,000 measured preambles of `train_original.h5`: 400 per KNOWN device, from the reference set `los_near_ref`. Every parent is used, whatever its SNR, and no synthetic row is discarded after generation.
3. **Synthetic status.** Synthetic rows carry `is_synthetic = 1` and are never counted or described as measured data.
4. **What is simulated.** Each transformation is a synthetic operator applied to a measured receiver window, which already contains a real indoor channel and real receiver noise.

## 2. Content and allocation

For each KNOWN device, the file contains:
- **400 `ORIG` rows**, bit-identical to the device's rows in `train_original.h5`, with the same identifiers (`parent_observation_id`);
- **600 synthetic rows**: 200 `AWGN`, 200 `TDL` and 200 `COMPOSITE`.

That is 20,000 rows in total, of which 12,000 are synthetic. The file therefore replaces `train_original.h5` for training; the two files are not combined.

**Allocation.** For device *d*:
1. Its 400 parents are put in a fixed pseudo-random order, given by a SHA-256 hash of the seed tag `"aug-1.1|20261123"` and of a capture key. This order is the order of the device's `ORIG` rows in the file.
2. Synthetic row *k* (k = 0…599) uses parent `order[k mod 400]` and transformation `(AWGN, TDL, COMPOSITE)[k mod 3]`.

Consequences:
- Each transformation has exactly 200 rows per device.
- Half of the parents are used once and half twice.
- A parent used twice receives two different transformations.

**Row order.** Rows are sorted by device, then come the `ORIG` rows in parent order, then synthetic rows *k* = 0…599.

## 3. Signal model and SNR estimator

Each transformation is applied to the full 80,000-sample receiver window of the parent (`Frames/los_near_ref.h5`). The output preamble is then taken at the parent's preamble start τ, as `[τ, τ + 8192)`. Computations use float64, and the stored rows are float32, I then Q.

**SNR estimator E** (applied to a window *v* with the same τ):
- **Noise power.** The median of the mean |v|² over non-overlapping 512-sample blocks lying entirely outside the frame, with a guard of 1,024 samples before and after the frame (41,216 samples for SF7 and a 10-byte payload). The median is robust to other frames that occupy a minority of the blocks.
- **Signal power.** The mean |v|² over the preamble, minus the noise power. If the result is not positive, the preamble power is used instead, and the row is flagged `ps_fallback = 1`.
- **Known limitation.** For 106 of the 8,000 parents (1.3 %), the noise interval is mostly occupied by another frame. Their estimated SNR is more than 10 dB below the SNR estimated online, and the noise added to their `AWGN` and `COMPOSITE` rows is too weak. The most extreme cases are flagged `ps_fallback = 1`; every row is kept.
- **SNR.** 10·log10(signal power / noise power).

**Bandwidth convention.** Every SNR is a **full-band** value: the noise is integrated over the 1 MHz sampled band.

## 4. Transformations

### `AWGN`

The transformation adds circularly symmetric complex Gaussian noise, y = x + w, with:
- σ_w² = P̂_s(x) / 10^(added_snr_db/10);
- `added_snr_db` ~ U[0, 40] dB.

The parent already contains receiver noise, so the effective SNR is lower than the added SNR. In linear units, its inverse is approximately the sum of the inverses of the parent SNR and the added SNR. For this reason, each row records:
- the added SNR;
- the estimated SNR of the parent;
- the estimated SNR of the window to which noise was added;
- the estimated SNR of the output.

The effective SNR is an estimate. It is not guaranteed by the simulator.

### `TDL`

A time-varying tapped delay line with taps spaced 1 µs (one sample) apart.

**Parameters**, drawn independently and uniformly:
- τ_d ~ U[5, 300] ns;
- K ~ U[0, 10] (linear);
- f_D ~ U[0, 10] Hz.

**Power delay profile.**
- The profile is discrete exponential, P_p ∝ exp(−p · 1 µs / τ_d), normalised to unit sum.
- Taps are kept up to the last one whose relative power is ≥ 10⁻⁶. This gives a single tap for τ_d up to about 72 ns, and at most five taps at 300 ns.

**Taps.**
- The first tap is Rician: a line-of-sight component with zero Doppler shift and phase drawn uniformly in [0, 2π), plus a diffuse component of weight 1/(K+1).
- The other taps are Rayleigh.
- Each diffuse process has unit power and a Clarke–Jakes spectrum with maximum Doppler f_D. It is generated with the improved sum-of-sinusoids model of Xiao, Zheng and Beaulieu (2006), with 48 sinusoids whose phases and angles are independent and uniform.

**Output.** The output is not renormalised. The realised channel power gain over the preamble is recorded, together with τ_d, the number of taps, the effective RMS delay spread, K, f_D and the line-of-sight phase.

### `COMPOSITE`

`TDL`, then `AWGN`. The noise power is computed from the estimated signal power of the `TDL` output. All parameters of both stages are drawn independently.

## 5. Seeds and reproducibility

**Seed.** The seed of synthetic row (*d*, *k*) is the first 128 bits of SHA-256(`"aug-1.1|20261123|" + d + "|" + k`), used as the seed of `numpy.random.Generator(PCG64(seed))`.

**Draw order.** Random draws are made in a fixed order:
1. the transformation parameters (added SNR, then τ_d, K, f_D);
2. the line-of-sight phase;
3. for each tap in turn, the 48 sinusoid angles, then the 48 phases;
4. the noise.

**Record.** `Metadata/train_augmented.csv` gives, for every row:
- `sample_id`, the device and `parent_observation_id`;
- `transform_code` and `transform_params`, a JSON list of every stage and its parameters;
- the seed (`simulation_seed`, hexadecimal);
- the SNR values and the channel parameters;
- `ps_fallback`;
- the BLAKE2b digest of the stored row.

Every synthetic row was regenerated bit for bit from its parent window, its seed and the generator, with NumPy 2.3.5. The generator and the regeneration script are in `code/augmentation/`.

## 6. Validation

- **Conformance tests** on synthetic signals, against tolerances fixed beforehand:
  - the SNR estimator, at known SNRs of 0–40 dB;
  - the added noise: variance, circularity, spectral flatness and prescribed SNR;
  - the TDL filter, against direct convolution;
  - the fading generator: tap powers, Rayleigh and Rice amplitude distributions, and autocorrelation against J₀(2πf_DΔt).
- **Independent cross-check with MATLAB** (Communications Toolbox: `comm.ChannelFilter`, `comm.RayleighChannel` and `comm.RicianChannel`, sum-of-sinusoids technique with 48 sinusoids). It compared:
  - the filtering;
  - the tap powers;
  - the first-tap amplitude distributions, with two-sample Kolmogorov–Smirnov tests at a family-wise level of 0.01;
  - the autocorrelation;
  - the noise and signal powers.
- **Bit-exact verification of the released file.** Every synthetic row is regenerated from its parent window and its seed, and compared with the stored row (`code/augmentation/regenerate_augmented.py`). The counts, the parent assignment, the seeds and the recorded parameters are also checked.

All criteria were met.

## References

- G. Shen, J. Zhang, A. Marshall, J. R. Cavallaro, "Towards scalable and channel-robust radio frequency fingerprint identification for LoRa," IEEE Trans. Inf. Forensics Security, 2022. [volume and pages to be verified]
- G. Shen, J. Zhang, A. Marshall, M. Valkama, J. R. Cavallaro, "Toward length-versatile and noise-robust radio frequency fingerprint identification," IEEE Trans. Inf. Forensics Security, 2023. [volume and pages to be verified]
- C. Xiao, Y. R. Zheng, N. C. Beaulieu, "Novel sum-of-sinusoids simulation models for Rayleigh and Rician fading channels," IEEE Trans. Wireless Commun., 5(12), 3667–3679, 2006.
