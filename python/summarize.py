import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "results" / "reports"
OUT = ROOT / "results" / "error_analysis"
POWER_CLOCK_MHZ = 100.0

DESIGNS = {
    "base_C1": ("Baseline MAC", "Q1.7", 1, 1.0, "mac_baseline"),
    "base_C2": ("Baseline MAC", "Q1.15", 1, 1.0, "mac_baseline"),
    "mac_C1": ("Proposed MAC", "Q1.7", 3, 1.0, "mac_proposed"),
    "mac_C2": ("Proposed MAC", "Q1.15", 3, 1.0, "mac_proposed"),
    "mac_C1_pipe": ("Proposed MAC, REQ_PIPE", "Q1.7", 4, 1.0, "mac_pipelined"),
    "mac_C2_pipe": ("Proposed MAC, REQ_PIPE", "Q1.15", 4, 1.0, "mac_pipelined"),
    "mac_C1_lut": ("Proposed MAC, no DSP", "Q1.7", 3, 1.0, "mac_proposed"),
    "mac_C2_lut": ("Proposed MAC, no DSP", "Q1.15", 3, 1.0, "mac_proposed"),
    "fir_C1": ("16-tap FIR", "Q1.7", 21, 16 / 21, "fir16"),
    "fir_C2": ("16-tap FIR", "Q1.15", 21, 16 / 21, "fir16"),
}


def used(text, label):
    return int(re.search(rf"^\|\s*{label}\s*\|\s*(\d+)", text, re.M).group(1))


def dynamic_mw(path):
    total = 0.0
    for source in ET.parse(path).getroot().iter("SOURCE"):
        total += float(source.get("voltage")) * float(source.get("icc"))
    return total * 1000


def static_mw(path):
    return float(re.search(r"Device Static \(W\)\s*\|\s*([\d.]+)", path.read_text()).group(1)) * 1000


def main():
    with open(REP / "summary_fmax.csv") as f:
        timing = {r["design"]: r for r in csv.DictReader(f)}
    with open(OUT / "metrics.csv") as f:
        error = {(r["workload"], r["config"]): r for r in csv.DictReader(f) if r["mode"] == "round+sat"}
    rows = []
    for name, (label, fmt, latency, rate, workload) in DESIGNS.items():
        util = (REP / f"{name}_util.rpt").read_text()
        t = timing[name]
        e = error[(workload, "C1" if fmt == "Q1.7" else "C2")]
        fmax = float(t["fmax_mhz"])
        dyn = dynamic_mw(REP / f"{name}_power.xpe")
        rows.append({
            "design": name, "description": label, "format": fmt, "latency_cycles": latency,
            "mac_per_cycle": f"{rate:.3f}",
            "lut": used(util, r"Slice LUTs\*?"), "ff": used(util, "Slice Registers"),
            "dsp": used(util, "DSPs"), "bram": used(util, "Block RAM Tile"),
            "wns_100mhz_ns": t["nominal_wns_ns"], "best_period_ns": t["best_period_ns"], "fmax_mhz": f"{fmax:.1f}",
            "throughput_mmacs": f"{fmax * rate:.1f}", "latency_ns": f"{latency * 1000 / fmax:.1f}",
            "dynamic_mw_100mhz": f"{dyn:.3f}", "static_mw": f"{static_mw(REP / f'{name}_power.rpt'):.0f}",
            "energy_per_mac_pj": f"{dyn * 1000 / (POWER_CLOCK_MHZ * rate):.2f}",
            "mse": e["mse"], "snr_db": e["snr_db"], "max_err_lsb": e["max_err_lsb"],
            "netlist_sim": t["netlist_sim"],
        })
    with open(OUT / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(*r.values(), sep="  ")
    by = {r["design"]: r for r in rows}
    for tag in ("C1", "C2"):
        base = float(by[f"base_{tag}"]["fmax_mhz"])
        for name in (f"mac_{tag}", f"mac_{tag}_pipe"):
            print(f"{name}: Fmax {100 * (float(by[name]['fmax_mhz']) / base - 1):+.1f}% over baseline")


if __name__ == "__main__":
    main()
