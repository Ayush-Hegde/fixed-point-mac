# Fixed-Point MAC Unit for DSP and TinyML Workloads

Project P25, System on Chip (EC374TFD) Experiential Learning, RV College of Engineering

Team: Dhanishta Nathan, Ayush Hegde (team leader), Aashrith A Rao  
Guide: Dr Soumya K B

This is a multiply-accumulate unit in Verilog whose word length, binary point, accumulator width, rounding and saturation are parameters. It is checked bit by bit against a Python model, used inside a 16-tap FIR filter, and compared with a non-pipelined MAC on a Zynq XC7Z020.

![Architecture of the three-stage MAC](docs/mac_architecture.png)

## Motivation

A filter output and a neuron are both a sum of products, so DSP and TinyML hardware spends most of its effort on one operation. Doing it with 8-bit or 16-bit integers takes much less energy than floating point. The price is that range, rounding and overflow have to be handled on purpose. This project measures what those choices cost.

## Results

| Design | Format | Latency (cycles) | LUT | FF | DSP | Fmax (MHz) | Dynamic power (mW) |
|---|---|---|---|---|---|---|---|
| Baseline | Q1.7 | 1 | 14 | 1 | 1 | 201.1 | 0.93 |
| Proposed | Q1.7 | 3 | 14 | 4 | 1 | 226.5 | 0.95 |
| Proposed, `REQ_PIPE=1` | Q1.7 | 4 | 11 | 39 | 1 | 367.6 | 1.55 |
| Proposed, no DSP | Q1.7 | 3 | 94 | 57 | 0 | 166.9 | 3.08 |
| Baseline | Q1.15 | 1 | 22 | 1 | 1 | 200.5 | 1.20 |
| Proposed | Q1.15 | 3 | 22 | 4 | 1 | 211.3 | 1.20 |
| Proposed, `REQ_PIPE=1` | Q1.15 | 4 | 22 | 63 | 1 | 355.8 | 2.15 |
| Proposed, no DSP | Q1.15 | 3 | 323 | 105 | 0 | 108.7 | 10.16 |
| 16-tap FIR | Q1.7 | 21 | 57 | 157 | 1 | 232.4 | 2.23 |
| 16-tap FIR | Q1.15 | 21 | 101 | 301 | 1 | 203.2 | 4.04 |

The three-stage MAC clocks 12.6% (Q1.7) and 5.4% (Q1.15) faster than the baseline. The requantiser is what holds it back, and a register inside it (`REQ_PIPE=1`) raises the gain to 82.8% and 77.5% for 66% and 79% more energy per MAC.

![Fmax, LUTs and energy of the MAC variants](docs/implementation_comparison.png)

Fmax is the fastest clock that met timing after place and route. Dynamic power is at 100 MHz, using switching activity recorded from the routed netlist. Resources are for the unit on its own.

The FIR output SNR against float64 is 36.76 dB for Q1.7 and 87.01 dB for Q1.15. All 16 RTL runs and all 10 routed-netlist runs match the expected outputs.

## Tools used

| Tool | Version | Used for |
|---|---|---|
| AMD Vivado (with xsim) | 2023.2 | Simulation, synthesis, place and route, timing, power |
| Python | 3.10.10 | Reference model and analysis |
| NumPy | 1.26.4 | Float64 reference, vectors |
| SciPy | 1.15.3 | FIR design, frequency response |
| Matplotlib | 3.10.6 | Plots and diagrams |
| Microsoft Word, PowerPoint | 2021 | Paper and slides |

Target FPGA: xc7z020clg400-1 (the part on the PYNQ-Z2). No board or instrument is needed.

## Folders

```
rtl/          fxp_mac.v         three-stage MAC
              requantizer.v     rounding, shift and saturation
              mac_baseline.v    single-cycle MAC used for comparison
              fir_filter.v      16-tap FIR built around fxp_mac
              mac_harness.v     input and output registers for timing runs
tb/           self-checking testbenches for the MAC and the FIR
constraints/  clock constraint
python/       reference model, vector generator, analysis, plots, diagrams
scripts/      run_sim.tcl, run_synth.tcl, export_schematic.tcl, run_demo.ps1
docs/         figures shown in this README
vectors/      generated stimulus and expected outputs
results/      created by the scripts
```

