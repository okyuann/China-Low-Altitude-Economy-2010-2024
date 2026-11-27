"""Reproduce the readiness paper from the source archive or a canonical panel."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import (composite_designs, dagum_series, domain_dispersion, domains_for, leave_one_out,
                      legacy_comparison, mobility_sensitivity, profiles, rank_metrics, spatial_diagnostics, transitions)
from data_audit import (GROUPS, KEYS, SETS, YEARS, audit_dictionary, checked_panel, cross_stage_checks,
                        load_archive, minmax, oriented_panel, sha)
from sensitivity import score_checks, shift_diagnostic, source_audit


def retrospective_baselines(oriented):
    """Benchmark feasible origins on the assembled archive, not vintage backtests."""
    results = []
    for origin in range(2016, 2024):
        historic = oriented.index.get_level_values("year") <= origin
        normalized = minmax(oriented[SETS["B"]], calibration=historic, clip=False)
        # The archive includes documented interpolation/backfill. An origin
        # dates the scale fit, but cannot reconstruct the contemporary vintage.
        constant = oriented.loc[historic, SETS["B"]].nunique().eq(1)
        available = constant.index[~constant]
        score = domains_for(normalized[available]).mean(axis=1).unstack("region")
        drift = (score.loc[origin] - score.loc[origin - 3]) / 3
        for h in (1, 3):
            if origin + h > YEARS[-1]:
                continue
            actual = score.loc[origin + h]
            for model, prediction in [("Persistence", score.loc[origin]),
                                      ("Three-year drift", score.loc[origin] + h * drift)]:
                absolute = (actual - prediction).abs()
                results.append((origin, h, model, float(absolute.mean()), len(absolute), len(available)))
    return pd.DataFrame(results, columns=["origin", "horizon", "baseline", "mae",
                                           "regions", "varying_criteria"])


def run(archive, evidence, full_panel=False, *, panel=None, pku_reference=None, legacy_prior=None):
    evidence.mkdir(parents=True, exist_ok=True)
    def save(table, name, index=False):
        table.to_csv(evidence / f"{name}.csv", index=index, float_format="%.12g", lineterminator="\n")

    if (archive is None) == (panel is None):
        raise ValueError("Supply exactly one archive or panel.")
    if archive is not None:
        books, files, raw, norm, inventory, normalized_error = load_archive(archive)
        stage1, stage2 = books["模型第一部分数据.xlsx"], books["模型第二部分数据.xlsx"]
        if legacy_prior is not None:
            raise ValueError("The original archive supplies its own legacy weight vector.")
        archived_prior = stage1["01_权重汇总"].set_index("指标代码").loc[KEYS, "AHP主观权重"]
        prior = archived_prior.to_numpy()
        audited = cross_stage_checks(books, files, raw)
        audited.update({"input_sha256": sha(archive), "normalized_legacy_max_error": normalized_error})
        save(inventory, "archive_inventory")
    else:
        raw = checked_panel(pd.read_csv(panel, float_precision="round_trip"))
        norm = minmax(oriented_panel(raw))
        stage1 = stage2 = None
        audited = {"panel_sha256": sha(panel)}
        if legacy_prior is None:
            prior = np.full(len(KEYS), 1 / len(KEYS))
        else:
            prior_series = pd.read_csv(legacy_prior, float_precision="round_trip").set_index("indicator")["weight"]
            if not prior_series.index.is_unique or set(prior_series.index) != set(KEYS):
                raise ValueError("The legacy prior must give one weight for each of the 18 indicators.")
            prior = prior_series.loc[KEYS].to_numpy()
            audited["legacy_prior_sha256"] = sha(legacy_prior)
    if not np.isfinite(prior).all() or (prior < 0).any() or not np.isclose(prior.sum(), 1, atol=1e-10, rtol=0):
        raise ValueError("Legacy prior weights must be finite, nonnegative and sum to one.")
    audited["legacy_prior"] = "archive" if archive is not None else ("uniform example" if legacy_prior is None else "supplied CSV")
    oriented = oriented_panel(raw)
    dictionary = audit_dictionary(raw, norm)
    legacy, weights, annual_entropy, legacy_weights, reproduction = legacy_comparison(norm, prior, stage1, stage2)
    audited.update(reproduction)
    audited.update({"regions": 9, "years": 15, "rows": len(raw), "criteria": len(norm.columns)})
    source_tables, source_summary = source_audit(raw, pku_reference)
    if source_tables is not None:
        save(source_tables[0], "pku_source_comparison")
        save(source_tables[1], "pku_boundary_check")
        audited.update(source_summary)

    # Record dispersion and correlations for both the historical scale and
    # annual mean-centered data. These are diagnostic, not a weight estimator.
    pooled_correlations = norm.corr()
    save(pooled_correlations, "correlations_pooled", index=True)
    save((norm - norm.groupby(level="year").transform("mean")).corr(), "correlations_centered", index=True)
    save(annual_entropy, "legacy_annual_entropy", index=True)
    save(legacy_weights, "legacy_annual_weights", index=True)
    save(weights, "weight_comparison", index=True)
    save(retrospective_baselines(oriented), "forecast_baseline_audit")
    b4 = raw["B4"].unstack()
    b4_linear3 = np.isclose(b4.iloc[1:-1].to_numpy(),
                          (b4.iloc[:-2].to_numpy() + b4.iloc[2:].to_numpy()) / 2, atol=.51, rtol=0)
    audited["b4_interior_midpoint_compatible_cells"] = int(b4_linear3.sum())
    audited["b4_interior_cells"] = int(b4_linear3.size)
    # Boundary values agreeing with a recent straight-line or full-history
    # fit are consistency diagnostics only. Missing anchor choices are not imputed anew.
    for key in ("D3", "E2"):
        w = raw[key].unstack()
        target = w.loc[2024]
        extrapolated = 2 * w.loc[2023] - w.loc[2022]
        audited[f"{key.lower()}_2024_2yr_max_abs_discrepancy"] = float((target - extrapolated).abs().max())
    (evidence / "data_checks.json").write_text(json.dumps(audited, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    dom, scores, loading = composite_designs(norm, oriented, legacy)
    base = scores["B: equal domain"]
    score_comparison = pd.DataFrame(sum((rank_metrics(base, vec, method)
                                         for method, vec in scores.items()), []))
    scores_wide = base.unstack("region")
    all_scores = pd.DataFrame(scores)
    summary = []
    for design, group in score_comparison.groupby("design", sort=False):
        score = scores[design].unstack("region")
        summary.append({
            "design": design, "tau_mean": group.tau.mean(), "tau_min": group.tau.min(),
            "tau_2024": group.tau.iloc[-1], "avg_top3_overlap": group.top3_overlap.mean(),
            "top3_overlap_2024": group.top3_overlap.iloc[-1], "top_2024": group.top3.iloc[-1],
            "regions_gaining": int((score.loc[2024] > score.loc[2010]).sum()),
        })
    deletion = leave_one_out(norm, scores)
    dictionary = dictionary.join(deletion.loc[deletion.design.eq("A")].set_index("indicator")[
        ["tau_mean", "tau_2024", "overlap_2024", "maximum_rank_change"]].add_prefix("omit_from_A_"))
    save(dictionary, "data_dictionary", index=True)
    save(score_comparison, "robustness_annual")
    save(pd.DataFrame(summary), "robustness_summary")
    save(deletion, "deletion_audit")
    save(loading, "pca_loadings")
    if full_panel:
        restricted = evidence.parent / "Data" / "restricted"
        restricted.mkdir(parents=True, exist_ok=True)
        raw.to_csv(restricted / "analysis_panel_135.csv", lineterminator="\n")
        norm.to_csv(restricted / "normalized_panel_135.csv", lineterminator="\n")
        all_scores.to_csv(restricted / "composite_scores_135.csv", lineterminator="\n")
        pd.Series(prior, index=pd.Index(KEYS, name="indicator"), name="weight").to_csv(
            restricted / "legacy_prior.csv", lineterminator="\n")

    long_gini = []
    for design in SETS:
        wide = scores[f"{design}: equal domain"].unstack("region")
        order = list(wide.loc[2010:2014].mean().sort_values().index)
        terciles = {label: order[3 * i:3 * i + 3]
                    for i, label in enumerate(["Baseline low", "Baseline middle", "Baseline high"])}
        for scheme, grouping in [("Geographical cases", GROUPS), ("Baseline score groups", terciles)]:
            frame = dagum_series(wide, grouping)
            frame["design"], frame["groups"] = design, scheme
            long_gini.append(frame.rename_axis("year").reset_index())
    gini = pd.concat(long_gini, ignore_index=True)
    save(gini, "dagum")
    thresholds, state, peer_state, counts, occupancy = transitions(scores_wide)
    save(counts, "transition_counts")
    save(occupancy, "state_occupancy")
    save(state, "fixed_states", index=True)
    save(peer_state, "rank_states", index=True)
    mobility = mobility_sensitivity(scores)
    save(mobility, "mobility_sensitivity")
    save(domain_dispersion(dom["B"]), "domain_dispersion")
    profile, centered = profiles(dom["B"], {
        "archive_A": dom["A"], "narrow_C": dom["C"],
        "without_airport_count": domains_for(norm[[c for c in SETS["B"] if c != "A1"]]),
        "without_enterprise_count": domains_for(norm[[c for c in SETS["B"] if c != "B1"]]),
        "without_policy_count": domains_for(norm[[c for c in SETS["B"] if c != "D2"]]),
        "without_lab_count": domains_for(norm[[c for c in SETS["B"] if c != "B4"]]),
        "without_fiscal_science_expenditure": domains_for(norm[[c for c in SETS["B"] if c != "D3"]]),
        "without_digital_index": domains_for(norm[[c for c in SETS["B"] if c != "E2"]]),
    })
    pairs_all, pair_summary, score_sensitivity, common_pairs = score_checks(oriented, norm, dom, domains_for)
    shifted_gini = shift_diagnostic(scores_wide)
    pair = pairs_all.loc[pairs_all["set"].eq("B") & pairs_all.scenario.eq("As specified")].copy()
    save(profile, "profiles")
    save(pair, "profile_pairs")
    save(pairs_all, "profile_pairs_all")
    save(pair_summary, "profile_pair_summary")
    save(common_pairs, "profile_pairs_common")
    save(score_sensitivity, "source_and_monetary_sensitivity")
    save(shifted_gini, "gini_zero_shift")
    save(scores_wide, "readiness_trends", index=True)

    scale_rows = []
    for cut in [2017, 2019, 2021, 2023]:
        fitted = minmax(oriented[SETS["B"]], calibration=oriented.index.get_level_values("year") <= cut)
        observed = oriented.loc[oriented.index.get_level_values("year") <= cut, SETS["B"]]
        good = observed.nunique().gt(1)
        late = fitted.loc[2024, good]
        s = domains_for(fitted.clip(0, 1)).mean(axis=1)
        for col in late:
            scale_rows.append({"through": cut, "criterion": col, "2024_rows_above_scale": (late[col] > 1).sum(),
                               "2024_rows_below_scale": (late[col] < 0).sum(),
                               "tau_2024": rank_metrics(base, s, "recalibrated")[-1]["tau"]})
    save(pd.DataFrame(scale_rows), "historical_scale_audit")

    global_moran, local_moran, matrices = spatial_diagnostics(scores_wide)
    save(global_moran, "moran_global")
    save(local_moran, "moran_local")
    matrix_long = pd.concat({name: pd.DataFrame(val, index=scores_wide.columns, columns=scores_wide.columns)
                             for name, val in matrices.items()}, names=["matrix", "focal"])
    save(matrix_long, "spatial_matrices", index=True)

    wh = legacy_weights.to_numpy()
    entropy_audit = {
        "max_annual_L1_change_year": int(legacy_weights.index[1:][np.argmax(np.abs(np.diff(wh, axis=0)).sum(axis=1))]),
        "max_annual_L1_change": float(np.abs(np.diff(wh, axis=0)).sum(axis=1).max()),
        "pooled_D1_D2_share": float(weights.loc[["D1", "D2"], "pooled_entropy"].sum()),
        "annual_entropy_2024_D1_D2_share": float(annual_entropy.loc[2024, ["D1", "D2"]].sum()),
        "legacy_annual_2024_D1_D2_share": float(legacy_weights.loc[2024, ["D1", "D2"]].sum()),
        "legacy_static_D1_D2_share": float(weights.loc[["D1", "D2"], "legacy_combined"].sum()),
        "baseline_thresholds": thresholds,
        "first_interval": [2010, 2016],
        "second_interval": [2017, 2024],
        "indicator_sets": SETS,
        "geo_groups": GROUPS,
    }
    (evidence / "analysis_settings.json").write_text(json.dumps(entropy_audit, indent=2) + "\n",
                                                       encoding="utf-8")
    return {"domains": dom, "scores": scores_wide, "alternatives": all_scores, "gini": gini,
            "states": (state, peer_state), "transitions": counts, "occupancy": occupancy, "profiles": profile,
            "profile_pairs": pair, "median_centered": centered, "robustness": pd.DataFrame(summary),
            "profile_pairs_all": pairs_all, "pair_summary": pair_summary, "common_pairs": common_pairs,
            "score_sensitivity": score_sensitivity, "shifted_gini": shifted_gini,
            "dictionary": dictionary, "settings": entropy_audit, "global_moran": global_moran,
            "local_moran": local_moran, "deletions": deletion, "audit": audited,
            "mobility_sensitivity": mobility, "pooled_correlations": pooled_correlations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--archive", type=Path, help="Authorized original input ZIP.")
    sources.add_argument("--panel", type=Path, help="Canonical 135-row CSV, or the synthetic example.")
    parser.add_argument("--pku-reference", type=Path, help="Optional 117-row external E2 comparison CSV.")
    parser.add_argument("--legacy-prior", type=Path, help="Legacy weighting input for panel mode. Defaults to a uniform example.")
    parser.add_argument("--output", type=Path, default=Path("reproduction"))
    parser.add_argument("--private-panels", action="store_true", help="Write input panels for authorized local use.")
    parser.add_argument("--no-graphics", action="store_true", help="Run numerical experiments only.")
    options = parser.parse_args()
    result = run(options.archive, options.output / "Evidence", options.private_panels,
                 panel=options.panel, pku_reference=options.pku_reference, legacy_prior=options.legacy_prior)
    if not options.no_graphics:
        from figures import make_figures
        from tables import make_tables
        make_figures(result, options.output / "Figures")
        make_tables(result, options.output / "Tables")
    print(f"Built the 135-row study. Results: {options.output.resolve()}")


if __name__ == "__main__":
    main()
