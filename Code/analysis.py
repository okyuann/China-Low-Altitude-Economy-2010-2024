"""Composite comparisons, gap accounting and profile diagnostics."""
from itertools import combinations, permutations

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

from data_audit import DOMAINS, GROUPS, KEYS, REGIONS, SEATS, SETS, YEARS, minmax


def domains_for(panel):
    return pd.DataFrame({key: panel.filter(regex=f"^{key}").mean(axis=1)
                         for key in DOMAINS if any(c.startswith(key) for c in panel)})


def entropy_weights(values, legacy=False):
    x = np.asarray(values, dtype=float)
    if legacy:
        x = x + 1e-10
    total = x.sum(axis=0)
    p = np.divide(x, total, where=total > 0, out=np.zeros_like(x))
    logp = np.log(p, where=p > 0, out=np.zeros_like(p))
    d = np.clip(1 + (p * logp).sum(axis=0) / np.log(len(x)), 0, 1)
    d[total == 0] = 0
    return d / d.sum() if d.sum() > 1e-12 else np.full(len(total), 1 / len(total))


def abs_critic(values, *, legacy=False):
    x = np.asarray(values)
    corr = np.nan_to_num(np.corrcoef(x.T))
    np.fill_diagonal(corr, 1)
    conflict = (1 - np.abs(corr)).sum(axis=0)
    if legacy:
        conflict -= 1
    information = x.std(axis=0) * conflict
    return information / information.sum()


def topsis(x, weights, annual_references=False, legacy=False):
    v = np.asarray(x) * weights
    ideal = v.max(axis=0) if annual_references else weights
    anti = v.min(axis=0) if annual_references else np.zeros_like(weights)
    good, bad = np.linalg.norm(v - ideal, axis=1), np.linalg.norm(v - anti, axis=1)
    total = good + bad
    if legacy:
        total += 1e-10
    return np.divide(bad, total, out=np.full_like(bad, 0.5), where=total > 0)


def legacy_comparison(normalized, ahp, stage1=None, stage2=None):
    critic = abs_critic(normalized, legacy=True)
    entropy = entropy_weights(normalized, legacy=True)
    combined = np.mean([ahp, critic, entropy], axis=0)
    legacy, fixed, anchors = {}, {}, {}
    annual_entropy, annual_mix = [], []
    for year, rows in normalized.groupby(level="year"):
        wy = entropy_weights(rows, legacy=True)
        w = 0.6 * combined + 0.4 * wy
        w /= w.sum()
        annual_entropy.append(wy)
        annual_mix.append(w)
        legacy[year] = topsis(rows, w, annual_references=True, legacy=True)
        fixed[year] = topsis(rows, combined, annual_references=True, legacy=True)
        anchors[year] = topsis(rows, combined)
    legacy_checks = {}
    if stage1 is not None and stage2 is not None:
        legacy_checks = legacy_archive_checks(stage1, stage2, legacy, annual_mix, combined)
    entropy_panel = pd.DataFrame(annual_entropy, index=YEARS, columns=KEYS)
    annual_panel = pd.DataFrame(annual_mix, index=YEARS, columns=KEYS)
    weights = pd.DataFrame({"archive_prior": ahp, "legacy_abs_critic": critic,
                            "corrected_abs_critic": abs_critic(normalized),
                            "pooled_entropy": entropy, "legacy_combined": combined}, index=KEYS)
    frames = {}
    for name, values in [("Legacy annual", legacy), ("Legacy fixed, annual reference", fixed),
                         ("Legacy fixed, pooled reference", anchors)]:
        frames[name] = pd.Series(np.concatenate(list(values.values())), index=normalized.index)
    return frames, weights, entropy_panel, annual_panel, legacy_checks


