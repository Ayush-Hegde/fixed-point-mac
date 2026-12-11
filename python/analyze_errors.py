import csv
from pathlib import Path

import numpy as np
from scipy.signal import firwin

from fxp_model import CONFIGS, TAPS, float_fir, fxp_fir, to_fixed, to_float

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "vectors"
RTL = ROOT / "results" / "rtl_outputs"
OUT = ROOT / "results" / "error_analysis"

MODES = {"round+sat": ("", 1, 1), "trunc+sat": ("_trunc", 0, 1)}
FIELDS = ["workload", "config", "mode", "outputs", "rtl_vs_model_mismatches",
          "mse", "snr_db", "max_abs_err", "max_err_lsb", "mean_err_lsb", "overflow_count"]


def read_hex(name, width):
    raw = np.array([int(line, 16) for line in (VEC / name).read_text().split()], dtype=np.int64)
    return np.where(raw >= 1 << (width - 1), raw - (1 << width), raw)


def metrics(y, ref, n):
    err = y - ref
    mse = float(np.mean(err**2))
    return {
        "mse": f"{mse:.4e}",
        "snr_db": f"{10 * np.log10(np.sum(ref**2) / np.sum(err**2)):.2f}",
        "max_abs_err": f"{np.max(np.abs(err)):.4e}",
        "max_err_lsb": f"{np.max(np.abs(err)) * 2**n:.3f}",
        "mean_err_lsb": f"{np.mean(err) * 2**n:+.3f}",
    }


def mac_golden(tag, W, n):
    a, b = read_hex(f"mac_{tag}_a.hex", W), read_hex(f"mac_{tag}_b.hex", W)
    ctl = read_hex(f"mac_{tag}_ctl.hex", 8)
    out, acc = [], 0.0
    for x, y, c in zip(to_float(a, n), to_float(b, n), ctl):
        if c & 2:
            acc = 0.0
        if c & 1:
            acc += x * y
            out.append(acc)
    return np.array(out)


def mac_row(tag, mode, design):
    cfg = CONFIGS[tag]
    W, n, acc_w = cfg["W"], cfg["n"], cfg["acc_w"]
    suffix, r, s = MODES[mode]
    log = {"baseline": f"tb_mac_baseline_{tag}", "pipelined": f"tb_fxp_mac_{tag}_pipe"}.get(
        design, f"tb_fxp_mac_{tag}{suffix}")
    acc, y, ovf = np.loadtxt(RTL / f"{log}.txt", dtype=np.int64).T
    want = np.column_stack([
        read_hex(f"mac_{tag}_acc.hex", acc_w),
        read_hex(f"mac_{tag}_R{r}S{s}_y.hex", W),
        np.array([int(v) for v in (VEC / f"mac_{tag}_R{r}S{s}_ovf.hex").read_text().split()]),
    ])
    bad = int(np.sum(np.any(np.column_stack([acc, y, ovf]) != want, axis=1)))
    golden = mac_golden(tag, W, n)
    keep = ovf == 0
    return {"workload": f"mac_{design}", "config": tag, "mode": mode, "outputs": len(y),
            "rtl_vs_model_mismatches": bad, "overflow_count": int(ovf.sum()),
            **metrics(to_float(y[keep], n), golden[keep], n)}


def fir_row(tag, mode):
    cfg = CONFIGS[tag]
    n = cfg["n"]
    suffix, _, _ = MODES[mode]
    y = np.loadtxt(RTL / f"tb_fir_{tag}{suffix}.txt", dtype=np.int64)
    want = np.loadtxt(VEC / f"fir_exp_fixed_{tag}{suffix}.txt", dtype=np.int64)
    ref = np.loadtxt(VEC / f"fir_exp_float_{tag}.txt")
    log = (ROOT / "results" / "sim_logs" / f"tb_fir_{tag}{suffix}.log").read_text()
    ovf = int(log.split("Overflow flag raised: ")[1].split()[0])
    return {"workload": "fir16", "config": tag, "mode": mode, "outputs": len(y),
            "rtl_vs_model_mismatches": int(np.sum(y != want)), "overflow_count": ovf,
            **metrics(to_float(y, n), ref, n)}


def word_length_sweep():
    x = np.loadtxt(VEC / "fir_in_float.txt")
    h = firwin(TAPS, cutoff=0.2)
    ref = float_fir(x, h)
    rows = []
    for W in range(6, 17):
        n = W - 1
        xq, hq = to_fixed(x, W, n), to_fixed(h, W, n)
        row = {"W": W}
        for name, r in (("round", 1), ("trunc", 0)):
            y, _ = fxp_fir(xq, hq, W, n, 2 * W + 4, r, 1)
            err = to_float(y, n) - ref
            row[f"snr_{name}_db"] = f"{10 * np.log10(np.sum(ref**2) / np.sum(err**2)):.2f}"
        rows.append(row)
    return rows


def save(name, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for tag in CONFIGS:
        for mode in MODES:
            rows.append(mac_row(tag, mode, "proposed"))
        rows.append(mac_row(tag, "round+sat", "pipelined"))
        rows.append(mac_row(tag, "round+sat", "baseline"))
        for mode in MODES:
            rows.append(fir_row(tag, mode))
    rows = [{k: r[k] for k in FIELDS} for r in rows]
    save("metrics.csv", rows)
    save("snr_vs_wordlength.csv", word_length_sweep())
    for r in rows:
        print(*(f"{r[k]!s:>14}" for k in FIELDS))
    if any(r["rtl_vs_model_mismatches"] for r in rows):
        raise SystemExit("RTL and Python model disagree")


if __name__ == "__main__":
    main()
