"""Generate LaTeX tables and verified headline values from the same run."""
from pathlib import Path

import numpy as np

from data_audit import DOMAINS, RECORDS, SETS


def tex(value):
    return (str(value).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
            .replace("#", r"\#").replace("–", "--").replace("−", "$-$"))


def table(directory, name, align, header, rows, wide=False):
    layout = r"\begin{tabularx}{\linewidth}" if wide else r"\begin{tabular}"
    closing = r"\end{tabularx}" if wide else r"\end{tabular}"
    lines = [layout + "{" + align + "}", r"\toprule",
             " & ".join(header) + r"\\", r"\midrule"]
    for row in rows:
        lines.append(" & ".join(row) + r"\\")
    lines.extend([r"\bottomrule", closing])
    (directory / (name + ".tex")).write_text("\n".join(lines) + "\n", encoding="utf-8")


def decimal(value, places=3, sign=False):
    if not np.isfinite(value):
        return r"\textemdash"
    if abs(value) < .5 * 10 ** -places:
        value = 0.0
    formatted = f"{value:+.{places}f}" if sign and value else f"{value:.{places}f}"
    return "$" + formatted + "$" if sign or value < 0 else formatted


def make_tables(result, directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    comp = result["robustness"].set_index("design")
    index_table = [
        ("A", "18/5", "All archive indicators", "Full replication benchmark"),
        ("B", "14/5", "A1, A2, A4; B1--B5; C1--C3; D2, D3; E2", "Main readiness measure"),
        ("C", "7/3", "A2, A4; B3, B5; C1--C3", "Narrower source-family sensitivity"),
    ]
    table(directory, "designs", "@{}llYY@{}",
          ["Set", "Series/domains", "Included indicators", "Purpose"], index_table, wide=True)

    names = {
        "A: equal domain": "Archive A, equal domain",
        "C: equal domain": "Narrow C, equal domain",
        "B: PCA": "Core B, PC1",
        "B: fixed TOPSIS": "Core B, fixed TOPSIS",
        "B: equal indicator": "Core B, equal indicators",
        "B: pooled entropy TOPSIS": "Core B, pooled entropy TOPSIS",
        "B: absolute CRITIC TOPSIS": "Core B, abs. CRITIC TOPSIS",
        "B: 5–95% clipped scales": "Core B, clipped scale",
        "B: omit public and digital domains": "Core B, omit D and E",
        "B: C1/C3 averaged before aggregating": "Core B, combine C1/C3",
        "B: 2010–2021 envelopes, clipped": "Core B, scales through 2021",
        "Legacy annual": "Legacy annual weights and ideals",
        "Legacy fixed, annual reference": "Legacy fixed weights, annual ideals",
        "Legacy fixed, pooled reference": "Legacy fixed weights and ideals",
    }
    rows = [[label, decimal(comp.at[method, "tau_mean"], 2), decimal(comp.at[method, "tau_2024"], 2),
             tex(comp.at[method, "top_2024"].split(" / ")[2]),
             str(comp.at[method, "regions_gaining"])] for method, label in names.items()]
    table(directory, "ranks_main", "@{}Yrrlr@{}", ["Design", "Mean $\\tau_b$", "2024 $\\tau_b$",
          "Third (2024)", "Gain"], rows, wide=True)

    entire = []
    for method, row in comp.iterrows():
        top = row.top_2024.replace(" / ", ", ")
        entire.append([tex(method), decimal(row.tau_mean, 2), decimal(row.tau_min, 2),
                       decimal(row.tau_2024, 2), decimal(row.avg_top3_overlap, 2), str(row.top3_overlap_2024), top])
    table(directory, "ranks_all", "@{}YrrrrrY@{}",
          ["Design", "Mean", "Min.", "2024", "Overlap", "2024", "2024 top three"], entire, wide=True)

    gini = result["gini"]
    b = gini[(gini.design == "B") & (gini.groups == "Geographical cases")].set_index("year")
    num_cols = ["mean", "gini", "mean_distinct_pair_gap", "within", "net_between", "overlap"]
    table(directory, "gaps_main", "@{}lrrrrrr@{}", [
          "Year", "Mean", "$G$", "$A_t$", "$G_W$", "$G_N$", "$G_O$"],
          [[str(y), *(decimal(b.at[y, k]) for k in num_cols)] for y in (2010, 2017, 2024)])
    chosen = gini[(gini.year.isin([2010, 2024]))].sort_values(["design", "groups", "year"])
    table(directory, "gaps_all", "@{}lYrrrrrr@{}",
          ["Set", "Groups", "Year", "$G$", "$A_t$", "$G_W$", "$G_N$", "$G_O$"],
          [[r.design, tex(r.groups), str(r.year),
            *(decimal(getattr(r, k)) for k in ("gini", "mean_distinct_pair_gap", "within", "net_between", "overlap"))]
           for r in chosen.itertuples(index=False)], wide=True)

    zero = result["shifted_gini"].pivot(index="shift", columns="year", values="gini")
    table(directory, "gini_shift", "@{}rrrr@{}",
          ["Shift $c$", "$G_{2010}(c)$", "$G_{2024}(c)$", "$G_{2024}(c)-G_{2010}(c)$"],
          [[f"{c:g}", decimal(row[2010], 4), decimal(row[2024], 4),
            decimal(row[2024] - row[2010], 4, True)] for c, row in zero.iterrows()])

    pairs_summary = result["pair_summary"]
    formatted = []
    main_cases = []
    for _, row in pairs_summary.iterrows():
        label = tex(row["scenario"])
        pair_row = [row["set"], label, str(row["opposite_signs_pairs"]), str(row["close_pairs"]),
                    str(row["close_opposite_signs"]), str(row["close_gross_at_least_0_10"]),
                    *(decimal(row[k] * 100, 2) for k in ("shanghai_zhejiang_offset", "beijing_zhejiang_offset"))]
        formatted.append(pair_row)
        if row["scenario"] == "As specified" or (row["set"] == "B" and
                row["scenario"] in {"Drop A1", "Drop D2", "Drop E2", "Drop source-uncertain series"}):
            main_cases.append(pair_row[:4] + pair_row[5:])
    table(directory, "profile_robustness_main", "@{}lYrrrrr@{}",
          ["Set", "Specification", "Mixed", "Close", r"Close, $L\geq 0.10$", r"SH--ZJ (\%)", r"ZJ--BJ (\%)"],
          main_cases, wide=True)
    table(directory, "profile_robustness_all", "@{}lYrrrrrr@{}",
          ["Set", "Specification", "Mixed", "Close", "Both", r"Close, $L\geq 0.10$",
           r"SH--ZJ (\%)", r"ZJ--BJ (\%)"], formatted, wide=True)

    score_summary = result["score_sensitivity"]
    test_rows = []
    for _, row in score_summary.iterrows():
        test_rows.append([row["set"], tex(row["scenario"]), str(row["regions_with_gain"]),
                          decimal(row["mean_end"] - row["mean_start"]), decimal(row["absolute_gap_start"]),
                          decimal(row["absolute_gap_end"]), decimal(row["endpoint_rank_tau_b"], 2),
                          f'{row["rank_tertile_moves"]}/{row["rank_transitions"]}'])
    table(directory, "source_sensitivity", "@{}lYrrrrrr@{}",
          ["Set", "Specification", "Gains", r"$\Delta\bar I$", "Initial $A_t$", "Final $A_t$", r"$\tau_b$", "Moves"],
          test_rows, wide=True)

    desc = {row[0]: row[1] for row in RECORDS}
    core_p = result["profiles"]
    order = result["scores"].loc[2024].sort_values(ascending=False).index
    paths = {
        "Guangdong": ("B and A", "Test network interoperability and paid use across service operators."),
        "Jiangsu": ("B and C", "Test manufacturer-to-operator integration, including dispatch and maintenance."),
        "Shanghai": ("D and E", "Verify training, supplier depth and vendor participation in a modest pilot."),
        "Zhejiang": ("D and E", "Inventory sites and validate communications, airspace access and turnaround."),
        "Beijing": ("A and E", "Check access to airport and communications capacity for local services."),
        "Sichuan": ("A and D", "Measure demand and cost on one route or public-service use case."),
        "Shaanxi": ("B near median", "Verify demand and operator access for a niche cargo or public service."),
        "Tianjin": ("E at median", "Validate paying demand and shared operating capacity through a bounded pilot."),
        "Chongqing": ("E closest to median", "Confirm service demand and budgets before testing a constrained pilot."),
    }
    rows = []
    for region in order:
        options = core_p[core_p.region.eq(region)].sort_values("peer_gap_2024")
        persistent = options[(options.years_below_peer_median >= 4) & (options.peer_gap_2024 < -1e-12)]
        priority = (f"{persistent.iloc[0].domain} ({decimal(persistent.iloc[0].peer_gap_2024, 2, True)})"
                    if len(persistent) else "Appraise deployment")
        rows.append([region, paths[region][0], priority, paths[region][1]])
    table(directory, "pathways", r"@{}llp{.23\linewidth}Y@{}", [
          "Unit", "Profile context", "Diagnostic priority", "Evidence to collect locally"], rows, wide=True)

    diag = result["dictionary"]
    quality = [
        ("A1", "All zero through 2017; historical register snapshots unavailable"),
        ("A2", "Early zeros include 2010--2018 before commercial service"),
        ("B1", "Archived keyword counts; query and deduplication records unavailable"),
        ("B2", "2017 equals the adjacent-year mean within a count rounding tolerance"),
        ("B4", "Interpolated lab counts; original anchors unavailable"),
        ("C4", "Time-constant within each unit; administrative area, as reported"),
        ("D1", "Five positive flags, all in 2024"),
        ("D2", "122 zeros; document list and inclusion rules unavailable"),
        ("D3", "2024 trend estimate; original fitting window unspecified"),
        ("E1", "Reverse-oriented 1--3 ordinal code"),
        ("E2", "Published values for 2011--2023; 2010 and 2024 estimated"),
    ]
    table(directory, "quality_main", "@{}lYY@{}",
          ["Code", "Indicator", "Archive qualification"],
          [[k, tex(desc[k]), info] for k, info in quality], wide=True)

    for name, selected in [("dictionary_a", list(DOMAINS)[:3]),
                           ("dictionary_b", list(DOMAINS)[3:])]:
        rows = []
        for k, row in diag.iterrows():
            if k[0] not in selected:
                continue
            membership = ("A" + (", B" if row.core_B else "") + (", C" if row.narrow_C else ""))
            rows.append([k, tex(row.label) + " (" + tex(row.unit) + ")", tex(row.reported_source),
                         membership])
        table(directory, name, "@{}lYYl@{}", ["Code", "Archived series", "Reported source family",
                                                    "Sets"], rows, wide=True)

    table(directory, "diagnostics", "@{}lrrrrrr@{}", [
          "Code", "Zeros", "Flat years", "Flat units", "VIF", "Year-centred VIF", "$\\tau_{-j,2024}$"],
          [[key, str(v.zeros), str(v.constant_cross_sections), str(v.constant_region_histories),
            decimal(v.vif_pooled, 1), decimal(v.vif_year_centered, 1),
            decimal(v.omit_from_A_tau_2024, 2)] for key, v in diag.iterrows()])

    counts = result["transitions"]
    trows = []
    for (design, years), block in counts.groupby(["design", "years"], sort=False):
        for i, subset in block.groupby("from"):
            if i == 0:
                name, period = tex(design), tex(years)
            else:
                name, period = "", ""
            trows.append([name, period, ["Low", "Middle", "High"][i],
                          *(str(x) for x in subset["count"]), str(subset.row_total.iloc[0])])
    table(directory, "transition_all", "@{}Yllrrrr@{}",
          ["Definition", "Years", "Origin", "Low", "Middle", "High", "Row total"], trows, wide=True)
    table(directory, "mobility_sensitivity", "@{}llrrrrrr@{}",
          ["Set", "Baseline", "Lower cut", "Upper cut", "First all high", "Level up", "Level down", "Rank moves"],
          [[r.indicator_set, f"2010--{r.baseline_end}", decimal(r.lower_cutoff), decimal(r.upper_cutoff),
            decimal(r.first_all_high_year, 0), str(r.up_level_moves), str(r.down_level_moves), str(r.rank_changes)]
           for r in result["mobility_sensitivity"].itertuples(index=False)])

    sp = result["global_moran"]
    table(directory, "moran", "@{}llrrr@{}",
          ["Year", "Weight matrix", "$I$", "$p$ (exact)", "$q$ (BH)"],
          [[str(r.year), r.matrix, decimal(r.moran_i), decimal(r.p_exact), decimal(r.q_bh_family)]
           for r in sp.itertuples(index=False)])

    chosen_profiles = [("Shanghai", "B"), ("Zhejiang", "A"), ("Sichuan", "C"),
                       ("Shaanxi", "C"), ("Tianjin", "C"), ("Chongqing", "D")]
    pk = core_p.set_index(["region", "domain"])
    table(directory, "profile_checks", "@{}llrrrrrr@{}", ["Unit", "Dom.", "B gap", "B yr", "A gap", "A yr",
                                                           "C gap", "C yr"],
          [[region, key, decimal(pk.at[(region, key), "peer_gap_2024"], 2, True),
            str(pk.at[(region, key), "years_below_peer_median"]),
            decimal(pk.at[(region, key), "archive_A_gap_2024"], 2, True),
            str(pk.at[(region, key), "archive_A_recent_below"]),
            decimal(pk.at[(region, key), "narrow_C_gap_2024"], 2, True),
            decimal(pk.at[(region, key), "narrow_C_recent_below"], 0)]
           for region, key in chosen_profiles])

    year0, mid, year1 = b.loc[2010], b.loc[2017], b.loc[2024]
    scores = result["scores"].loc[2024]
    pairs = result["profile_pairs"]
    rows = pairs.set_index(["region_i", "region_k"]).loc[[("Shanghai", "Zhejiang"), ("Beijing", "Zhejiang")]]
    close = pairs[pairs.score_gap <= .05]
    setting = result["settings"]
    base_pairs = pairs_summary[pairs_summary.scenario.eq("As specified")].set_index("set")
    source_tests = score_summary[score_summary["set"].eq("B")].set_index("scenario")
    money = source_tests.loc["Drop monetary series"]
    window = source_tests.loc["2011–2023, refit"]
    macros = {
        "ReadinessMeanEarly": decimal(year0["mean"]), "ReadinessMeanLate": decimal(year1["mean"]),
        "GiniEarly": decimal(year0["gini"]), "GiniLate": decimal(year1["gini"]),
        "GapEarly": decimal(year0["mean_distinct_pair_gap"]), "GapLate": decimal(year1["mean_distinct_pair_gap"]),
        "NetBetweenLate": decimal(year1["net_between"] / year1["gini"] * 100, 0),
        "GapMultiple": decimal(year1["mean_distinct_pair_gap"] / year0["mean_distinct_pair_gap"], 2),
        "MeanMultiple": decimal(year1["mean"] / year0["mean"], 2),
        "GiniDropEarlyShare": decimal((year0.gini - mid.gini) / (year0.gini - year1.gini) * 100, 0),
        "GapIncreaseLateShare": decimal((year1.mean_distinct_pair_gap - mid.mean_distinct_pair_gap)
                                 / (year1.mean_distinct_pair_gap - year0.mean_distinct_pair_gap) * 100, 0),
        "ScoreShanghai": decimal(scores["Shanghai"]), "ScoreZhejiang": decimal(scores["Zhejiang"]),
        "ScoreBeijing": decimal(scores["Beijing"]),
        "CancellationOne": decimal(rows.iloc[0].cancelled_share * 100, 0),
        "CancellationTwo": decimal(rows.iloc[1].cancelled_share * 100, 0),
        "ClosePairs": str(len(close)), "CloseGrossLow": decimal(close.profile_distance.min()),
        "CloseGrossHigh": decimal(close.profile_distance.max()),
        "CloseOffsetLow": decimal(close.cancelled_share.min() * 100, 0),
        "CloseOffsetHigh": decimal(close.cancelled_share.max() * 100, 0),
        "RangeA": decimal(setting["baseline_thresholds"][0]), "RangeB": decimal(setting["baseline_thresholds"][1]),
        "BaseOppA": str(base_pairs.at["A", "opposite_signs_pairs"]),
        "BaseOppB": str(base_pairs.at["B", "opposite_signs_pairs"]),
        "BaseOppC": str(base_pairs.at["C", "opposite_signs_pairs"]),
        "StableOppPairs": str(int(result["common_pairs"].sets_with_opposite_signs.eq(3).sum())),
        "CloseA": str(base_pairs.at["A", "close_pairs"]),
        "CloseC": str(base_pairs.at["C", "close_pairs"]),
        "GrossCloseA": str(base_pairs.at["A", "close_gross_at_least_0_10"]),
        "GrossCloseB": str(base_pairs.at["B", "close_gross_at_least_0_10"]),
        "GrossCloseC": str(base_pairs.at["C", "close_gross_at_least_0_10"]),
        "MoneyGapEarly": decimal(money.absolute_gap_start), "MoneyGapLate": decimal(money.absolute_gap_end),
        "MoneyMeanEarly": decimal(money.mean_start), "MoneyMeanLate": decimal(money.mean_end),
        "MoneyRankMoves": str(money.rank_tertile_moves),
        "InteriorGapEarly": decimal(window.absolute_gap_start), "InteriorGapLate": decimal(window.absolute_gap_end),
    }
    (directory / "headline_values.tex").write_text(
        "\n".join(r"\newcommand" + "{\\" + key + "}{" + val + "}" for key, val in macros.items()) + "\n",
        encoding="utf-8")