def legacy_archive_checks(stage1, stage2, legacy, annual_mix, combined):
    regions = sorted(REGIONS.values())
    archived = stage1["03_TOPSIS得分面板"].rename(columns=REGIONS).set_index("year")[regions]
    archived_weights = stage1["02_时变权重矩阵"].set_index("year")[KEYS]
    archived_static = stage1["01_权重汇总"].set_index("指标代码").loc[KEYS]
    grouping = {
        "North-ranked cluster": ["Guangdong", "Jiangsu", "Beijing"],
        "Middle cluster": ["Sichuan", "Zhejiang", "Shanghai"],
        "Lower cluster": ["Chongqing", "Shaanxi", "Tianjin"],
    }
    archived_gini = stage2["01_Dagum基尼分解"].set_index("年份")
    archived_decomp = dagum_series(archived, grouping)
    legacy_pivot = pd.DataFrame.from_dict(legacy, orient="index", columns=regions)
    components = ["G_区域内Gw", "G_区域间Gnb", "G_超变密度Gt"]
    reproduced_components = archived_decomp[["within", "net_between", "overlap"]]
    legacy_checks = {
        "legacy_topsis_max_error": float(np.abs(archived.to_numpy() - legacy_pivot.to_numpy()).max()),
        "legacy_dynamic_weight_max_error": float(np.abs(archived_weights.to_numpy() - annual_mix).max()),
        "legacy_static_weight_max_error": float(np.abs(archived_static["静态组合权重"] - combined).max()),
        "legacy_gini_total_max_error": float(np.abs(archived_gini["G_总体基尼"].to_numpy()
                                                 - archived_decomp.gini.to_numpy()).max()),
        "legacy_gini_component_max_error": float(np.abs(archived_gini[components].to_numpy()
                                                     - reproduced_components.to_numpy()).max()),
        "legacy_gini_additivity_max_error": float(np.abs(archived_gini[components].sum(axis=1)
                                                        - archived_gini["G_总体基尼"]).max()),
    }
    # The archive writes four decimals. Allow one unit in its last stored
    # place and report the exact difference instead of claiming bit equality.
    if max(legacy_checks[k] for k in ("legacy_topsis_max_error", "legacy_dynamic_weight_max_error",
                                     "legacy_static_weight_max_error")) > 1e-4:
        raise ValueError(f"Legacy reconstruction diverges from archived results: {legacy_checks}")
    return legacy_checks


def pca_index(x, benchmark):
    """A sign-oriented PC1 of standardized, benefit-coded indicators."""
    arr = np.asarray(x)
    centered = arr - arr.mean(axis=0)
    z = centered / arr.std(axis=0)
    _, s, vt = np.linalg.svd(z, full_matrices=False)
    loading = vt[0].copy()
    score = z @ loading
    if np.corrcoef(score, benchmark)[0, 1] < 0:
        score *= -1
        loading *= -1
    share = s[0] ** 2 / (s @ s)
    return (score - score.min()) / np.ptp(score), loading, share


def rank_metrics(reference, comparator, name):
    output = []
    for y in YEARS:
        a, b = reference.loc[y], comparator.loc[y]
        rank_a, rank_b = a.rank(ascending=False), b.rank(ascending=False)
        top_a, top_b = set(a.nlargest(3).index), set(b.nlargest(3).index)
        output.append({"design": name, "year": y, "tau": kendalltau(a, b).statistic,
                       "rho": spearmanr(a, b).statistic, "top3_overlap": len(top_a & top_b),
                       "max_rank_displacement": (rank_a - rank_b).abs().max(),
                       "leader": b.idxmax(), "top3": " / ".join(b.nlargest(3).index)})
    return output


