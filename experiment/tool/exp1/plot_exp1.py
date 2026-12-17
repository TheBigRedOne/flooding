#!/usr/bin/env python3
"""Exp1 sensitivity figures. Reads existing analysis CSVs only."""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from experiment.tool.exp1.run_sensitivity_analysis import STUDIES, pooled_event_summary

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "extended" / "exp1"

PRIMARY_FIELDS = {
    "sync-delay": (
        ("service_path_lsa_lead_ms", "Service-path LSA lead (ms)"),
        ("service_path_fib_convergence_ms", "Service-path FIB convergence time (ms)"),
        ("network_fib_convergence_ms", "Network-wide FIB convergence time (ms)"),
    ),
    "verification-timeout": (
        ("topology_update_latency_ms", "Complete mobility-topology update latency (ms)"),
        ("service_path_fib_convergence_ms", "Service-path FIB convergence time (ms)"),
        ("network_fib_convergence_ms", "Network-wide FIB convergence time (ms)"),
    ),
}

PAPER_FIGURES = {
    "sync-delay": RESULTS / "exp1_sync_delay_sensitivity.pdf",
    "verification-timeout": RESULTS / "exp1_verification_timeout_sensitivity.pdf",
}

# Individual paper panels. The combined PDFs above remain diagnostic outputs.
PAPER_PANEL_FILES = {
    "sync-delay": (
        "exp1_sync_delay_lsa_lead.pdf",
        "exp1_sync_delay_service_path_fib.pdf",
        "exp1_sync_delay_network_fib.pdf",
    ),
    "verification-timeout": (
        "exp1_verification_timeout_topology_update.pdf",
        "exp1_verification_timeout_service_path_fib.pdf",
        "exp1_verification_timeout_network_fib.pdf",
    ),
}

PAPER_PANEL_YLABELS = {
    "sync-delay": (
        "LSA lead (ms)",
        "Service-path\nFIB (ms)",
        "Network-wide\nFIB (ms)",
    ),
    "verification-timeout": (
        "Topology update\nlatency (ms)",
        "Service-path FIB\nconvergence (ms)",
        "Network-wide FIB\nconvergence (ms)",
    ),
}

PAPER_XLABEL = {
    "sync-delay": "Sync publication delay (s)",
    "verification-timeout": "Verification timeout (ms)",
}

PAPER_PANELS = {
    "sync-delay": (
        ("service_path_lsa_lead_ms", "Service-Path LSA Lead"),
        ("service_path_fib_convergence_ms", "Service-Path FIB Convergence"),
        ("network_fib_convergence_ms", "Network-Wide FIB Convergence"),
    ),
    "verification-timeout": (
        ("topology_update_latency_ms", "Complete Mobility-Topology Update Latency"),
        ("service_path_fib_convergence_ms", "Service-Path FIB Convergence"),
        ("network_fib_convergence_ms", "Network-Wide FIB Convergence"),
    ),
}


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _event_csvs() -> Dict[str, Path]:
    return {
        "sync-delay": RESULTS / "sync-delay" / "sensitivity_events.csv",
        "verification-timeout": RESULTS / "verification-timeout" / "sensitivity_events.csv",
    }


def _load_event_tables() -> Dict[str, List[Dict[str, str]]]:
    sources = _event_csvs()
    missing = [path for path in sources.values() if not path.is_file()]
    if missing:
        detail = "\n".join(f"required sensitivity CSV missing: {path}" for path in missing)
        raise SystemExit(detail)
    return {study: _read_csv(path) for study, path in sources.items()}


def _parameter_positions(cells: Sequence[Tuple[str, str]]) -> List[float]:
    """Actual numeric parameter values, in the tested order."""
    return [float(parameter) for _cell, parameter in cells]


def _range_cap(x: float, y: float, log_x: bool) -> Tuple[List[float], List[float]]:
    if log_x:
        factor = 10 ** 0.02
        return [x / factor, x * factor], [y, y]
    return [x - 0.08, x + 0.08], [y, y]


