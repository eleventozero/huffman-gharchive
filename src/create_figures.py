#!/usr/bin/env python3
"""Create grayscale, publication-sized figures from measured CSV results."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "results" / "measurements.csv"
OUT = ROOT / "figures"


def load_rows() -> list[dict[str, str]]:
    with INPUT.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    if len(rows) != 4:
        raise ValueError(f"expected four measured rows, got {len(rows)}")
    return rows


def save(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(OUT / f"{stem}.png", dpi=600, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 7, "axes.linewidth": 0.6,
                         "pdf.fonttype": 42, "ps.fonttype": 42})
    labels = ["1 KiB", "1 MiB", "100 MiB", "Full day"]
    counts = np.asarray([[float(row["input_bytes"]) * float(row["redundancy_bits_per_byte"]) / 8.0,
                          268.0, float(row["padding_bits"]) / 8.0] for row in rows])
    total = np.asarray([float(row["difference_bytes"]) for row in rows])
    if not np.allclose(counts.sum(axis=1), total, rtol=0, atol=1e-7):
        raise ValueError("measured cost components do not sum to file-size differences")
    shares = 100.0 * counts / total[:, None]
    fig, axis = plt.subplots(figsize=(3.45, 2.35))
    left = np.zeros(len(rows))
    styles = [("Coding redundancy", "0.28", "///"), ("Fixed metadata (268 B)", "0.68", "\\\\"), ("Padding", "0.88", "...")]
    for column, (name, gray, hatch) in enumerate(styles):
        axis.barh(labels, shares[:, column], left=left, color=gray, edgecolor="black",
                  linewidth=0.45, hatch=hatch, label=name)
        left += shares[:, column]
    axis.set_xlim(0, 100)
    axis.set_xlabel("Share of HUF1 file-size difference, percent")
    axis.invert_yaxis()
    axis.grid(axis="x", color="0.82", linewidth=0.45)
    axis.set_axisbelow(True)
    axis.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=1, frameon=False)
    fig.tight_layout(pad=0.55)
    save(fig, "storage_difference_components")

    sizes = np.asarray([int(row["input_bytes"]) for row in rows], dtype=np.float64)
    deviations = np.asarray([float(row["relative_deviation_percent"]) for row in rows])
    fig, axis = plt.subplots(figsize=(3.45, 2.35))
    axis.plot(sizes, deviations, color="0.2", marker="o", markersize=3.5,
              markerfacecolor="white", markeredgecolor="black", linewidth=0.8)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_ylim(0.1, 60)
    axis.set_xlabel("Input prefix size (bytes, logarithmic scale)")
    axis.set_ylabel("Relative deviation from entropy estimate (%)")
    axis.grid(True, which="major", color="0.82", linewidth=0.45)
    axis.set_axisbelow(True)
    offsets = [(3, 5), (3, 5), (-42, 8), (-42, -18)]
    for x, y, label, offset in zip(sizes, deviations, labels, offsets, strict=True):
        axis.annotate(label, (x, y), xytext=offset, textcoords="offset points", fontsize=6)
    fig.tight_layout(pad=0.55)
    save(fig, "relative_deviation_by_prefix_size")


if __name__ == "__main__":
    main()
