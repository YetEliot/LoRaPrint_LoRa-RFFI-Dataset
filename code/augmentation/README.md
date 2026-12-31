# Augmentation code

| file | content |
|---|---|
| `channel_models.py` | SNR estimator, AWGN, sum-of-sinusoids fading generator, TDL channel, COMPOSITE, row transformation and seeds |
| `augmentation_config.yaml` | every setting of `Train/train_augmented.h5` |
| `regenerate_augmented.py` | regenerates the synthetic rows from `Frames/los_near_ref.h5` and checks them bit for bit |

The method is described in `Protocols/augmentation_protocol.md`. Requirements: Python 3.8+, `numpy`, `h5py`, `pyyaml`. Bit-for-bit identity is expected with NumPy 2.3.5.

## Check the released file

```bash
python code/augmentation/regenerate_augmented.py --device 1    # 1,000 rows, about 1 min
python code/augmentation/regenerate_augmented.py               # all 20,000 rows
```

## Online augmentation

The same models can be used with new random draws, for example at each training epoch. Results obtained this way should be reported as an online variant, distinct from the released file.

```python
# run from the dataset root
import sys, h5py, numpy as np, yaml, csv
sys.path.insert(0, "code/augmentation")
import channel_models as cm

cfg = yaml.safe_load(open("code/augmentation/augmentation_config.yaml"))
obs = {r["observation_id"]: r for r in csv.DictReader(open("Metadata/observations.csv"))}
rng = np.random.default_rng()                       # new draws

with h5py.File("Frames/los_near_ref.h5", "r") as f:
    o = obs["los_near_ref:05157"]        # any training parent
    w = f["data"][int(o["frames_row"])]
    t = int(o["preamble_start_in_window"])
    v = w[:80000].astype(np.float64) + 1j * w[80000:].astype(np.float64)
    y, params = cm.transform("COMPOSITE", v, t, rng, cfg)   # "AWGN", "TDL" or "COMPOSITE"
    preamble = y[t:t + 8192]                        # complex128, 8,192 samples
```

Transformations act on the full 80,000-sample window. The preamble is then taken at its original start `t`.