def _draw_parameter_panel(
    axis: Any,
    rows: Sequence[Mapping[str, object]],
    cells: Sequence[Tuple[str, str]],
    field: str,
    title: str,
    xlabel: str,
    log_x: bool,
) -> None:
    """Pooled median trend with the observed numeric min–max range."""
    positions = _parameter_positions(cells)
    previous_index: Optional[int] = None
    previous_x = 0.0
    previous_median = 0.0
    range_drawn = False
    median_drawn = False
    for index, ((cell, _parameter), x) in enumerate(zip(cells, positions)):
        selected = [row for row in rows if str(row["cell"]) == cell]
        summary = pooled_event_summary(selected, field)
        if summary["numeric_n"] == 0:
            previous_index = None
            continue
        minimum = float(summary["minimum"])
        maximum = float(summary["maximum"])
        median = float(summary["median"])
        range_line, = axis.plot(
            [x, x], [minimum, maximum], color="0.45", linewidth=0.9, zorder=2,
            label="Observed numeric range" if not range_drawn else None,
        )
        range_drawn = True
        for endpoint in (minimum, maximum):
            cap_x, cap_y = _range_cap(x, endpoint, log_x)
            axis.plot(cap_x, cap_y, color="0.45", linewidth=0.9, zorder=2)
        if previous_index is not None and index == previous_index + 1:
            axis.plot(
                [previous_x, x], [previous_median, median],
                color="black", linewidth=1.5, zorder=3,
            )
        axis.plot(
            [x], [median], linestyle="None", marker="o", color="black",
            markersize=5.5, zorder=4,
            label="Pooled median" if not median_drawn else None,
        )
        range_line.set_zorder(2)
        median_drawn = True
        previous_index = index
        previous_x = x
        previous_median = median
    tick_labels = [parameter for _cell, parameter in cells]
    if log_x:
        from matplotlib.ticker import FixedFormatter, FixedLocator, NullFormatter
        axis.set_xscale("log")
        axis.xaxis.set_major_locator(FixedLocator(positions))
        axis.xaxis.set_major_formatter(FixedFormatter(tick_labels))
        axis.xaxis.set_minor_formatter(NullFormatter())
    else:
        axis.set_xticks(positions)
        axis.set_xticklabels(tick_labels)
    axis.set_title(title, loc="left", fontsize=9)
    axis.set_xlabel(xlabel)
    axis.set_ylabel("Time (ms)")
    axis.grid(True, axis="y", linestyle="--", alpha=0.6)
    axis.set_axisbelow(True)


def _plot(path: Path, rows: Sequence[Mapping[str, object]], cells: Sequence[Tuple[str, str]], field: str, ylabel: str, xlabel: str, log_x: bool) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    path.parent.mkdir(parents=True, exist_ok=True)
    figure, axis = plt.subplots(figsize=(6.2, 4.2))
    _draw_parameter_panel(axis, rows, cells, field, ylabel, xlabel, log_x)
    axis.set_title("")
    axis.set_ylabel(ylabel)
    figure.tight_layout()
    figure.savefig(path)
    plt.close(figure)


