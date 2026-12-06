"""Redraw the analytical figures in the source manuscript's graphics style."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


INK = "#233346"
PURPLE = "#674794"
BLUE = "#226b90"
GRID = "#dce5ef"
COLORS = ["#ad607d", "#768398", "#23486c", "#377ca0", "#8b7a4c",
          "#288a80", "#69788d", "#985631", "#73539f"]
DSTYLE = ["--", ":", "-", "--", "--", "-.", ":", "-.", "-"]
MARKERS = ["s", "o", "o", "^", ">", "h", "v", "D", "D"]
SHADE = LinearSegmentedColormap.from_list("blue_purple", ["#39789b", "#eff6f9", "#faf9fb", "#d8c8e8", "#654489"])
D_PALETTE = ["#39789b", "#41947f", "#b88256", "#8564aa", "#ab6386"]
LABELS = {
    "transport_airports_per_10000_km2": ("A1", "Active transport-airport density"),
    "passengers_per_resident": ("A2", "Airport throughput per resident"),
    "rd_gdp_pct": ("B1", "R&D / GDP"),
    "inventions_per_10000": ("B2", "Invention grants per 10,000 residents"),
    "technology_market_gdp_pct": ("B3", "Technology transactions / GDP"),
    "uas_degree_approvals_cumulative_per_million": ("B4", "UAS degree approvals per million"),
    "real_retail_per_resident": ("C1", "Real retail sales per resident"),
    "fiscal_st_pct": ("D1", "S&T budget share"),
    "broadband_per_100": ("E1", "Fixed broadband per 100 residents"),
    "mobile_per_100": ("E2", "Mobile subscriptions per 100 residents"),
    "optical_cable_km_per_km2": ("E3", "Optical cable per km²"),
}
ALIASES = ["A  Aviation\nand connectivity", "B  Innovation", "C  Market", "D  Public\ncommitment",
           "E  Digital\ncontext"]
YEARTICKS = [2010, 2014, 2017, 2021, 2024]


def settings():
    plt.rcdefaults()
    plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 9, "pdf.fonttype": 42,
                         "svg.hashsalt": "readiness-2010-2024", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#68788a",
                         "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                         "text.color": INK, "axes.titleweight": "semibold",
                         "axes.titlesize": 10, "axes.titlelocation": "left"})


def store(fig, folder, name):
    fig.savefig(folder/f"{name}.pdf", bbox_inches="tight", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(folder/f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    fig.savefig(folder/f"{name}.png", bbox_inches="tight", dpi=250)
    plt.close(fig)


def grid(ax, y=True):
    ax.set_axisbelow(True)
    ax.grid(axis="y" if y else "both", color=GRID, ls=":", lw=.7)


def correlations_figure(raw, meta, names, folder):
    order = [col for name in names for col in meta.index[meta.domain.eq(name)]]
    corr = raw[order].corr().to_numpy()
    fig, ax = plt.subplots(figsize=(9.2, 5.2), layout="constrained")
    ax.set_aspect("equal")
    masked = np.ma.masked_where(np.triu(np.ones_like(corr), k=1), corr)
    cmap = SHADE.copy()
    cmap.set_bad("white")
    plot = ax.imshow(masked, cmap=cmap, vmin=-1, vmax=1, interpolation="none")
    ax.set_xticks(range(len(order)), [LABELS[c][0] for c in order])
    ax.set_yticks(range(len(order)), [f"{LABELS[c][0]}  {LABELS[c][1]}" for c in order], fontsize=8)
    for i in range(len(order)):
        for j in range(i+1):
            v = corr[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if abs(v) >= .72 else INK)
    end = 0
    for name, color in zip(names, D_PALETTE):
        start, end = end, end + int(meta.domain.eq(name).sum())
        ax.plot([start-.5, end-.5, end-.5], [start-.5, start-.5, end-.5], color=color, lw=.9)
        for index in range(start, end):
            ax.get_yticklabels()[index].set_color(color)
        ax.plot([], [], color=color, label=name, lw=4, solid_capstyle="butt")
    ax.legend(loc="upper left", bbox_to_anchor=(.45, 1.035), frameon=False, fontsize=8)
    ax.tick_params(length=0)
    for edge in ax.spines.values():
        edge.set_visible(False)
    cax = ax.inset_axes([.60, .62, .35, .025])
    bar = fig.colorbar(plot, cax=cax, orientation="horizontal", ticks=[-1, -.5, 0, .5, 1])
    bar.set_label("Pooled Pearson correlation", size=8)
    bar.ax.tick_params(labelsize=7)
    store(fig, folder, "fig03_correlations")


def trajectories(scores, folder):
    fig, axes = plt.subplots(1, 2, figsize=(10.3, 4.05))
    for ax, col, title, label in zip(axes, ("score", "rank"),
                                    ("a  Fixed-scale readiness", "b  Annual peer position"),
                                    ("Readiness score", "Rank")):
        for i, (region, panel) in enumerate(scores.reset_index().groupby("region")):
            ax.plot(panel.year, panel[col], DSTYLE[i], label=region, color=COLORS[i],
                    marker=MARKERS[i], ms=3, mfc="white", mew=.8, lw=1.35, markevery=[0, 4, 7, 11, 14])
        ax.set(title=title, xlabel="Year", xticks=YEARTICKS, ylabel=label, xlim=(2009.5, 2024.5))
        grid(ax)
    axes[0].set_ylim(bottom=0)
    axes[1].set(ylim=(9.45, .55), yticks=[1, 3, 5, 7, 9])
    h, labels = axes[0].get_legend_handles_labels()
    fig.legend(h, labels, loc="lower center", ncol=5, frameon=False, fontsize=8, bbox_to_anchor=(.52, -.04))
    fig.subplots_adjust(bottom=.23, wspace=.31)
    store(fig, folder, "fig04_trajectories")


def disparity(scores, annual, folder):
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 3.25), layout="constrained")
    left, right = axes
    left.plot(annual.year, annual.absolute_mean_pair_gap, color=PURPLE, marker="o", ms=4, mfc="white",
              lw=1.6, markevery=[0, 4, 7, 11, 14], label="Eleven-indicator benchmark")
    left.plot(annual.year, annual.parsimonious_absolute_mean_pair_gap, "--", color=BLUE, marker="s",
              ms=3.6, mfc="white", lw=1.35, markevery=[0, 4, 7, 11, 14], label="Eight-indicator comparison")
    left.set(title="a  Absolute dispersion", ylabel="Mean absolute pair gap")
    left.legend(frameon=False, fontsize=7.5)
    quartiles = scores.groupby(level="year").score.quantile([.25, .75]).unstack()
    right.fill_between(annual.year, quartiles[.25], quartiles[.75], color="#d8cbe9", alpha=.75,
                       label="Interquartile range")
    right.plot(annual.year, annual.mean_score, color=PURPLE, marker="o", ms=3.7, mfc="white",
               lw=1.6, markevery=[0, 4, 7, 11, 14], label="Case mean")
    right.set(title="b  Centre and middle spread", ylabel="Readiness score")
    right.legend(frameon=False, fontsize=7.5)
    for ax in axes:
        grid(ax, y=False)
        ax.set(xlabel="Year", xticks=YEARTICKS, ylim=(0, None))
    store(fig, folder, "fig05_disparity")


def rank_intervals(scores, mc, folder):
    frame = mc.merge(scores[["rank"]].reset_index(), on=["region", "year"], validate="one_to_one")
    order = frame.loc[frame.year.eq(2024)].sort_values("rank").region.tolist()
    frame["interval_width"] = frame.rank_p95 - frame.rank_p05
    fig, ax = plt.subplots(1, 3, figsize=(10.5, 3.4), layout="constrained",
                           gridspec_kw={"width_ratios":[1.25, 1.25, .96]})
    specifications = [("rank", "a  Benchmark rank", 1, 9, "Purples_r", "Rank (1 = highest)"),
                      ("interval_width", "b  Model rank spread", 0, 8, "Purples", "90% interval width")]
    for i, (col, title, lo, hi, palette, caption) in enumerate(specifications):
        panel = frame.pivot(index="region", columns="year", values=col).loc[order]
        heat = ax[i].imshow(panel, aspect="auto", cmap=palette, vmin=lo, vmax=hi)
        ax[i].set(title=title, xticks=[y-2010 for y in YEARTICKS], xticklabels=YEARTICKS,
                  yticks=range(len(order)), yticklabels=order if i == 0 else [], xlabel="Year")
        ax[i].tick_params(length=0)
        scale = fig.colorbar(heat, ax=ax[i], location="bottom", shrink=.85, pad=.14,
                             ticks=[lo, (lo+hi)//2, hi], aspect=27)
        scale.set_label(caption, size=8)
        scale.ax.tick_params(labelsize=7)
    last = frame.loc[frame.year.eq(2024)].set_index("region").loc[order]
    y = np.arange(len(order))
    ax[2].hlines(y, last.rank_p05, last.rank_p95, color="#9c7bbd", lw=2.7)
    ax[2].scatter(last.rank_median, y, s=17, facecolors="white", edgecolors=PURPLE, linewidths=.85, zorder=4)
    ax[2].set(title="c  Rank intervals, 2024", xticks=[1,3,5,7,9], xlim=(.65, 9.35),
              yticks=range(len(order)), yticklabels=[], ylim=(len(order)-.5, -.5), xlabel="Rank")
    grid(ax[2], y=False)
    store(fig, folder, "fig06_transitions")


def profiles(scores, names, folder):
    current = scores.xs(2024).sort_values("rank")
    deviation = current[names]-current[names].median()
    extent = max(.25, np.ceil(np.max(np.abs(deviation.to_numpy()))*10)/10)
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.3, 4.2), layout="constrained", sharey=True,
                                     gridspec_kw={"width_ratios":[2.8, 1]})
    p = left.imshow(deviation, vmin=-extent, vmax=extent, cmap=SHADE, aspect="auto")
    for row, values in enumerate(deviation.itertuples(index=False, name=None)):
        for col, v in enumerate(values):
            v = 0 if abs(v) < .005 else v
            left.text(col, row, f"{v:+.2f}" if v else "0.00", ha="center", va="center", fontsize=8,
                      color="white" if abs(v) > .72*extent else INK)
    left.set(title="a  Domain score minus peer median", xticks=range(len(names)), xticklabels=ALIASES)
    left.set_yticks(range(len(current)), current.index, fontsize=8.5)
    left.tick_params(length=0)
    bar = fig.colorbar(p, ax=left, location="bottom", pad=.11, aspect=35, shrink=.75,
                      ticks=[-extent, -extent/2, 0, extent/2, extent])
    bar.set_label("Domain score points", size=8)
    bar.ax.tick_params(labelsize=7)
    right.barh(np.arange(len(current)), current.score, height=.53, color="#e7dff1", edgecolor="#8d71b0",
               linewidth=.8)
    for y, score in enumerate(current.score):
        right.text(score+.012, y, f"{score:.3f}", va="center", fontsize=8)
    right.set(title="b  Benchmark score", xlabel="Readiness score", xlim=(0, max(current.score)+.105))
    right.tick_params(left=False, labelleft=False)
    grid(right, y=False)
    store(fig, folder, "fig07_profiles")


def contrasts(pairs, examples, names, folder):
    panel = pairs.loc[pairs.year.eq(2024)]
    size = len(examples)
    fig, axes = plt.subplots(1, 1+size, figsize=(10.45, 3.35),
                             gridspec_kw={"width_ratios":[1.3] + [1]*size})
    fig.subplots_adjust(left=.075, right=.99, bottom=.185, top=.895, wspace=.34)
    axes = np.ravel(axes)
    ax = axes[0]
    upper = max(.23, panel.gross_distance.max()+.025)
    ax.fill_between([0, .05], [.10, .10], [upper, upper], color="#e9ddf2", label="Net ≤ .05, gross ≥ .10")
    ax.plot([0, upper], [0, upper], "--", lw=.8, color="#788b9d")
    ax.scatter(panel.net_gap, panel.gross_distance, s=20, c=BLUE, edgecolor="white", linewidth=.4)
    ax.set(xlabel="Absolute composite-score gap", ylabel="Gross domain distance",
           title="a  Pairwise contrasts, 2024", xlim=(0, upper), ylim=(0, upper))
    ax.legend(loc="upper center", bbox_to_anchor=(.47,.99), fontsize=6.8, frameon=False)
    grid(ax, y=False)
    characters = ["D", "s"]
    max_delta = max(.05, abs(examples[[f"contribution_{d}" for d in names]].to_numpy()).max() + .013)
    for i, (_, row) in enumerate(examples.iterrows(), 1):
        z = axes[i]
        ax.scatter(row.net_gap, row.gross_distance, s=45, marker=characters[i-1], facecolor=PURPLE,
                   edgecolor="white", linewidth=.6, zorder=4)
        domain_values = row[[f"contribution_{d}" for d in names]].to_numpy(float)
        z.barh(np.arange(len(names)), domain_values,
               color=[PURPLE if value >= 0 else BLUE for value in domain_values], height=.57)
        z.axvline(0, color="#7c8390", lw=.7)
        z.set(title=f"{chr(97+i)}  {row.region_i} − {row.region_j}", yticks=np.arange(len(names)),
              yticklabels=list("ABCDE"), ylim=(len(names)-.5, -.5), xlim=(-max_delta, max_delta),
              xlabel="Signed domain contribution")
        grid(z, y=False)
    store(fig, folder, "fig08_contrasts")


def figures(raw, meta, names, scores, annual, mc, pairs, examples, folder):
    settings()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    correlations_figure(raw, meta, names, folder)
    trajectories(scores, folder)
    disparity(scores, annual, folder)
    rank_intervals(scores, mc, folder)
    profiles(scores, names, folder)
    contrasts(pairs, examples, names, folder)
