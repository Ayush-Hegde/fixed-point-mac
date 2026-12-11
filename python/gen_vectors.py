from pathlib import Path

import numpy as np
from scipy.signal import firwin

from fxp_model import CONFIGS, TAPS, float_fir, fxp_fir, requantize, self_check, to_fixed, wrap

SEED = 42
RANDOM_FRAMES = 128
SAMPLES = 1024
OUT = Path(__file__).resolve().parents[1] / "vectors"


def write_hex(name, values, width):
    digits = (width + 3) // 4
    mask = (1 << width) - 1
    (OUT / name).write_text("".join(f"{int(v) & mask:0{digits}x}\n" for v in values))


def mac_frames(rng, W):
    hi, lo = 2 ** (W - 1) - 1, -(2 ** (W - 1))
    frames = [
        (rng.integers(lo, hi + 1, TAPS), rng.integers(lo, hi + 1, TAPS))
        for _ in range(RANDOM_FRAMES)
    ]
    sign = np.array([1, -1] * (TAPS // 2))
    frames += [
        (np.zeros(TAPS, int), np.zeros(TAPS, int)),
        (np.full(TAPS, hi), np.full(TAPS, hi)),
        (np.full(TAPS, lo), np.full(TAPS, lo)),
        (np.full(TAPS, lo), np.full(TAPS, hi)),
        (np.array([lo]), np.array([lo])),
        (np.full(TAPS, hi), hi * sign),
        (np.full(2 * TAPS, lo), np.full(2 * TAPS, lo)),
    ]
    return frames


def mac_vectors(tag, cfg, rng):
    W, n, acc_w = cfg["W"], cfg["n"], cfg["acc_w"]
    a, b, ctl, accs = [], [], [], []
    for k, (fa, fb) in enumerate(mac_frames(rng, W)):
        if k % 10 == 9:
            a.append(0), b.append(0), ctl.append(0b10)
        acc = 0
        for i, (x, y) in enumerate(zip(fa, fb)):
            if rng.random() < 0.1:
                a.append(int(x)), b.append(int(y)), ctl.append(0)
            a.append(int(x)), b.append(int(y))
            ctl.append(0b11 if i == 0 else 0b01)
            acc = wrap(acc + int(x) * int(y), acc_w)
            accs.append(acc)
    write_hex(f"mac_{tag}_a.hex", a, W)
    write_hex(f"mac_{tag}_b.hex", b, W)
    write_hex(f"mac_{tag}_ctl.hex", ctl, 2)
    write_hex(f"mac_{tag}_acc.hex", accs, acc_w)
    for r in (0, 1):
        for s in (0, 1):
            res = [requantize(v, W, n, r, s) for v in accs]
            write_hex(f"mac_{tag}_R{r}S{s}_y.hex", [v[0] for v in res], W)
            write_hex(f"mac_{tag}_R{r}S{s}_ovf.hex", [v[1] for v in res], 1)
    print(f"{tag}: {len(accs)} operand pairs, {len(a)} stimulus cycles")


def fir_signal(rng):
    t = np.arange(SAMPLES)
    x = np.sin(2 * np.pi * 0.05 * t) + 0.7 * np.sin(2 * np.pi * 0.35 * t)
    x += rng.normal(0.0, 0.02, SAMPLES)
    return 0.9 * x / np.max(np.abs(x))


def fir_vectors(tag, cfg, x, h):
    W, n, acc_w = cfg["W"], cfg["n"], cfg["acc_w"]
    xq, hq = to_fixed(x, W, n), to_fixed(h, W, n)
    write_hex(f"coeffs_{tag}.hex", hq, W)
    write_hex(f"fir_in_{tag}.hex", xq, W)
    for r, suffix in ((1, ""), (0, "_trunc")):
        y, ovf = fxp_fir(xq, hq, W, n, acc_w, r, 1)
        np.savetxt(OUT / f"fir_exp_fixed_{tag}{suffix}.txt", y, fmt="%d")
        print(f"{tag}: FIR round={r} overflow={ovf}")
    np.savetxt(OUT / f"fir_exp_float_{tag}.txt", float_fir(x, h), fmt="%.17g")


def main():
    OUT.mkdir(exist_ok=True)
    self_check()
    rng = np.random.default_rng(SEED)
    x = fir_signal(rng)
    h = firwin(TAPS, cutoff=0.2)
    np.savetxt(OUT / "fir_in_float.txt", x, fmt="%.17g")
    np.savetxt(OUT / "coeffs_float.txt", h, fmt="%.17g")
    for tag, cfg in CONFIGS.items():
        mac_vectors(tag, cfg, rng)
        fir_vectors(tag, cfg, x, h)


if __name__ == "__main__":
    main()
