#!/usr/bin/env python3
"""Channel and noise models of the augmented training file (Protocols/augmentation_protocol.md).

  - SNR estimator: noise power (median over noise-only blocks), preamble power, signal power,
    full-band SNR;
  - AWGN: complex white Gaussian noise relative to the estimated signal power;
  - fading generator: improved sum of sinusoids (Xiao, Zheng and Beaulieu, 2006), 48 sinusoids;
  - TDL: discrete exponential power delay profile on the 1 us grid, Rician first tap, Rayleigh others;
  - COMPOSITE: TDL then AWGN;
  - row transformation with a fixed draw order, and the seeds of the released file.

Conventions: complex128 computation; a window has 80,000 samples at 1 MS/s; tau is the
preamble start in the window; every SNR is full-band (1 MHz).
"""
import hashlib

import numpy as np

FS = 1_000_000
BW = 125_000
SF = 7
N_WINDOW = 80_000
L_PREAMBLE = 8192
L_FRAME = 41_216              # 12.25 preamble/sync/SFD symbols + 28 payload symbols (SF7, 10 bytes)
GUARD = 1024
BLOCK = 512
SAMPLES_PER_SYMBOL = (2 ** SF) * FS // BW   # 1024
SEED_TAG = "aug-1.1|20261123"
N_SINUSOIDS = 48
TS = 1.0 / FS
LAST_TAP_THRESHOLD = 1e-6


# ------------------------------------------------------------------ SNR estimator

def noise_blocks(tau, n=N_WINDOW):
    """Start indices of the non-overlapping 512-sample blocks lying entirely inside R.

    R = [0, tau - GUARD) U [tau + L_FRAME + GUARD, n). Blocks are aligned on the start of each
    sub-interval.
    """
    starts = []
    for a, b in ((0, tau - GUARD), (tau + L_FRAME + GUARD, n)):
        s = a
        while s + BLOCK <= b:
            starts.append(s)
            s += BLOCK
    return np.asarray(starts, dtype=np.int64)


def estimate(v, tau):
    """SNR estimator: returns p_noise, p_preamble, p_signal, snr_db, ps_fallback, n_noise_blocks."""
    v = np.asarray(v)
    starts = noise_blocks(tau, len(v))
    if len(starts) == 0:
        raise ValueError("no noise-only block")
    pw = np.abs(v) ** 2
    block_means = np.array([pw[s:s + BLOCK].mean() for s in starts])
    p_noise = float(np.median(block_means))
    p_pre = float(pw[tau:tau + L_PREAMBLE].mean())
    p_sig = p_pre - p_noise
    fallback = p_sig <= 0
    if fallback:
        p_sig = p_pre
    snr_db = 10 * np.log10(p_sig / p_noise) if p_noise > 0 else float("inf")
    return {"p_noise": p_noise, "p_preamble": p_pre, "p_signal": p_sig, "snr_db": float(snr_db),
            "ps_fallback": bool(fallback), "n_noise_blocks": int(len(starts))}


# ------------------------------------------------------------------ AWGN

def complex_noise(n, sigma2, rng):
    """CN(0, sigma2): one draw of 2n standard normals, the first n real parts, the next n imaginary."""
    z = rng.standard_normal(2 * n)
    return np.sqrt(sigma2 / 2.0) * (z[:n] + 1j * z[n:])


def awgn(v, tau, added_snr_db, rng):
    """y = v + w with sigma_w^2 = P_s_hat(v) / 10^(added_snr_db/10). Returns (y, record)."""
    v = np.asarray(v, dtype=np.complex128)
    est_in = estimate(v, tau)
    sigma2 = est_in["p_signal"] / 10 ** (added_snr_db / 10)
    y = v + complex_noise(len(v), sigma2, rng)
    est_out = estimate(y, tau)
    return y, {"added_snr_db": float(added_snr_db), "sigma2": sigma2,
               "input_snr_est_db": est_in["snr_db"], "effective_snr_est_db": est_out["snr_db"],
               "ps_fallback": est_in["ps_fallback"] or est_out["ps_fallback"]}


def add_noise_sigma2(v, sigma2, rng):
    """y = v + CN(0, sigma2); sigma2 = 0 is the identity."""
    v = np.asarray(v, dtype=np.complex128)
    if sigma2 == 0:
        return v.copy()
    return v + complex_noise(len(v), sigma2, rng)


# ------------------------------------------------------------------ fading generator

def sos_draw(rng, n_sin=N_SINUSOIDS):
    """Random variables of one process: the N values of theta_n, then the N values of phi_n."""
    theta = rng.uniform(-np.pi, np.pi, n_sin)
    phi = rng.uniform(-np.pi, np.pi, n_sin)
    return theta, phi


def sos_eval(t, f_d, theta, phi):
    """g(t) = N^-1/2 sum_n exp(j(w_D t cos(alpha_n) + phi_n)), alpha_n = (2 pi n + theta_n)/N, n = 1..N."""
    t = np.asarray(t, dtype=np.float64)
    n_sin = len(theta)
    alpha = (2 * np.pi * np.arange(1, n_sin + 1) + theta) / n_sin
    w = 2 * np.pi * f_d * np.cos(alpha)
    g = np.zeros(t.shape, dtype=np.complex128)
    for wn, pn in zip(w, phi):
        g += np.exp(1j * (wn * t + pn))
    return g / np.sqrt(n_sin)


