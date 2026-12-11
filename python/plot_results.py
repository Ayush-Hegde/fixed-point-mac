import csv
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import freqz

from analyze_errors import RTL, VEC, mac_golden
from fxp_model import CONFIGS, to_fixed, to_float

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
PLOTS = RES / "error_analysis"
WAVES = RES / "waveforms"

INK, GREY = "#222222", "#9a9a9a"
COLORS = {"C1": "#d1495b", "C2": "#00798c", "base": "#edae49", "pipe": "#003d5b", "lut": "#7a6c9d"}
NAMES = {"C1": "C1 (Q1.7)", "C2": "C2 (Q1.15)"}

plt.rcParams.update({
    "font.family": "Arial", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": INK, "axes.linewidth": 0.6, "axes.grid": True, "grid.color": "#e3e3e3",
    "grid.linewidth": 0.5, "axes.axisbelow": True, "legend.frameon": False, "legend.fontsize": 7,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
})


def save(fig, folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / name)
    plt.close(fig)
    print(name)


def fir_out(tag, suffix=""):
    return to_float(np.loadtxt(RTL / f"tb_fir_{tag}{suffix}.txt", dtype=np.int64), CONFIGS[tag]["n"])


def fir_overlay():
    x = np.loadtxt(VEC / "fir_in_float.txt")[:200]
    ref = np.loadtxt(VEC / "fir_exp_float_C2.txt")[:200]
    fig, axes = plt.subplots(3, 1, figsize=(3.45, 3.5), sharex=True, height_ratios=[1, 1.2, 1])
    axes[0].plot(x, color=GREY, lw=0.6)
    axes[0].set_ylabel("Input")
    axes[1].plot(ref, color=INK, lw=2.2, alpha=0.25, label="float64")
    for tag, style in (("C1", "-"), ("C2", "--")):
        axes[1].plot(fir_out(tag)[:200], style, color=COLORS[tag], lw=0.9, label=NAMES[tag])
        axes[2].plot(np.abs(fir_out(tag)[:200] - ref) + 1e-7, color=COLORS[tag], lw=0.7)
    axes[1].set_ylabel("FIR output")
    axes[1].set_ylim(-0.75, 1.05)
    axes[1].legend(ncol=3, loc="upper center", columnspacing=1)
    axes[2].set_yscale("log")
    axes[2].set_ylabel("|Error|")
    axes[2].set_xlabel("Sample index")
    fig.align_ylabels(axes)
    save(fig, PLOTS, "fir_output_overlay.png")


def error_histograms():
    ref = np.loadtxt(VEC / "fir_exp_float_C2.txt")
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.7), sharey=True)
    for ax, tag in zip(axes, CONFIGS):
        err = (fir_out(tag) - ref) * 2.0 ** CONFIGS[tag]["n"]
        ax.hist(err, bins=np.arange(-2, 2.01, 0.2), color=COLORS[tag], edgecolor="white", lw=0.4)
        ax.set_title(NAMES[tag], fontsize=8)
        ax.set_xlabel("Error (LSB)")
    axes[0].set_ylabel("Samples")
    save(fig, PLOTS, "error_histogram.png")


def snr_sweep():
    with open(PLOTS / "snr_vs_wordlength.csv") as f:
        rows = list(csv.DictReader(f))
    W = [int(r["W"]) for r in rows]
    rnd = [float(r["snr_round_db"]) for r in rows]
    fig, ax = plt.subplots(figsize=(3.45, 2.2))
    ax.plot(W, [float(r["snr_trunc_db"]) for r in rows], "s--", color=GREY, ms=3, lw=0.9, label="Truncation")
    ax.plot(W, rnd, "o-", color=INK, ms=3, lw=1.1, label="Rounding")
    for tag in CONFIGS:
        w = CONFIGS[tag]["W"]
        y = rnd[W.index(w)]
        ax.plot(w, y, "o", ms=8, mfc="none", mec=COLORS[tag], mew=1.6)
        ax.annotate(f"{tag}: {y:.1f} dB", (w, y), xytext=(-8 if tag == "C2" else 8, 4 if tag == "C2" else -11),
                    textcoords="offset points", ha="right" if tag == "C2" else "left", color=COLORS[tag])
    ax.set_xlabel("Word length W (bits)")
    ax.set_ylabel("FIR output SNR (dB)")
    ax.set_xticks(W)
    ax.legend(loc="lower right")
    save(fig, PLOTS, "snr_vs_wordlength.png")


