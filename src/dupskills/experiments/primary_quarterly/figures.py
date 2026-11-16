"""Per-repository charts of clone counts by quarter with the adoption marked (FR-020).

Outputs are byte-stable across runs: fixed size and style, no timestamps in file metadata.
"""

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from dupskills.experiments.primary_quarterly.quarters import quarter_bounds, quarter_label  # noqa: E402

PANELS = [("n_clone_classes", "Clone classes"), ("clone_ratio", "Clone ratio (cloned / total LOC)")]


def adoption_position(quarters: list[str], adoption_utc: str) -> float | None:
    """x position of the adoption: quarter index k is that quarter's end; inside quarter k the
    position goes from k - 1 (previous quarter end) to k."""
    if not adoption_utc:
        return None
    when = datetime.fromisoformat(adoption_utc)
    label = quarter_label(when)
    if label not in quarters:
        return None
    start, end = quarter_bounds(label)
    fraction = (when - start).total_seconds() / (end - start).total_seconds()
    return quarters.index(label) - 1 + fraction


def plot_repository(group: pd.DataFrame, out_dir: Path, slug: str) -> list[Path]:
    group = group.sort_values("quarter")
    quarters = list(group["quarter"])
    x = list(range(len(quarters)))
    position = adoption_position(quarters, group["adoption_committed_at_utc"].iloc[0])

    plt.rcdefaults()
    fig, axes = plt.subplots(2, 1, figsize=(7, 5), sharex=True, dpi=100)
    for ax, (column, title) in zip(axes, PANELS, strict=True):
        values = pd.to_numeric(group[column], errors="coerce")
        shown = group["status"] != "no_version"
        ax.plot(
            [i for i, s in zip(x, shown, strict=True) if s],
            values[shown.to_numpy()],
            color="#3b6ea5",
            linewidth=1.5,
        )
        carried = group["carried_forward"].astype(str) == "True"
        solid = shown & ~carried
        ax.scatter(
            [i for i, s in zip(x, solid, strict=True) if s],
            values[solid.to_numpy()],
            color="#3b6ea5",
            zorder=3,
            s=28,
        )
        ax.scatter(
            [i for i, s in zip(x, carried, strict=True) if s],
            values[carried.to_numpy()],
            facecolors="white",
            edgecolors="#3b6ea5",
            zorder=3,
            s=28,
        )
        if position is not None:
            ax.axvline(position, color="#c0504d", linestyle="--", linewidth=1.2)
        ax.set_ylabel(title, fontsize=8)
        ax.grid(axis="y", color="#dddddd", linewidth=0.6)
    axes[0].yaxis.set_major_locator(MaxNLocator(integer=True))
    axes[-1].set_xticks(x, quarters, fontsize=8)
    axes[0].set_title(
        f"{group['repo_full_name'].iloc[0]} (dashed: primary skill adoption; "
        "hollow: quarter without commits)",
        fontsize=9,
    )
    fig.tight_layout()

    out_dir.mkdir(parents=True, exist_ok=True)
    pdf, png = out_dir / f"{slug}.pdf", out_dir / f"{slug}.png"
    fig.savefig(
        pdf, metadata={"CreationDate": None, "ModDate": None, "Producer": None, "Creator": None}
    )
    fig.savefig(png, metadata={"Software": None})
    plt.close(fig)
    return [pdf, png]