def composite_designs(norm, oriented, legacy_frames):
    d = {label: domains_for(norm[cols]) for label, cols in SETS.items()}
    equal = {label: profile.mean(axis=1) for label, profile in d.items()}
    base = equal["B"]
    alternatives = {"B: equal domain": base, "A: equal domain": equal["A"], "C: equal domain": equal["C"]}
    loading_rows = []
    for design, cols in SETS.items():
        x = norm[cols]
        pc, loading, explained = pca_index(x, equal[design])
        alternatives[f"{design}: PCA"] = pd.Series(pc, index=x.index)
        alternatives[f"{design}: fixed TOPSIS"] = pd.Series(
            topsis(x, np.full(len(cols), 1 / len(cols))), index=x.index)
        alternatives[f"{design}: equal indicator"] = x.mean(axis=1)
        for j, val in zip(cols, loading, strict=True):
            loading_rows.append((design, j, val, explained))
    x = norm[SETS["B"]]
    alternatives["B: pooled entropy TOPSIS"] = pd.Series(topsis(x, entropy_weights(x)), index=x.index)
    alternatives["B: absolute CRITIC TOPSIS"] = pd.Series(topsis(x, abs_critic(x)), index=x.index)
    alternatives["B: 5–95% clipped scales"] = domains_for(
        minmax(oriented[SETS["B"]].clip(oriented[SETS["B"]].quantile(.05),
                                      oriented[SETS["B"]].quantile(.95), axis=1))).mean(axis=1)
    # Dropping E2 would remove the entire digital-context domain. Retaining
    # the index over the other four domains answers a different question.
    alternatives["B: omit public and digital domains"] = d["B"][["A", "B", "C"]].mean(axis=1)
    alternatives["B: C1/C3 averaged before aggregating"] = (
        d["B"].drop(columns="C").assign(C=((x["C1"] + x["C3"]) / 2 + x["C2"]) / 2).mean(axis=1))
    alternatives["B: 2010–2021 envelopes, clipped"] = domains_for(
        minmax(oriented[SETS["B"]], calibration=oriented.index.get_level_values("year") <= 2021,
               clip=True)).mean(axis=1)
    alternatives.update(legacy_frames)
    pca = pd.DataFrame(loading_rows, columns=["design", "criterion", "loading", "explained_variance_pc1"])
    return d, alternatives, pca


def leave_one_out(normalized, scores):
    checks = []
    for design, cols in SETS.items():
        reference = scores[f"{design}: equal domain"]
        for col in cols:
            restricted = [x for x in cols if x != col]
            score = domains_for(normalized[restricted]).mean(axis=1)
            metric = pd.DataFrame(rank_metrics(reference, score, col))
            checks.append({"design": design, "indicator": col, "domain_dropped": not any(
                x.startswith(col[0]) for x in restricted), "tau_mean": metric.tau.mean(),
                "tau_min": metric.tau.min(), "tau_2024": metric.tau.iloc[-1],
                "overlap_2024": metric.top3_overlap.iloc[-1],
                "leader_2024": metric.leader.iloc[-1],
                "maximum_rank_change": metric.max_rank_displacement.max()})
    return pd.DataFrame(checks)


def dagum(row, grouping):
    blocks = [row.loc[m].to_numpy() for m in grouping.values()]
    n, mean = len(row), row.mean()
    denom = n * n * mean
    within = sum(np.abs(g[:, None] - g).sum() / 2 for g in blocks)
    net_between, overlap = 0.0, 0.0
    for g, h in combinations(blocks, 2):
        differences = g[:, None] - h
        centre = abs(differences.sum())
        net_between += centre
        overlap += np.abs(differences).sum() - centre
    differences = np.abs(row.to_numpy()[:, None] - row.to_numpy())
    gini = differences.sum() / (2 * denom)
    assert abs(gini - (within + net_between + overlap) / denom) < 1e-12
    return {"mean": mean, "gini": gini, "within": within / denom,
            "net_between": net_between / denom, "overlap": overlap / denom,
            "mean_distinct_pair_gap": differences.sum() / (n * (n - 1))}


def dagum_series(wide, groups):
    return pd.DataFrame([dagum(row, groups) for _, row in wide.iterrows()], index=wide.index)