def frequency_response():
    fig, ax = plt.subplots(figsize=(3.45, 2.2))
    h = np.loadtxt(VEC / "coeffs_float.txt")
    w, H = freqz(h, worN=2048)
    ax.plot(w / (2 * np.pi), 20 * np.log10(np.abs(H) + 1e-9), color=INK, lw=2.2, alpha=0.3, label="float64")
    for tag, style in (("C1", "-"), ("C2", "--")):
        cfg = CONFIGS[tag]
        _, Hq = freqz(to_float(to_fixed(h, cfg["W"], cfg["n"]), cfg["n"]), worN=2048)
        ax.plot(w / (2 * np.pi), 20 * np.log10(np.abs(Hq) + 1e-9), style, color=COLORS[tag], lw=0.9, label=NAMES[tag])
    for f in (0.05, 0.35):
        ax.axvline(f, color=GREY, lw=0.7, ls=":")
        ax.text(f + 0.005, 5, f"{f} fs", color="#666666", fontsize=7)
    ax.set_ylim(-90, 12)
    ax.set_xlim(0, 0.5)
    ax.set_xlabel("Normalised frequency (f / fs)")
    ax.set_ylabel("Magnitude (dB)")
    ax.legend(loc="lower left")
    save(fig, PLOTS, "frequency_response.png")


def rounding_comparison():
    fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.8), sharey=True)
    for ax, tag in zip(axes, CONFIGS):
        cfg = CONFIGS[tag]
        golden = mac_golden(tag, cfg["W"], cfg["n"])
        for suffix, label, color in (("_trunc", "Truncation", GREY), ("", "Rounding", COLORS[tag])):
            _, y, ovf = np.loadtxt(RTL / f"tb_fxp_mac_{tag}{suffix}.txt", dtype=np.int64).T
            err = (to_float(y, cfg["n"]) - golden)[ovf == 0] * 2.0 ** cfg["n"]
            ax.hist(err, bins=np.arange(-1, 0.61, 0.1), color=color, alpha=0.8, edgecolor="white", lw=0.4, label=label)
            ax.axvline(err.mean(), ymax=0.72, color=INK, lw=0.8, ls=":")
        ax.set_title(NAMES[tag], fontsize=8)
        ax.set_xlabel("MAC error (LSB)")
        ax.set_ylim(0, 300)
        ax.legend(loc="upper center", ncol=2, columnspacing=0.6, handlelength=0.9, fontsize=6)
    axes[0].set_ylabel("Outputs")
    save(fig, PLOTS, "rounding_vs_truncation.png")


def read_vcd(path):
    signals, changes, scope, now = {}, {}, [], 0
    for line in open(path):
        tok = line.split()
        if not tok:
            continue
        if tok[0] == "$scope":
            scope.append(tok[2])
        elif tok[0] == "$upscope":
            scope.pop()
        elif tok[0] == "$var":
            key = ("dut." if len(scope) > 1 else "") + tok[4]
            signals.setdefault(key, (tok[3], int(tok[2])))
            changes.setdefault(tok[3], [])
        elif tok[0][0] == "#":
            now = int(tok[0][1:])
        elif tok[0][0] in "bB":
            changes[tok[1]].append((now, tok[0][1:]))
        elif tok[0][0] in "01xXzZ" and tok[0][1:] in changes:
            changes[tok[0][1:]].append((now, tok[0][0]))
    return {k: (w, changes[i]) for k, (i, w) in signals.items()}


def sample_at(events, t):
    value = "x"
    for when, v in events:
        if when > t:
            break
        value = v
    return value


def decode(bits, width, signed):
    if re.search("[xXzZ]", bits):
        return "x"
    bits = bits.zfill(width)
    v = int(bits, 2)
    return str(v - (1 << width) if signed and bits[0] == "1" else v)


