from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = Path(__file__).resolve().parents[1] / "results" / "diagrams"
INK, TEAL, RED, SOFT, WARM = "#222222", "#00798c", "#d1495b", "#e8f3f5", "#fdf1d9"
plt.rcParams.update({"font.family": "Arial", "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.04})


def canvas(w, h, scale=10):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * scale)
    ax.set_ylim(0, h * scale)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def box(ax, x, y, w, h, text, fc=SOFT, ec=TEAL, fs=7, bold=False, rounding=0.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={rounding}", fc=fc, ec=ec, lw=0.9))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            weight="bold" if bold else "normal", linespacing=1.25)


def register(ax, x, y, w, h, text, fs=7):
    ax.add_patch(plt.Rectangle((x, y), w, h, fc="white", ec=INK, lw=0.9))
    ax.add_patch(Polygon([(x + w / 2 - 0.9, y), (x + w / 2, y + 1.3), (x + w / 2 + 0.9, y)], fill=False, ec=INK, lw=0.7))
    ax.text(x + w / 2, y + h / 2 + 0.4, text, ha="center", va="center", fontsize=fs)


def wire(ax, pts, color=INK, label=None, at=None, fs=6.2, head=True, ha="center", ls="-"):
    xs, ys = zip(*pts)
    if head:
        ax.plot(xs[:-1], ys[:-1], color=color, lw=0.9, ls=ls, solid_capstyle="butt")
        ax.annotate("", xy=pts[-1], xytext=pts[-2],
                    arrowprops=dict(arrowstyle="-|>", lw=0.9, color=color, mutation_scale=7, shrinkA=0, shrinkB=0, ls=ls))
    else:
        ax.plot(xs, ys, color=color, lw=0.9, ls=ls)
    if label:
        ax.text(*at, label, ha=ha, va="center", fontsize=fs, color=color)


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name)
    plt.close(fig)
    print(name)


def mac_architecture():
    fig, ax = canvas(7.1, 2.75)
    for x, w, t in ((10, 11.5, "Stage 1: operands"), (22.5, 14, "Stage 2: multiply"), (37.5, 15, "Stage 3: accumulate"),
                    (53.5, 11.5, "Output: requantise")):
        ax.add_patch(plt.Rectangle((x, 1.2), w, 25.4, fc="#fafafa", ec="#cfcfcf", lw=0.6, ls="--"))
        ax.text(x + w / 2, 25.2, t, ha="center", fontsize=6.8, weight="bold", color="#555555")
    register(ax, 12.5, 18, 6, 4.5, "a_r")
    register(ax, 12.5, 11, 6, 4.5, "b_r")
    wire(ax, [(4, 20.2), (12.5, 20.2)], label="a [DATA_W]", at=(4.9, 21.4))
    wire(ax, [(4, 13.2), (12.5, 13.2)], label="b [DATA_W]", at=(4.9, 14.4))
    ax.add_patch(plt.Circle((25.7, 16.8), 1.9, fc=SOFT, ec=TEAL, lw=0.9))
    ax.text(25.7, 16.7, "×", ha="center", va="center", fontsize=12)
    wire(ax, [(18.5, 20.2), (21.5, 20.2), (21.5, 17.6), (23.95, 17.6)])
    wire(ax, [(18.5, 13.2), (21.5, 13.2), (21.5, 16), (23.95, 16)])
    register(ax, 29.5, 14.5, 6, 4.6, "product")
    wire(ax, [(27.6, 16.8), (29.5, 16.8)])
    ax.add_patch(plt.Circle((41, 16.8), 1.9, fc=SOFT, ec=TEAL, lw=0.9))
    ax.text(41, 16.7, "+", ha="center", va="center", fontsize=12)
    wire(ax, [(35.5, 16.8), (39.1, 16.8)])
    ax.text(37.35, 18.5, "sign\next.", ha="center", va="center", fontsize=5.6)
    register(ax, 45, 14.5, 5.6, 4.6, "acc")
    wire(ax, [(42.9, 16.8), (45, 16.8)])
    box(ax, 41.3, 20.6, 6.8, 2.7, "0 if clear", fc=WARM, ec="#c98f1c", fs=6)
    wire(ax, [(50.6, 16.8), (51.9, 16.8), (51.9, 22), (48.1, 22)])
    wire(ax, [(41.3, 22), (40, 22), (40, 18.4)])
    box(ax, 55, 18.6, 8.5, 4.4, "round\n(ROUND_EN)", fs=6.2)
    box(ax, 55, 12.2, 8.5, 4.4, "shift by FRAC_W\nsat. (SAT_EN)", fs=6)
    wire(ax, [(51.9, 16.8), (53.2, 16.8), (53.2, 20.8), (55, 20.8)])
    wire(ax, [(59.25, 18.6), (59.25, 16.6)])
    ax.plot([56.2, 62.3], [17.6, 17.6], color=RED, lw=1.6, ls=(0, (2, 1)))
    ax.text(63, 17.8, "REQ_PIPE reg.", ha="left", va="center", fontsize=5.6, color=RED)
    wire(ax, [(63.5, 15.3), (70.5, 15.3)], label="y_out", at=(69, 16.3))
    wire(ax, [(63.5, 13.3), (70.5, 13.3)], label="overflow", at=(68, 12.2))
    wire(ax, [(51.9, 16.8), (51.9, 9.9), (70.5, 9.9)], label="acc_out [ACC_W]", at=(60.5, 8.9))
    for x in (12.5, 29.5, 45):
        register(ax, x, 3, 6, 3.6, "")
    for x, t in ((15.5, "v1, c1"), (32.5, "v2, c2"), (48, "v3")):
        ax.text(x, 5.3, t, ha="center", va="center", fontsize=6.2)
    wire(ax, [(4, 4.8), (12.5, 4.8)], label="valid_in, clear", at=(5.4, 6))
    wire(ax, [(18.5, 4.8), (29.5, 4.8)])
    wire(ax, [(35.5, 4.8), (45, 4.8)])
    wire(ax, [(51, 4.8), (70.5, 4.8)], label="valid_out", at=(60.5, 5.9))
    ax.add_patch(plt.Rectangle((11.6, 9.4), 40.9, 14.6, fill=False, ec=RED, lw=1, ls=(0, (4, 2))))
    ax.text(29.5, 10.5, "one DSP48E1 slice", ha="center", color=RED, fontsize=7, weight="bold")
    save(fig, "mac_architecture.png")


def fir_datapath():
    fig, ax = canvas(3.45, 3.5)
    box(ax, 1, 27.2, 7.6, 4, "sample_r", fs=6.5)
    box(ax, 11.6, 27.2, 13, 4, "16-word delay line", fs=6.5)
    box(ax, 11.6, 19.6, 13, 3.6, "16:1 tap select", fs=6.5)
    box(ax, 1, 19.6, 7.6, 3.6, "tap counter\n0–15", fs=6)
    box(ax, 1, 12, 7.6, 4.2, "coefficient\nROM 16 × W", fs=6, fc=WARM, ec="#c98f1c")
    box(ax, 12.4, 11, 11.4, 5.6, "fxp_mac\n(3-stage pipeline)", fs=7, bold=True)
    box(ax, 27, 12, 6.4, 3.6, "y_out reg", fs=6.2)
    wire(ax, [(4.8, 34.2), (4.8, 31.2)], label="sample_in", at=(5.5, 33.3), ha="left")
    wire(ax, [(8.6, 29.2), (11.6, 29.2)])
    wire(ax, [(18.1, 27.2), (18.1, 23.2)], label="16 × W", at=(18.7, 25.2), ha="left")
    wire(ax, [(8.6, 21.4), (11.6, 21.4)])
    wire(ax, [(4.8, 19.6), (4.8, 16.2)])
    wire(ax, [(18.1, 19.6), (18.1, 16.6)], label="a", at=(18.8, 18.2), ha="left")
    wire(ax, [(8.6, 13.8), (12.4, 13.8)], label="b", at=(10.4, 14.8))
    wire(ax, [(23.8, 13.8), (27, 13.8)])
    wire(ax, [(30.2, 12), (30.2, 9.6)], label="y_out, y_valid", at=(29.7, 8.8))
    ax.text(0.6, 8.6, "Control FSM", fontsize=6.8, weight="bold", color="#555555")
    xs = [0.6, 8.6, 17.4, 27]
    for x, w, t in zip(xs, (6, 6.8, 7.6, 6.6), ("IDLE", "LOAD\nSAMPLE", "MAC LOOP\n16 cycles", "OUTPUT")):
        box(ax, x, 3.4, w, 3.6, t, fs=5.8, fc="white", ec=INK, rounding=1.6)
    wire(ax, [(6.6, 5.2), (8.6, 5.2)])
    wire(ax, [(15.4, 5.2), (17.4, 5.2)])
    wire(ax, [(25, 5.2), (27, 5.2)])
    wire(ax, [(30.3, 3.4), (30.3, 1.4), (3.6, 1.4), (3.6, 3.4)])
    ax.text(17, 0.4, "last product accumulated", ha="center", fontsize=5.8)
    save(fig, "fir_datapath.png")


def verification_flow():
    fig, ax = canvas(7.1, 2.0)
    y, h = 11, 5.6
    items = [(0.5, 12, "gen_vectors.py\nseed 42", SOFT), (15.5, 11, "vectors/*.hex\nstimulus + expected", WARM),
             (29.5, 12.5, "Self-checking\ntestbench", SOFT), (45, 11, "RTL in\nVivado xsim", SOFT), (59, 11.5, "rtl_outputs/*.txt\nPASS / FAIL log", WARM)]
    for x, w, t, fc in items:
        box(ax, x, y, w, h, t, fc=fc, ec=TEAL if fc == SOFT else "#c98f1c", fs=6.8)
    for (x, w, *_), (x2, *_) in zip(items, items[1:]):
        wire(ax, [(x + w, y + h / 2), (x2, y + h / 2)])
    box(ax, 0.5, 2, 12, 5, "fxp_model.py\nbit-exact integer model", fs=6.4)
    wire(ax, [(6.5, 7), (6.5, 11)])
    box(ax, 45, 2, 11, 5, "Routed netlist\n+ SAIF activity", fs=6.4)
    wire(ax, [(50.5, 7), (50.5, 11)])
    box(ax, 59, 2, 11.5, 5, "analyze_errors.py\nMSE, SNR, max error", fs=6.4)
    wire(ax, [(64.75, 11), (64.75, 7)])
    box(ax, 15.5, 2, 11, 5, "float64 golden\n(NumPy)", fs=6.4)
    wire(ax, [(21, 2), (21, 0.7), (64.75, 0.7), (64.75, 2)])
    wire(ax, [(12.5, 4.5), (15.5, 4.5)], head=False, ls=":")
    ax.text(6.5, 18, "Software (Python)", ha="center", fontsize=7, weight="bold", color="#555555")
    ax.text(43, 18, "Hardware (Verilog)", ha="center", fontsize=7, weight="bold", color="#555555")
    ax.text(64.75, 18, "Comparison", ha="center", fontsize=7, weight="bold", color="#555555")
    save(fig, "verification_flow.png")


if __name__ == "__main__":
    mac_architecture()
    fir_datapath()
    verification_flow()
