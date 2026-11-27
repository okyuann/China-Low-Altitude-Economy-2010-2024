"""Editable scientific figures for the regional readiness analysis."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Rectangle
from matplotlib.ticker import FixedLocator, MaxNLocator
import numpy as np

from data_audit import DOMAINS

WIDTH = 7.26
INK, MUTED, GRID = "#222B38", "#535F6D", "#DCE3EC"
BLUE, PURPLE, SLATE = "#286D96", "#674599", "#48596B"
ICE, LILAC, PAPER = "#E6F3FA", "#EBE3F6", "#FFFFFF"
YEARS = [2010, 2014, 2017, 2021, 2024]
PALETTES = {
    "Guangdong": ("#19385B", "o", "-"),
    "Jiangsu": ("#286F9B", "^", "--"),
    "Shanghai": ("#237D75", "v", "-."),
    "Zhejiang": ("#7653A0", "D", "-"),
    "Beijing": ("#A25079", "s", "--"),
    "Sichuan": ("#995B32", "P", "-."),
    "Shaanxi": ("#526E86", "X", ":"),
    "Tianjin": ("#776B37", "<", "--"),
    "Chongqing": ("#596071", ">", ":"),
}
DESIGNS = {"A": (BLUE, "s", "--"), "B": (PURPLE, "o", "-"), "C": (SLATE, "^", ":")}
DOMAIN_LABELS = {
    "A": "Aviation and\nconnectivity", "B": "Innovation\nbase",
    "C": "Market\nbase", "D": "Public\ncommitment", "E": "Digital\ncontext",
}
DOMAIN_COLORS = {"A": "#337090", "B": "#327467", "C": "#8F5F32", "D": "#675493", "E": "#8C4C70"}
AVAILABLE_FONTS = {f.name for f in font_manager.fontManager.ttflist}
FONT = next(f for f in ("Arial", "Liberation Sans", "DejaVu Sans") if f in AVAILABLE_FONTS)
DIAGRAM_FONT = next(f for f in ("Times New Roman", "Liberation Serif", "DejaVu Serif") if f in AVAILABLE_FONTS)
DIVERGING = LinearSegmentedColormap.from_list(
    "ice_lavender", ["#3E78A2", "#C3DDEB", "#FAFBFD", "#E0CDEB", "#755395"])
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "lavender_counts", ["#F5F3FA", "#D3C4E8", "#705292"])

plt.rcParams.update({
    "font.family": FONT, "font.size": 6.6, "axes.labelsize": 6.8,
    "xtick.labelsize": 6.4, "ytick.labelsize": 6.4, "legend.fontsize": 6.5,
    "legend.labelcolor": INK, "text.color": INK, "axes.labelcolor": INK,
    "axes.edgecolor": MUTED, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": .6,
    "xtick.major.width": .55, "ytick.major.width": .55,
    "xtick.major.size": 2.7, "ytick.major.size": 2.7,
    "pdf.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "readiness-figures-v2",
})


def save(fig, directory, name):
    fig.savefig(directory / f"{name}.pdf", facecolor=PAPER, metadata={"CreationDate": None})
    fig.savefig(directory / f"{name}.svg", facecolor=PAPER, metadata={"Date": None})
    fig.savefig(directory / f"{name}.png", facecolor=PAPER, dpi=600)
    plt.close(fig)


def panel(ax, letter, title):
    ax.annotate(letter, (0, 1), xycoords="axes fraction", xytext=(0, 5),
                textcoords="offset points", ha="left", va="baseline", fontsize=8, fontweight="bold")
    ax.annotate(title, (0, 1), xycoords="axes fraction", xytext=(15, 5),
                textcoords="offset points", ha="left", va="baseline", fontsize=7, fontweight="bold")


def grid(ax, dimension="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=dimension, color=GRID, lw=.55, linestyle=(0, (3, 2)))


def diagram_axis(height):
    fig = plt.figure(figsize=(WIDTH, height))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_axis_off()
    return fig, ax


def diagram_title(ax, y, letter, label):
    ax.text(.024, y, f"({letter}) {label}", fontsize=8.2, fontweight="bold", va="center")


def arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", linewidth=.75, color=MUTED,
                                 mutation_scale=7.5, shrinkA=0, shrinkB=0))


def stem(ax, x0, x1, levels):
    ax.plot([x0, x0], [min(levels), max(levels)], color=MUTED, lw=.75)
    for y in levels:
        arrow(ax, (x0, y), (x1, y))


def module(ax, x, y, w, h, label, equation, fill=PAPER, equation_size=8.3):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=MUTED, linewidth=.58))
    ax.text(x + w / 2, y + h * .73, label, ha="center", va="center",
            fontsize=7.5, weight="bold")
    ax.text(x + w / 2, y + h * .30, equation, ha="center", va="center", fontsize=equation_size)


def bracket(ax, left, right, y, label):
    ax.plot([left, left, right, right], [y + .018, y, y, y + .018], color=MUTED, lw=.65)
    ax.text((left + right) / 2, y - .025, label, va="top", ha="center", fontsize=7.0)


@plt.rc_context({"font.family": DIAGRAM_FONT, "mathtext.fontset": "stix"})
def framework(directory):
    fig, ax = diagram_axis(2.46)
    diagram_title(ax, .966, "a", "Measurement and comparison structure")
    module(ax, .045, .610, .235, .155, "Historical panel", r"$\mathbf{X}=(x_{itj})$")
    module(ax, .367, .610, .226, .155, "Readiness profiles",
           r"$\left(D_{itd}\right)_{d\in\mathcal{D}},\ I_{it}$", ICE)
    arrow(ax, (.280, .6875), (.367, .6875))
    ax.text(.324, .728, r"$z_{itj}$", ha="center", va="center", fontsize=8)
    ax.plot([.593, .646], [.6875, .6875], color=MUTED, lw=.75)
    levels = [.8285, .6875, .5465]
    stem(ax, .646, .696, levels)
    outputs = [
        ("Trajectories and peer ranks", r"$I_{it},\ r_{it}$"),
        ("Dispersion and mobility", r"$G_t,\ A_t,\ \widehat{p}_{ab}$"),
        ("Capabilities and priorities", r"$H_{itd},\ \kappa_{ikt},\ d_i^{\ast}$"),
    ]
    for level, (heading, equation) in zip(levels, outputs, strict=True):
        module(ax, .696, level - .059, .266, .118, heading, equation, equation_size=8)

    ax.plot([.024, .975], [.453, .453], color=GRID, lw=.65)
    diagram_title(ax, .396, "b", "Sequence of analysis")
    starts = [.028, .1875, .347, .5065, .666, .8255]
    w, y, h = .146, .157, .151
    steps = [
        ("Audit", r"$x_{itj}$"),
        ("Scale", r"$z_{itj}$"),
        ("Aggregate", r"$D_{itd},\ I_{it}$"),
        ("Compare", r"$G_t,\ A_t,\ \widehat{p}_{ab}$"),
        ("Profile", r"$H_{itd},\ \kappa_{ikt}$"),
        ("Appraise", r"$d_i^{\ast}$"),
    ]
    for x, (heading, equation) in zip(starts, steps, strict=True):
        module(ax, x, y, w, h, heading, equation, LILAC if heading == "Appraise" else PAPER)
    for x0, x1 in zip(starts[:-1], starts[1:], strict=True):
        arrow(ax, (x0 + w, y + h / 2), (x1, y + h / 2))
    bracket(ax, starts[0], starts[2] + w, .101, "Measurement")
    bracket(ax, starts[3], starts[4] + w, .101, "Regional comparison")
    bracket(ax, starts[5], starts[5] + w, .101, "Pilot appraisal")
    save(fig, directory, "fig01_framework")


@plt.rc_context({"font.family": DIAGRAM_FONT, "mathtext.fontset": "stix"})
def procedure(directory):
    fig, ax = diagram_axis(2.60)
    diagram_title(ax, .964, "a", "Fixed-scale scoring")
    starts, w = [.026, .258, .501, .744], .211
    stages = [
        ("Orientation", r"$x_{itj}\longmapsto x_{itj}^{\ast}$"),
        ("Pooled normalization", r"$z_{itj}=\frac{x_{itj}^{\ast}-m_j}{M_j-m_j}$"),
        ("Domain score", r"$D_{itd}=\frac{1}{|J_d|}\sum_{j\in J_d} z_{itj}$"),
        ("Composite score", r"$I_{it}=\frac{1}{|\mathcal{D}|}\sum_{d\in\mathcal{D}}D_{itd}$"),
    ]
    y, h = .703, .186
    for j, (x, (heading, equation)) in enumerate(zip(starts, stages, strict=True)):
        module(ax, x, y, w, h, heading, equation, ICE if j == 1 else PAPER, equation_size=9)
    for x0, x1 in zip(starts[:-1], starts[1:], strict=True):
        arrow(ax, (x0 + w, y + h / 2), (x1, y + h / 2))
    bracket(ax, starts[0], starts[1] + w, .653, "Common historical reference")
    bracket(ax, starts[2], starts[3] + w, .653, "Equal weights within and across domains")
    ax.plot([.024, .975], [.563, .563], color=GRID, lw=.65)
    diagram_title(ax, .514, "b", "Disparity, mobility and profile diagnostics")
    module(ax, .035, .182, .175, .145, "Score panel", r"$I_{it},\ D_{itd}$", ICE)
    ys = [.4005, .2545, .1085]
    ax.plot([.210, .256], [.2545, .2545], color=MUTED, lw=.75)
    stem(ax, .256, .309, ys)
    branches = [
        ("Pair differences", r"$s_{ikt}=|I_{it}-I_{kt}|$",
         "Relative and absolute dispersion", r"$G_t,\ A_t$"),
        ("Fixed levels and annual ranks", r"$n_{ab}$",
         "Transition shares", r"$\widehat{p}_{ab}=n_{ab}/\sum_c n_{ac}$"),
        ("Peer-median gaps", r"$H_{itd}=D_{itd}-\mathrm{med}_{k}\,D_{ktd}$",
         "Priority and pairwise offset", r"$d_i^{\ast},\ \kappa_{ikt}$"),
    ]
    for y, (measure, formula, output, outcome) in zip(ys, branches, strict=True):
        module(ax, .309, y - .062, .283, .124, measure, formula, equation_size=8)
        module(ax, .649, y - .062, .313, .124, output, outcome, LILAC, equation_size=8)
        arrow(ax, (.592, y), (.649, y))
    save(fig, directory, "fig02_procedure")


def trajectories(result, directory):
    scores = result["scores"]
    ranks = scores.rank(axis=1, ascending=False).astype(int)
    panels = [("Fixed-scale readiness", "Readiness score", scores), ("Annual peer position", "Rank", ranks)]
    order = scores.loc[2024].sort_values(ascending=False).index
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.91))
    fig.subplots_adjust(left=.077, right=.979, bottom=.249, top=.897, wspace=.275)
    for i, (ax, (title, ylabel, data)) in enumerate(zip(axes, panels, strict=True)):
        for region in order:
            color, marker, linestyle = PALETTES[region]
            ax.plot(data.index, data[region], color=color, marker=marker, linestyle=linestyle,
                    markevery=[0, 4, 7, 11, 14], markersize=3.4, markeredgewidth=.48,
                    markeredgecolor=color, markerfacecolor=PAPER, lw=1.0, label=region)
        ax.set(xticks=YEARS, xlim=(2009.65, 2024.35), xlabel="Year", ylabel=ylabel)
        grid(ax)
        panel(ax, "ab"[i], title)
    axes[0].set(ylim=(0, .79), yticks=[0, .2, .4, .6, .8])
    axes[1].set(ylim=(9.35, .65), yticks=[1, 3, 6, 9])
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncols=5, frameon=False,
               bbox_to_anchor=(.52, .024), handlelength=2.1, columnspacing=1.4)
    save(fig, directory, "fig04_trajectories")


def gaps(result, directory):
    data = result["gini"].query("groups == 'Geographical cases'")
    core = data[data.design.eq("B")]
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 4.06))
    fig.subplots_adjust(left=.082, right=.976, bottom=.114, top=.868, wspace=.30, hspace=.58)
    panels = [
        ("Relative dispersion", "Gini coefficient", "gini", (.11, .37)),
        ("Absolute dispersion", "Mean absolute pair gap", "mean_distinct_pair_gap", (.045, .24)),
    ]
    for letter, ax, (title, ylabel, metric, limits) in zip("ab", axes[0], panels, strict=True):
        for design, (color, marker, style) in DESIGNS.items():
            rows = data[data.design.eq(design)]
            ax.plot(rows.year, rows[metric], color=color, marker=marker, ls=style, markevery=[0, 7, 14],
                    lw=1.35 if design == "B" else .95, markersize=4.0, markeredgewidth=.5,
                    markeredgecolor=color, markerfacecolor=PAPER, label={"A": "A · Archive", "B": "B · Core", "C": "C · Narrow"}[design])
        ax.set(ylabel=ylabel, ylim=limits)
        panel(ax, letter, title)
    shifted = result["shifted_gini"]
    shifted_ax = axes[1, 0]
    for year, color, marker, style in [(2010, PURPLE, "o", "-"), (2024, BLUE, "s", "--")]:
        rows = shifted.loc[shifted.year.eq(year)]
        shift = np.linspace(0, 1, 160)
        origin = rows.iloc[0]
        shifted_ax.plot(shift, origin.gini * origin.mean_shifted / (origin.mean_shifted + shift),
                        color=color, linestyle=style, lw=1.15, label=str(year))
        shifted_ax.scatter(rows["shift"], rows.gini, s=16, marker=marker,
                           facecolors=PAPER, edgecolors=color, linewidths=.7, zorder=3)
    shifted_ax.set(xlabel=r"Common shift $c$", ylabel="Gini coefficient",
                   xlim=(-.02, 1.02), ylim=(0, .37), xticks=[0, .1, .25, .5, 1],
                   xticklabels=["0", "0.10", "0.25", "0.50", "1"])
    shifted_ax.legend(loc="upper right", frameon=False, handlelength=1.5)
    panel(shifted_ax, "c", "Sensitivity to scale origin")
    last = axes[1, 1]
    last.stackplot(core.year, core.within, core.net_between, core.overlap,
                   colors=[ICE, "#B5A2DA", "#74618E"],
                   labels=["Within groups", "Net between groups", "Overlap"])
    last.legend(loc="upper right", frameon=False, handlelength=1.2, borderaxespad=.3)
    last.set(ylabel="Contribution to Gini", ylim=(0, .38))
    panel(last, "d", "Core Gini components")
    for i, ax in enumerate(axes.flat):
        if ax is not shifted_ax:
            ax.set(xlim=(2009.6, 2024.4), xticks=YEARS)
            ax.set_xlabel("Year")
        ax.yaxis.set_major_locator(MaxNLocator(5))
        grid(ax)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncols=3, frameon=False,
               bbox_to_anchor=(.525, .997), handlelength=2)
    save(fig, directory, "fig05_disparity")


def state_plot(result, directory):
    full = result["transitions"].query("years == '2010–2024'")
    designs = ["Fixed baseline levels", "Annual rank tertiles"]
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.43), gridspec_kw={"width_ratios": [1, 1, 1.25]})
    fig.subplots_adjust(left=.105, right=.976, bottom=.29, top=.852, wspace=.54)
    labels = ["Low", "Mid", "High"]
    for i, (ax, design) in enumerate(zip(axes[:2], designs, strict=True)):
        block = full[full.design.eq(design)]
        counts = block["count"].to_numpy().reshape(3, 3)
        shares = block.probability.to_numpy().reshape(3, 3)
        mesh = ax.pcolormesh(np.arange(4), np.arange(4), shares,
                             cmap=SEQUENTIAL, vmin=0, vmax=1, edgecolors=PAPER, linewidth=.8)
        for r, c in np.ndindex(counts.shape):
            ax.text(c + .5, r + .49, f"{counts[r, c]}", ha="center", va="center", fontsize=7,
                    weight="bold", color=PAPER if shares[r, c] > .72 else INK)
        ax.set(xlim=(0, 3), ylim=(3, 0), xticks=np.arange(3) + .5, yticks=np.arange(3) + .5,
               xticklabels=labels, yticklabels=[f"{x} (n={y})" for x, y in zip(labels, counts.sum(axis=1))],
               xlabel="Next-year state")
        ax.tick_params(length=0)
        ax.spines[["bottom", "left"]].set_visible(False)
        panel(ax, "ab"[i], "Fixed historical levels" if i == 0 else design)
    cax = fig.add_axes([.17, .134, .282, .026])
    cb = fig.colorbar(mesh, cax=cax, orientation="horizontal", ticks=[0, .5, 1])
    cb.set_label("Share of origin row (%)", labelpad=2)
    cb.ax.set_xticklabels(["0", "50", "100"])
    cb.outline.set_linewidth(.5)
    ax = axes[2]
    for name, color, marker, ls in zip(designs, (PURPLE, BLUE), ("o", "s"), ("-", "--"), strict=True):
        track = result["occupancy"][result["occupancy"].design.eq(name)]
        ax.plot(track.year, track.high, label="Fixed levels" if name == designs[0] else "Annual ranks",
                color=color, lw=1.1, ls=ls, marker=marker, markersize=3.3,
                markevery=[0, 7, 14], markeredgewidth=.5, markerfacecolor=PAPER)
    ax.set(xlabel="Year", ylabel="Units in upper category", xlim=(2009.6, 2024.4), ylim=(0, 9.6),
           yticks=[0, 3, 6, 9], xticks=[2010, 2017, 2024])
    ax.legend(loc="lower right", frameon=False, handlelength=1.3)
    grid(ax)
    panel(ax, "c", "Upper-category occupancy")
    save(fig, directory, "fig06_transitions")


def profile_plot(result, directory):
    scores = result["scores"].loc[2024].sort_values(ascending=False)
    data = result["profiles"]
    p = data.pivot(index="region", columns="domain", values="peer_gap_2024").loc[scores.index, list(DOMAINS)]
    possible = data[(data.peer_gap_2024 < -1e-12) & (data.years_below_peer_median >= 4)]
    selected = possible.sort_values("peer_gap_2024").drop_duplicates("region").set_index("region").domain

    fig, (ax, sa) = plt.subplots(1, 2, figsize=(WIDTH, 3.01), sharey=True,
                                 gridspec_kw={"width_ratios": [4.3, 1.25]})
    fig.subplots_adjust(left=.145, bottom=.285, right=.964, top=.875, wspace=.12)
    norm = TwoSlopeNorm(vmin=-.52, vcenter=0, vmax=.52)
    mesh = ax.pcolormesh(np.arange(6), np.arange(10), p.to_numpy(), cmap=DIVERGING, norm=norm,
                         edgecolors=PAPER, linewidth=.8)
    for i, j in np.ndindex(p.shape):
        value = p.iloc[i, j]
        text = "0.00" if abs(value) < .005 else f"{value:+.2f}".replace("-", "−")
        ax.text(j + .5, i + .5, text, ha="center", va="center",
                fontsize=6.8, color=PAPER if abs(value) > .43 else INK)
        if selected.get(p.index[i]) == p.columns[j]:
            ax.add_patch(Rectangle((j + .022, i + .025), .956, .95, ec=INK, fc="none", linewidth=.75))
    ax.set(xlim=(0, 5), ylim=(9, 0), xticks=np.arange(5) + .5,
           xticklabels=[f"{d}  {DOMAIN_LABELS[d]}" for d in p], yticks=np.arange(9) + .5,
           yticklabels=p.index)
    ax.tick_params(length=0)
    ax.spines[["bottom", "left"]].set_visible(False)
    panel(ax, "a", "Domain score minus peer median")

    sa.barh(np.arange(9) + .5, scores, height=.43, color=LILAC, edgecolor=PURPLE, linewidth=.6)
    for i, score in enumerate(scores):
        sa.text(score + .025, i + .5, f"{score:.3f}", fontsize=6.55, va="center")
    panel(sa, "b", "Core score")
    sa.set(xlim=(0, .93), xticks=[0, .25, .5, .75], xlabel="Readiness score")
    sa.tick_params(left=False, labelleft=False)
    sa.spines["left"].set_visible(False)
    grid(sa, "x")
    cb = fig.colorbar(mesh, cax=fig.add_axes([.201, .118, .313, .028]), orientation="horizontal",
                      ticks=[-.50, -.25, 0, .25, .50])
    cb.set_label("Domain score points", labelpad=2)
    cb.outline.set_linewidth(.5)
    fig.add_artist(Rectangle((.543, .122), .012, .022, transform=fig.transFigure, fc=PAPER, ec=INK, lw=.75))
    fig.text(.564, .133, "Largest persistent deficit", fontsize=6.5, va="center")
    save(fig, directory, "fig07_profiles")


def contrasts(result, directory):
    base = result["profile_pairs_all"].loc[lambda x: x.scenario.eq("As specified")]
    focus = [("Shanghai", "Zhejiang"), ("Beijing", "Zhejiang")]
    symbols = ["D", "^"]
    limit = np.ceil(base.profile_distance.max() * 10) / 10 + .012
    fig = plt.figure(figsize=(WIDTH, 4.15))
    gs = fig.add_gridspec(2, 1, left=.097, right=.974, bottom=.12, top=.85,
                          height_ratios=[1.16, .84], hspace=.73)
    upper = gs[0].subgridspec(1, 3, wspace=.30)
    lower = gs[1].subgridspec(1, 2, wspace=.34)
    for j, (design, title) in enumerate(zip("ABC", ("Archive A", "Core B", "Narrow C"), strict=True)):
        ax = fig.add_subplot(upper[j])
        pairs = base.loc[base["set"].eq(design)].set_index(["region_i", "region_k"])
        ax.axvspan(0, .05, facecolor=LILAC, alpha=.70, lw=0)
        ax.plot([0, limit], [0, limit], color=MUTED, lw=.7, ls="--")
        ax.scatter(pairs.score_gap, pairs.profile_distance, s=16, color=BLUE,
                   edgecolors=PAPER, linewidths=.4, zorder=3)
        for key, symbol in zip(focus, symbols, strict=True):
            row = pairs.loc[key]
            ax.scatter(row.score_gap, row.profile_distance, s=32, color=PURPLE, marker=symbol,
                       edgecolors=PAPER, linewidths=.5, zorder=4)
        ax.set(xlim=(-.009, limit), ylim=(-.009, limit),
               xticks=np.arange(0, limit, .1), yticks=np.arange(0, limit, .1))
        ax.tick_params(axis="both", labelsize=6.3)
        if j == 0:
            ax.set_ylabel("Gross domain distance")
        else:
            ax.tick_params(labelleft=False)
        if j == 1:
            ax.set_xlabel("Absolute composite score gap")
        grid(ax)
        panel(ax, "abc"[j], title)
    legend = [Line2D([], [], color=PURPLE, marker=marker, linestyle="", markersize=4.2, label=label)
              for marker, label in zip(symbols, ["Shanghai–Zhejiang", "Zhejiang–Beijing"], strict=True)]
    fig.legend(handles=legend, ncols=2, frameon=False, loc="upper center", bbox_to_anchor=(.54, .993))
    core = result["profile_pairs"].set_index(["region_i", "region_k"])
    focused = core.loc[focus]
    xmin, xmax = min(-.055, focused[list(DOMAINS)].min().min() - .01), max(.075, focused[list(DOMAINS)].max().max() + .01)
    for j, row in enumerate(focused.itertuples(index=False)):
        ax = fig.add_subplot(lower[j])
        delta = [getattr(row, d) for d in DOMAINS]
        ax.barh(np.arange(5), delta, color=[PURPLE if x >= 0 else BLUE for x in delta], height=.52)
        ax.axvline(0, color=MUTED, lw=.65)
        ax.set(xlim=(xmin, xmax), ylim=(4.6, -.6), yticks=np.arange(5), yticklabels=list(DOMAINS))
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        grid(ax, "x")
        panel(ax, "de"[j], f"{row.higher_score} minus {row.lower_score} (B)")
    fig.supxlabel("Signed contribution to composite gap", fontsize=7.0, x=.53, y=.018)
    save(fig, directory, "fig08_contrasts")


def correlations(result, directory):
    matrix = result["pooled_correlations"]
    labels = [
        "General aviation airports", "5G stations per 10,000 residents", "Annual sunshine hours",
        "Airport passenger throughput", "Low-altitude-related firms", "High-tech enterprises",
        "Higher education institutions", "State key laboratories", "Patent grants",
        "GDP per capita", "Total retail sales", "Disposable income per capita",
        "Provincial administrative area", "Low-altitude pilot designation", "Low-altitude policy documents",
        "Fiscal science and technology spending", "City-cluster strategic tier", "PKU Digital Financial Inclusion Index",
    ]
    n = len(matrix)
    fig = plt.figure(figsize=(6.45, 4.85))
    ax = fig.add_axes([.295, .076, .686, .885])
    cells = np.ma.masked_where(np.triu(np.ones((n, n), dtype=bool), k=1), matrix.to_numpy())
    mesh = ax.pcolormesh(np.arange(n + 1), np.arange(n + 1), cells, cmap=DIVERGING,
                         norm=Normalize(-1, 1), edgecolors=PAPER, linewidth=.40)
    for i, j in np.ndindex(n, n):
        if i >= j:
            v = matrix.iloc[i, j]
            ax.text(j + .5, i + .5, f"{v:.2f}".replace("-", "−"), ha="center", va="center",
                    fontsize=5.45, color=PAPER if abs(v) > .77 else INK)
    ax.set(xlim=(0, n), ylim=(n, 0), xticks=np.arange(n) + .5, yticks=np.arange(n) + .5,
           xticklabels=list(matrix.columns), yticklabels=[f"{c}  {s}" for c, s in zip(matrix.index, labels, strict=True)])
    ax.tick_params(length=0, labelsize=6.1)
    ax.spines[["left", "bottom"]].set_visible(False)
    for txt, code in zip(ax.get_yticklabels(), matrix.index, strict=True):
        txt.set_color(DOMAIN_COLORS[code[0]])
    for key, color in DOMAIN_COLORS.items():
        indices = np.flatnonzero([code.startswith(key) for code in matrix.index])
        ax.add_patch(Rectangle((indices[0], indices[0]), len(indices), len(indices),
                               ec=color, fc="none", lw=.72))
    leg = [Line2D([], [], marker="s", markersize=4.5, linestyle="", color=color,
                  label=f"{key}   {DOMAINS[key]}") for key, color in DOMAIN_COLORS.items()]
    fig.legend(handles=leg, loc="upper left", bbox_to_anchor=(.685, .965), frameon=False,
               handlelength=.8, handletextpad=.5, borderaxespad=0, fontsize=6.4)
    cb = fig.colorbar(mesh, cax=fig.add_axes([.69, .705, .247, .018]), orientation="horizontal",
                      ticks=[-1, -.5, 0, .5, 1])
    cb.set_label("Pooled Pearson correlation", labelpad=2)
    cb.outline.set_linewidth(.5)
    save(fig, directory, "fig03_correlations")


def make_figures(result, directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    framework(directory)
    procedure(directory)
    correlations(result, directory)
    trajectories(result, directory)
    gaps(result, directory)
    state_plot(result, directory)
    profile_plot(result, directory)
    contrasts(result, directory)