# ------------------------------------------------------------------ TDL

def tdl_profile(tau_d_ns):
    """Last tap index P and normalised mean tap powers P_p of the discrete exponential PDP."""
    r = TS / (tau_d_ns * 1e-9)
    last = 0
    while np.exp(-(last + 1) * r) >= LAST_TAP_THRESHOLD:
        last += 1
    pw = np.exp(-np.arange(last + 1) * r)
    return last, pw / pw.sum()


def tau_rms_eff_ns(powers):
    d = np.arange(len(powers)) * TS
    m1 = np.sum(powers * d)
    return float(np.sqrt(max(np.sum(powers * d ** 2) - m1 ** 2, 0.0)) * 1e9)


def draw_channel(rng, tau_d_ns, k_factor, f_d_hz):
    """phi_LOS, then for each tap p = 0..P: theta_n then phi_n."""
    last, powers = tdl_profile(tau_d_ns)
    phi_los = rng.uniform(0.0, 2 * np.pi)
    sos = [sos_draw(rng) for _ in range(last + 1)]
    return {"tau_d_ns": float(tau_d_ns), "k_factor": float(k_factor), "f_d_hz": float(f_d_hz),
            "n_taps": last + 1, "tap_powers": powers, "phi_los": float(phi_los), "sos": sos,
            "tau_rms_eff_ns": tau_rms_eff_ns(powers)}


def tdl_coefficients(t, ch):
    """Coefficients h_p(t), shape (P+1, len(t)). Tap 0 Rician (LOS with zero Doppler), others Rayleigh."""
    k = ch["k_factor"]
    h = np.empty((ch["n_taps"], len(np.atleast_1d(t))), dtype=np.complex128)
    for p, (theta, phi) in enumerate(ch["sos"]):
        g = sos_eval(t, ch["f_d_hz"], theta, phi)
        if p == 0:
            g = np.sqrt(k / (k + 1)) * np.exp(1j * ch["phi_los"]) + np.sqrt(1 / (k + 1)) * g
        h[p] = np.sqrt(ch["tap_powers"][p]) * g
    return h


def apply_taps(x, h):
    """y[n] = sum_p h_p[n] x[n - p], x[n < 0] = 0. h has shape (P+1, len(x))."""
    x = np.asarray(x, dtype=np.complex128)
    y = h[0] * x
    for p in range(1, h.shape[0]):
        y[p:] += h[p, p:] * x[:-p]
    return y


def tdl_apply(v, tau, ch):
    """Filter the window v with channel ch; returns (y, record)."""
    v = np.asarray(v, dtype=np.complex128)
    h = tdl_coefficients(np.arange(len(v)) * TS, ch)
    y = apply_taps(v, h)
    gain = float(np.mean(np.sum(np.abs(h[:, tau:tau + L_PREAMBLE]) ** 2, axis=0)))
    rec = {k: ch[k] for k in ("tau_d_ns", "k_factor", "f_d_hz", "n_taps", "phi_los", "tau_rms_eff_ns")}
    rec["tap_powers"] = [float(x) for x in ch["tap_powers"]]
    rec["channel_gain_db"] = 10 * np.log10(gain)
    return y, rec


# ------------------------------------------------------------------ row transformations

def draw_tdl_parameters(rng, cfg):
    t = cfg["tdl"]
    tau_d = rng.uniform(t["tau_d_ns"]["low"], t["tau_d_ns"]["high"])
    k = rng.uniform(t["k_factor_linear"]["low"], t["k_factor_linear"]["high"])
    f_d = rng.uniform(t["f_d_hz"]["low"], t["f_d_hz"]["high"])
    return tau_d, k, f_d


def draw_added_snr(rng, cfg):
    a = cfg["awgn"]["added_snr_db"]
    return rng.uniform(a["low"], a["high"])


def transform(code, v, tau, rng, cfg):
    """Apply one transformation code with the fixed draw order:
    parameters (added_snr_db, then tau_d, K, f_D), phi_LOS,
    sinusoid variables tap by tap, then noise. Returns (y, record)."""
    if code == "AWGN":
        snr = draw_added_snr(rng, cfg)
        return awgn(v, tau, snr, rng)
    if code == "TDL":
        ch = draw_channel(rng, *draw_tdl_parameters(rng, cfg))
        return tdl_apply(v, tau, ch)
    if code == "COMPOSITE":
        snr = draw_added_snr(rng, cfg)
        ch = draw_channel(rng, *draw_tdl_parameters(rng, cfg))
        y1, rec1 = tdl_apply(v, tau, ch)
        y2, rec2 = awgn(y1, tau, snr, rng)
        return y2, {**rec1, **rec2}
    raise ValueError(code)


# ------------------------------------------------------------------ seeds

def row_seed(device_id, k):
    """First 128 bits of SHA-256("aug-1.1|20261123|<device>|<k>") as an integer."""
    return int.from_bytes(hashlib.sha256(f"{SEED_TAG}|{device_id}|{k}".encode()).digest()[:16], "big")

