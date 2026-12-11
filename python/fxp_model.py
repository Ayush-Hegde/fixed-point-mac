import numpy as np

CONFIGS = {
    "C1": {"W": 8, "n": 7, "acc_w": 20},
    "C2": {"W": 16, "n": 15, "acc_w": 36},
}
TAPS = 16


def to_fixed(x, W, n):
    q = np.round(np.asarray(x, dtype=np.float64) * 2.0**n)
    return np.clip(q, -(2 ** (W - 1)), 2 ** (W - 1) - 1).astype(np.int64)


def to_float(q, n):
    return np.asarray(q, dtype=np.float64) / 2.0**n


def wrap(value, width):
    value = int(value) & ((1 << width) - 1)
    return value - (1 << width) if value >> (width - 1) else value


def requantize(acc, W, n, round_en=1, sat_en=1):
    shifted = (int(acc) + ((1 << (n - 1)) if round_en else 0)) >> n
    hi, lo = (1 << (W - 1)) - 1, -(1 << (W - 1))
    overflow = int(shifted > hi or shifted < lo)
    if sat_en:
        return min(max(shifted, lo), hi), overflow
    return wrap(shifted, W), overflow


def fxp_mac(a_list, b_list, W, n, acc_w, round_en=1, sat_en=1):
    acc = 0
    for a, b in zip(a_list, b_list):
        acc = wrap(acc + int(a) * int(b), acc_w)
    y, overflow = requantize(acc, W, n, round_en, sat_en)
    return acc, y, overflow


def float_mac(a, b):
    return float(np.dot(np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)))


def fxp_fir(x, h, W, n, acc_w, round_en=1, sat_en=1):
    line = [0] * len(h)
    out, ovf = [], 0
    for sample in x:
        line = [int(sample)] + line[:-1]
        _, y, o = fxp_mac(line, h, W, n, acc_w, round_en, sat_en)
        out.append(y)
        ovf += o
    return np.array(out, dtype=np.int64), ovf


def float_fir(x, h):
    return np.convolve(x, h)[: len(x)]


def self_check():
    q7 = CONFIGS["C1"]
    half = int(to_fixed(0.5, 8, 7))
    cases = [
        ("0.5 x 0.5", [half], [half], (4096, 32, 0)),
        ("-1 x -1 saturates", [-128], [-128], (16384, 127, 1)),
        ("-1 x max", [-128], [127], (-16256, -127, 0)),
        ("half LSB rounds up", [8], [8], (64, 1, 0)),
    ]
    for name, a, b, want in cases:
        got = fxp_mac(a, b, q7["W"], q7["n"], q7["acc_w"])
        print(f"{name:20s} acc={got[0]:6d} y={got[1]:4d} ovf={got[2]} {'ok' if got == want else 'MISMATCH'}")
        assert got == want


if __name__ == "__main__":
    self_check()