## MAC parameters

| Parameter | Meaning | Q1.7 (C1) | Q1.15 (C2) |
|---|---|---|---|
| `DATA_W` | Operand and output width | 8 | 16 |
| `FRAC_W` | Fraction bits | 7 | 15 |
| `ACC_W` | Accumulator width, 2·DATA_W + 4 guard bits | 20 | 36 |
| `ROUND_EN` | 1 rounds half up, 0 truncates | 1 | 1 |
| `SAT_EN` | 1 saturates, 0 wraps | 1 | 1 |
| `REQ_PIPE` | 1 adds a register inside the requantiser | 0 | 0 |

Latency is 3 cycles, or 4 with `REQ_PIPE=1`. One operand pair is accepted per cycle. `clear` is sampled with the operands: together with `valid_in` it starts a new sum from that product, and on its own it sets the accumulator to zero. `overflow` goes high whenever the rounded result does not fit in `DATA_W` bits.

## Run the demo

In PowerShell, from this folder:

```powershell
pip install -r requirements.txt
.\scripts\run_demo.ps1
```

If Vivado is installed somewhere else, pass its path with `-Vivado "D:\Xilinx\Vivado\2023.2\bin\vivado.bat"`. The demo takes about three minutes. It generates the vectors, runs all 16 simulations, checks the outputs in Python and draws the plots.

## Reproduce every result

Run these from this folder, in order.

1. `pip install -r requirements.txt`
2. `python python/gen_vectors.py` writes `vectors/` (seed 42).
3. `vivado -mode batch -source scripts/run_sim.tcl` simulates the MAC, the baseline and the FIR. Expect `TEST PASSED: 2161/2161` for every MAC run and `TEST PASSED: 1024/1024` for every FIR run. Logs go to `results/sim_logs/`.
4. `python python/analyze_errors.py` compares the RTL outputs with the model and with float64, and writes `results/error_analysis/metrics.csv`.
5. `vivado -mode batch -source scripts/run_synth.tcl` implements ten designs, simulates each routed netlist, estimates power and searches for Fmax. Reports go to `results/reports/`. It takes over an hour. To run a subset, use `set only {mac_C1 base_C1}` in the Tcl console before sourcing the script.
6. `python python/summarize.py` collects the reports into `results/error_analysis/summary.csv`.
7. `python python/plot_results.py` and `python python/draw_diagrams.py` draw the figures.
8. `vivado -mode batch -source scripts/export_schematic.tcl` exports the routed schematic of the Q1.15 MAC as a PDF.

## Where each figure and table comes from

| Paper item | File | Made by |
|---|---|---|
| Fig. 1, 2, 3 | `results/diagrams/*.png` | `draw_diagrams.py` |
| Fig. 4, 5 | `results/waveforms/mac_C1.png`, `fir_C2.png` | `run_sim.tcl`, `plot_results.py` |
| Fig. 6 | `rounding_vs_truncation.png` | `plot_results.py` |
| Fig. 7 | `fir_output_overlay.png` | `plot_results.py` |
| Fig. 8 | `error_histogram.png` | `plot_results.py` |
| Fig. 9 | `snr_vs_wordlength.png` | `analyze_errors.py`, `plot_results.py` |
| Fig. 10 | `frequency_response.png` | `plot_results.py` |
| Fig. 11 | `implementation_comparison.png` | `run_synth.tcl`, `summarize.py`, `plot_results.py` |
| Fig. 12 | `mac_C2_schematic.pdf`, saved as PNG | `export_schematic.tcl` |
| Table V | `metrics.csv` | `analyze_errors.py` |
| Table VI | `summary.csv` | `run_synth.tcl`, `summarize.py` |