def transitions(wide, baseline_end=2014):
    low, high = np.quantile(wide.loc[2010:baseline_end].to_numpy(), [1 / 3, 2 / 3])
    fixed = pd.DataFrame(np.searchsorted([low, high], wide.to_numpy(), side="right"),
                         index=wide.index, columns=wide.columns)
    rank = wide.rank(axis=1, ascending=True, method="first")
    if wide.apply(lambda row: row.duplicated().any(), axis=1).any():
        raise ValueError("A tie affects the rank-state design. Specify a tie rule explicitly.")
    relative = ((rank - 1) // 3).astype(int)
    all_rows, occupancy = [], []
    for design, state in [("Fixed baseline levels", fixed), ("Annual rank tertiles", relative)]:
        for year, row in state.iterrows():
            occupancy.append([design, year, *((row == k).sum() for k in range(3))])
        for label, sub in [("2010–2024", state), ("2010–2017", state.loc[2010:2017]),
                           ("2017–2024", state.loc[2017:2024])]:
            counts = np.zeros((3, 3), dtype=int)
            np.add.at(counts, (sub.iloc[:-1].to_numpy().ravel(), sub.iloc[1:].to_numpy().ravel()), 1)
            assert counts.sum() == (len(sub) - 1) * len(sub.columns)
            for i, j in np.ndindex(counts.shape):
                total = counts[i].sum()
                all_rows.append([design, label, i, j, counts[i, j], total,
                                 counts[i, j] / total if total else np.nan])
    return ((float(low), float(high)), fixed, relative,
            pd.DataFrame(all_rows, columns=["design", "years", "from", "to", "count", "row_total", "probability"]),
            pd.DataFrame(occupancy, columns=["design", "year", "low", "middle", "high"]))


def mobility_sensitivity(scores):
    rows = []
    for set_name in SETS:
        wide = scores[f"{set_name}: equal domain"].unstack("region")
        for baseline_end in (2014, 2016):
            cutoffs, fixed, ranks, _, _ = transitions(wide, baseline_end=baseline_end)
            change = np.diff(fixed.to_numpy(), axis=0)
            high_years = fixed.index[fixed.eq(2).all(axis=1)]
            rows.append({
                "indicator_set": set_name,
                "baseline_end": baseline_end,
                "lower_cutoff": cutoffs[0],
                "upper_cutoff": cutoffs[1],
                "first_all_high_year": float(high_years[0]) if len(high_years) else np.nan,
                "up_level_moves": int((change > 0).sum()),
                "down_level_moves": int((change < 0).sum()),
                "rank_changes": int(np.count_nonzero(np.diff(ranks.to_numpy(), axis=0))),
                "n_transitions": int(change.size),
            })
    return pd.DataFrame(rows)


def spatial_weights(regions):
    lat, lon = np.radians(np.array([SEATS[r] for r in regions])).T
    a = np.sin((lat[:, None] - lat) / 2)**2 + (
        np.cos(lat[:, None]) * np.cos(lat) * np.sin((lon[:, None] - lon) / 2)**2)
    kilometers = 2 * 6371.0088 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    np.fill_diagonal(kilometers, np.inf)
    matrices = {}
    for k in (2, 3):
        neighbors = np.argsort(kilometers, axis=1)[:, :k]
        w = np.zeros_like(kilometers)
        w[np.arange(len(w))[:, None], neighbors] = 1 / k
        matrices[f"{k}-NN"] = w
    w = 1 / kilometers
    matrices["Inverse distance"] = w / w.sum(axis=1, keepdims=True)
    return matrices


def bh_adjust(p):
    p = np.asarray(p)
    order = np.argsort(p)
    q = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.zeros_like(p)
    out[order] = np.minimum(1, q)
    return out


def spatial_diagnostics(wide):
    # A preselected first, midpoint and last year. All nine labels are fully
    # permuted globally. Each focal observation is held fixed locally.
    n = len(wide.columns)
    matrices = spatial_weights(wide.columns)
    perm_global = np.array(list(permutations(np.arange(n))), dtype=np.int8)
    perm_local = np.array(list(permutations(np.arange(n - 1))), dtype=np.int8)
    global_rows, local_rows = [], []
    for year in (2010, 2017, 2024):
        z = wide.loc[year].to_numpy().copy()
        z -= z.mean()
        m2 = z @ z / n
        permuted = z[perm_global]
        null_global = -1 / (n - 1)
        for name, w in matrices.items():
            lag = w @ z
            observed = z @ lag / (n * m2)
            null = ((permuted @ w.T) * permuted).sum(axis=1) / (n * m2)
            pg = np.mean(np.abs(null - null_global) >= abs(observed - null_global) - 1e-13)
            global_rows.append([year, name, observed, pg, len(null)])
            for i, region in enumerate(wide.columns):
                other = np.arange(n) != i
                is_observed = z[i] * lag[i] / m2
                local_null = z[i] * (z[other][perm_local] @ w[i, other]) / m2
                exact_mean = -z[i] ** 2 / ((n - 1) * m2)
                pl = np.mean(np.abs(local_null - exact_mean) >= abs(is_observed - exact_mean) - 1e-13)
                quadrant = ("H" if z[i] >= 0 else "L") + ("H" if lag[i] >= 0 else "L")
                local_rows.append([year, name, region, is_observed, pl, quadrant, len(local_null)])
    global_df = pd.DataFrame(global_rows, columns=["year", "matrix", "moran_i", "p_exact", "permutations"])
    local_df = pd.DataFrame(local_rows, columns=["year", "matrix", "region", "local_i", "p_exact",
                                                "quadrant", "permutations"])
    global_df["q_bh_family"] = bh_adjust(global_df.p_exact)
    local_df["q_bh_family"] = bh_adjust(local_df.p_exact)
    return global_df, local_df, matrices


def profiles(domain, comparisons):
    """Per-region capability gaps, persistence, and temporal gain accounting."""
    centered = domain - domain.groupby(level="year").transform("median")
    early = domain.loc[2010:2016].groupby(level="region").mean()
    late = domain.loc[2017:2024].groupby(level="region").mean()
    gap = centered.loc[2024]
    recent = centered.loc[2019:2024]
    alternative_gaps = {name: (levels - levels.groupby(level="year").transform("median"))
                        for name, levels in comparisons.items()}
    last_ranks = domain.groupby(level="year").rank(ascending=True, method="min").loc[2019:2024]
    columns = []
    for region in gap.index:
        for key in domain:
            s = recent.xs(region, level="region")[key]
            cell = {
                "region": region, "domain": key, "level_2010": domain.loc[(2010, region), key],
                "level_2024": domain.loc[(2024, region), key],
                "peer_gap_2024": gap.at[region, key],
                "peer_gap_recent_median": s.median(), "years_below_peer_median": int((s < -1e-12).sum()),
                "recent_bottom3_years": int(last_ranks.xs(region, level="region")[key].le(3).sum()),
                "early_mean": early.at[region, key], "late_mean": late.at[region, key],
                "gain_contribution_2010_2024": (domain.loc[(2024, region), key] -
                                               domain.loc[(2010, region), key]) / len(domain.columns),
            }
            for name, table in alternative_gaps.items():
                cell[f"{name}_gap_2024"] = table.loc[(2024, region), key] if key in table else np.nan
                cell[f"{name}_recent_below"] = int((table.loc[2019:2024].xs(region, level="region")[key]
                                                    < -1e-12).sum()) if key in table else np.nan
            columns.append(cell)
    return pd.DataFrame(columns), centered


def domain_dispersion(domain):
    rows = []
    for year, block in domain.groupby(level="year"):
        values = block.to_numpy()
        index = values.mean(axis=1)
        centered = index - index.mean()
        var = (centered ** 2).mean()
        contribution = (centered @ (values - values.mean(axis=0))) / (len(index) * len(block.columns))
        assert abs(contribution.sum() - var) < 1e-12
        rows.extend((year, key, component, component / var) for key, component in zip(block, contribution, strict=True))
    return pd.DataFrame(rows, columns=["year", "domain", "covariance_component", "variance_share"])