def draw_wave(vcd, rows, start, cycles, name, size, states=None):
    period = 10_000
    sig = read_vcd(WAVES / vcd)
    t0, t1 = start, start + cycles * period
    fig, ax = plt.subplots(figsize=size)
    ax.grid(False)
    ax.axis("off")
    fs = 6.5
    for c in range(cycles + 1):
        ax.axvline(t0 + c * period, color="#e6e6e6", lw=0.5, zorder=0)
    for r, (key, label, signed) in enumerate(rows):
        width, events = sig[key]
        y = -r * 1.5
        ax.text(t0 - period * 0.25, y + 0.5, label, ha="right", va="center", fontsize=fs + 0.5)
        edges = [t0] + [t for t, _ in events if t0 < t < t1] + [t1]
        for a, b in zip(edges, edges[1:]):
            if a == b:
                continue
            v = sample_at(events, a)
            if width == 1:
                level = y + (0.9 if v == "1" else 0.1)
                ax.plot([a, b], [level, level], color=COLORS["C2"], lw=1)
                if b < t1:
                    ax.plot([b, b], [y + 0.1, y + 0.9], color=COLORS["C2"], lw=1)
            else:
                s = min(period * 0.08, (b - a) / 4)
                ax.fill([a, a + s, b - s, b, b - s, a + s], [y + .5, y + .9, y + .9, y + .5, y + .1, y + .1],
                        fc="#f4f8f9", ec=COLORS["C2"], lw=0.8)
                text = decode(v, width, signed)
                if states and key.endswith("state"):
                    text = states.get(text, text)
                room = (b - a) / (t1 - t0) * (size[0] - 0.8) * 72
                fit = min(fs, room / (0.74 * len(text)))
                if fit >= 3.4:
                    ax.text((a + b) / 2, y + 0.48, text, ha="center", va="center", fontsize=fit)
    ax.set_xlim(t0 - period * 0.1, t1)
    ax.set_ylim(-1.5 * (len(rows) - 1) - 0.3, 1.2)
    save(fig, WAVES, name)


def waveforms():
    mac_rows = [("clk", "clk", 0), ("clear", "clear", 0), ("valid_in", "valid_in", 0), ("a", "a", 1), ("b", "b", 1),
                ("dut.product", "product", 1), ("acc_out", "acc_out", 1), ("y_out", "y_out", 1),
                ("valid_out", "valid_out", 0), ("overflow", "overflow", 0)]
    fir_rows = [("clk", "clk", 0), ("sample_valid", "sample_valid", 0), ("sample_in", "sample_in", 1),
                ("dut.state", "state", 0), ("dut.tap", "tap", 0), ("dut.x_tap", "x_tap", 1), ("dut.h_tap", "h_tap", 1),
                ("busy", "busy", 0), ("y_valid", "y_valid", 0), ("y_out", "y_out", 1)]
    states = {"0": "IDLE", "1": "LOAD", "2": "MAC_LOOP", "3": "OUTPUT"}
    for tag in CONFIGS:
        events = read_vcd(WAVES / f"tb_fxp_mac_{tag}.vcd")["valid_in"][1]
        first = next(t for t, v in events if v == "1")
        draw_wave(f"tb_fxp_mac_{tag}.vcd", mac_rows, first - 11_000, 12, f"mac_{tag}.png", (7.1, 2.7))
        events = read_vcd(WAVES / f"tb_fir_{tag}.vcd")["sample_valid"][1]
        first = [t for t, v in events if v == "1"][40]
        draw_wave(f"tb_fir_{tag}.vcd", fir_rows, first - 11_000, 25, f"fir_{tag}.png", (7.1, 2.7), states)


def implementation_chart():
    path = PLOTS / "summary.csv"
    if not path.exists():
        return
    with open(path) as f:
        rows = {r["design"]: r for r in csv.DictReader(f)}
    groups = [("base", "Baseline", COLORS["base"]), ("mac", "Proposed, 3 cycles", COLORS["C2"]),
              ("pipe", "Proposed + REQ_PIPE, 4 cycles", COLORS["pipe"]), ("lut", "Proposed, no DSP", COLORS["lut"])]
    fig, axes = plt.subplots(1, 3, figsize=(7.1, 1.9))
    for ax, (field, title) in zip(axes, [("fmax_mhz", "Fmax (MHz)"), ("lut", "LUTs"),
                                         ("energy_per_mac_pj", "Dynamic energy per MAC (pJ)")]):
        for g, (key, label, color) in enumerate(groups):
            for c, tag in enumerate(CONFIGS):
                name = {"base": f"base_{tag}", "mac": f"mac_{tag}", "pipe": f"mac_{tag}_pipe", "lut": f"mac_{tag}_lut"}[key]
                v = float(rows[name][field])
                label_text = f"{v:.1f}" if field.startswith("energy") else str(int(v + 0.5))
                ax.bar(c + (g - 1.5) * 0.21, v, 0.2, color=color, label=label if c == 0 else None)
                ax.text(c + (g - 1.5) * 0.21, v, label_text, ha="center", va="bottom", fontsize=6)
        ax.set_xticks([0, 1], [NAMES["C1"], NAMES["C2"]])
        ax.set_title(title, fontsize=8)
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.15)
    fig.legend(*axes[0].get_legend_handles_labels(), ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.1))
    save(fig, PLOTS, "implementation_comparison.png")


if __name__ == "__main__":
    fir_overlay()
    error_histograms()
    snr_sweep()
    frequency_response()
    rounding_comparison()
    waveforms()
    implementation_chart()