def plot_production_figure(path: Path, study: str, rows: Sequence[Mapping[str, object]]) -> None:
    """Three-panel pooled median trend with the observed numeric range."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    path.parent.mkdir(parents=True, exist_ok=True)
    # Double-column figure* at \textwidth. Height is kept near the Figure 6 row.
    figure, axes = plt.subplots(1, 3, figsize=(7.14, 1.72))
    log_x = study == "verification-timeout"
    letters = "abc"
    panel_ylabels = {
        "sync-delay": (
            "LSA lead (ms)",
            "Service-path\nFIB (ms)",
            "Network-wide\nFIB (ms)",
        ),
        "verification-timeout": (
            "Topology update\nlatency (ms)",
            "Service-path FIB\nconvergence (ms)",
            "Network-wide FIB\nconvergence (ms)",
        ),
    }
    for index, (axis, letter, (field, _title)) in enumerate(zip(axes, letters, PAPER_PANELS[study])):
        _draw_parameter_panel(
            axis, rows, STUDIES[study], field, f"({letter})", PAPER_XLABEL[study], log_x,
        )
        axis.set_title(f"({letter})", loc="left", fontsize=8, pad=1)
        axis.set_ylabel(panel_ylabels[study][index], fontsize=7)
        axis.set_xlabel(PAPER_XLABEL[study], fontsize=6.5)
        axis.tick_params(labelsize=7)
        axis.xaxis.labelpad = 1
        axis.yaxis.labelpad = 1
        low, high = axis.get_ylim()
        axis.set_ylim(low, high + (high - low) * 0.08)
    handles, labels = axes[0].get_legend_handles_labels()
    if handles:
        figure.legend(
            handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.01),
            ncol=2, frameon=False, fontsize=7, borderaxespad=0.0, columnspacing=1.0,
        )
    figure.subplots_adjust(left=0.075, right=0.995, bottom=0.27, top=0.76, wspace=0.42)
    figure.savefig(path)
    plt.close(figure)


def plot_paper_panels(output_dir: Path, study: str, rows: Sequence[Mapping[str, object]]) -> List[Path]:
    """Write one PDF per paper panel from an existing sensitivity table.

    This does not recompute medians or ranges. It uses pooled_event_summary
    on the supplied rows, which is the same summary drawn by the combined figure.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if study not in PAPER_PANEL_FILES:
        raise SystemExit(f"no paper panels for study {study}")
    output_dir.mkdir(parents=True, exist_ok=True)
    log_x = study == "verification-timeout"
    written: List[Path] = []
    for index, ((field, _title), filename) in enumerate(
        zip(PAPER_PANELS[study], PAPER_PANEL_FILES[study])
    ):
        figure, axis = plt.subplots(figsize=(2.23, 1.33))
        _draw_parameter_panel(
            axis, rows, STUDIES[study], field, "", PAPER_XLABEL[study], log_x,
        )
        axis.set_title("")
        axis.set_ylabel(PAPER_PANEL_YLABELS[study][index], fontsize=7)
        axis.set_xlabel(PAPER_XLABEL[study], fontsize=6.5)
        axis.tick_params(labelsize=7)
        axis.xaxis.labelpad = 1
        axis.yaxis.labelpad = 1
        low, high = axis.get_ylim()
        axis.set_ylim(low, high + (high - low) * 0.08)
        figure.subplots_adjust(left=0.38, right=0.98, bottom=0.32, top=0.96)
        path = output_dir / filename
        figure.savefig(path)
        plt.close(figure)
        written.append(path)
    return written


def plot_panels_from_csv(output_dir: Path) -> List[Path]:
    """Read the official sensitivity CSVs and write the six paper-panel PDFs."""
    written: List[Path] = []
    for study, rows in _load_event_tables().items():
        written.extend(plot_paper_panels(output_dir, study, rows))
    return written


def _field_figures(study: str) -> List[Tuple[str, str, Path]]:
    return [
        (field, ylabel, RESULTS / study / f"{field}.pdf")
        for field, ylabel in PRIMARY_FIELDS[study]
    ]


def diagnostic_figure_paths() -> List[Path]:
    paths: List[Path] = []
    for study in ("sync-delay", "verification-timeout"):
        paths.extend(path for _field, _ylabel, path in _field_figures(study))
        paths.append(PAPER_FIGURES[study])
    return paths


def plot_diagnostics_from_csv() -> List[Path]:
    """Write the combined and per-field figures from the official event tables."""
    tables = _load_event_tables()
    written: List[Path] = []
    for study in ("sync-delay", "verification-timeout"):
        rows = tables[study]
        cells = STUDIES[study]
        log_x = study == "verification-timeout"
        for field, ylabel, path in _field_figures(study):
            _plot(path, rows, cells, field, ylabel, PAPER_XLABEL[study], log_x)
            written.append(path)
        combined = PAPER_FIGURES[study]
        plot_production_figure(combined, study, rows)
        written.append(combined)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] == ["--diagnostics"]:
        if len(arguments) != 1:
            raise SystemExit("usage: plot_exp1.py --diagnostics")
        for path in plot_diagnostics_from_csv():
            print(f"wrote {path}")
        return 0
    if len(arguments) != 1:
        raise SystemExit("usage: plot_exp1.py OUTPUT_DIR | plot_exp1.py --diagnostics")
    for path in plot_panels_from_csv(Path(arguments[0])):
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
