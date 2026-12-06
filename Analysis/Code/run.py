"""Re-estimate the 2010–2024 readiness comparison and its reported checks."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2, kendalltau, rankdata, spearmanr

from exhibits import figures
from metrics import REGIONS, TOL, diagnostics, normalized, pair_details, unit_checks, write_table
from uncertainty import DRAWS, SEED, gap_sensitivity, monte_carlo, profile_inference


ROOT = Path(__file__).resolve().parents[2]
YEARS = np.arange(2010, 2025)
NAMES = ["Aviation and connectivity", "Innovation", "Market", "Public commitment", "Digital context"]
ADDED = ["technology_market_gdp_pct", "uas_degree_approvals_cumulative_per_million", "optical_cable_km_per_km2"]
SHARED = ["rd_gdp_pct", "technology_market_gdp_pct"]


def indexed(path):
    frame = pd.read_csv(path).set_index(["year", "region"]).sort_index()
    if not frame.index.is_unique:
        raise ValueError(f"Duplicate region-years in {path.name}")
    return frame


def inputs(folder):
    path = folder / "panel.csv"
    frame = indexed(path)
    meta = pd.read_csv(folder / "dictionary.csv").set_index("indicator")
    added = indexed(folder / "extension_panel.csv")
    added_meta = pd.read_csv(folder / "extension_dictionary.csv").set_index("indicator")
    if not added.index.equals(frame.index):
        raise ValueError("Expanded indicators must cover exactly the base panel's region-years.")
    frame = frame.join(added[ADDED], validate="one_to_one")
    meta = pd.concat([meta,added_meta.loc[ADDED]]).sort_values("domain", key=lambda x: x.map(NAMES.index), kind="stable")
    expected = pd.MultiIndex.from_product([YEARS, REGIONS], names=["year", "region"])
    if not frame.index.equals(expected) or not meta.index.is_unique or set(meta.index) != set(frame.columns):
        raise ValueError("Expected 135 balanced region-years and one definition per scoring indicator.")
    if set(meta.domain) != set(NAMES) or not meta.direction.isin([1, -1]).all():
        raise ValueError("Expected five defined readiness domains and valid indicator directions.")
    if not np.isfinite(frame.to_numpy(float)).all():
        raise ValueError("All scored cells must be finite.")
    return frame[meta.index], meta


def preconstruction(raw, meta, folder):
    """Compute multivariate diagnostics before applying the proposed weights."""
    diagnostics(raw, folder, "input")
    rows, loadings, alpha = [], [], []
    for mode, block in [
        ("pooled", raw),
        ("year_demeaned", raw - raw.groupby(level="year").transform("mean")),
    ]:
        corr = block.corr()
        eigenvalues, eigenvectors = np.linalg.eigh(corr.to_numpy())
        eigenvalues, eigenvectors = eigenvalues[::-1], eigenvectors[:, ::-1]
        if eigenvalues[-1] <= 0:
            raise ValueError("Correlation matrix is not positive definite.")
        precision = np.linalg.inv(corr)
        partial = -precision / np.sqrt(np.outer(precision.diagonal(), precision.diagonal()))
        n, p = block.shape
        off = np.triu_indices(p, k=1)
        sum_corr = np.square(corr.to_numpy()[off]).sum()
        sum_partial = np.square(partial[off]).sum()
        kmo = sum_corr / (sum_corr + sum_partial)
        stat = -(n - 1 - (2*p + 5)/6) * np.log(eigenvalues).sum()
        df = p*(p-1)//2
        rows.append([mode, n, p, kmo, stat, df, chi2.sf(stat, df), eigenvalues[0]/p, eigenvalues[1]/p])
        for number, (value, vector) in enumerate(zip(eigenvalues, eigenvectors.T), 1):
            orientation = np.sign(vector[np.argmax(abs(vector))])
            loadings.extend([mode, number, value, name, coefficient * np.sqrt(value) * orientation]
                            for name, coefficient in zip(block.columns, vector))
        for domain in NAMES:
            labels = meta.index[meta.domain.eq(domain)]
            k = len(labels)
            internal_r = corr.loc[labels, labels].to_numpy()[np.triu_indices(k,k=1)].mean() if k > 1 else np.nan
            reliability = k*internal_r/(1+(k-1)*internal_r) if k > 1 else np.nan
            alpha.append([mode, domain, k, internal_r, reliability])
    scale = pd.DataFrame(rows, columns=["sample", "rows", "indicators", "kmo", "bartlett_chisq",
          "bartlett_df", "bartlett_independence_reference_p", "pc1_share", "pc2_share"])
    write_table(scale, folder, "dimensionality")
    write_table(pd.DataFrame(loadings, columns=["sample", "component", "eigenvalue", "indicator",
                                               "correlation_loading"]), folder, "pca_loadings")
    write_table(pd.DataFrame(alpha, columns=["sample", "domain", "items", "within_domain_r",
                                           "standardized_alpha"]), folder, "within_domain")
    return scale


def score_index(values, groups):
    return np.stack([values[:, g].mean(axis=1) for g in groups], axis=-1)


def slots(x, meta):
    """Keep research inputs and technology transactions at one shared weight."""
    blocks, groups, records = {}, [], []
    for domain in NAMES:
        items = meta.index[meta.domain.eq(domain)].tolist()
        if not items:
            continue
        shared = [ind for ind in SHARED if ind in items]
        units = {}
        if shared:
            units["research_and_technology_transactions"] = shared
        units.update({item:[item] for item in items if item not in shared})
        groups.append(np.arange(len(blocks),len(blocks)+len(units)))
        for name, selected in units.items():
            blocks[name] = x[selected].mean(axis=1)
            records.extend([list(blocks).index(name), name, domain, item, 1/len(selected), 1/len(units)]
                           for item in selected)
    mapping = pd.DataFrame(records,columns=["position_zero_based","scoring_term","domain","indicator",
                                           "indicator_share_within_term","term_share_within_domain"])
    return pd.DataFrame(blocks), groups, mapping


def total_from_array(values, index, meta):
    block, groups, _ = slots(pd.DataFrame(values, index=index, columns=meta.index), meta)
    return score_index(block.to_numpy(), groups)


def as_cube(values, years=YEARS):
    return values.reshape(len(years), len(REGIONS), -1)


def annual_descriptives(score, narrower, folder):
    ranks = rankdata(-score, axis=1)
    narrow_ranks = rankdata(-narrower, axis=1)
    _, gaps, _, _ = pair_details(score[..., None])
    _, narrow_gaps, _, _ = pair_details(narrower[..., None])
    annual = pd.DataFrame({
        "year": YEARS, "mean_score": score.mean(axis=1), "absolute_mean_pair_gap": gaps.mean(axis=1),
        "absolute_median_pair_gap": np.median(gaps, axis=1), "score_range": np.ptp(score, axis=1),
        "parsimonious_mean": narrower.mean(axis=1),
        "parsimonious_absolute_mean_pair_gap": narrow_gaps.mean(axis=1),
        "parsimonious_rank_rho": [spearmanr(a, b).statistic for a, b in zip(ranks, narrow_ranks)],
    })
    write_table(annual, folder, "annual_descriptives")
    moves = pd.DataFrame({
        "region": np.tile(REGIONS, len(YEARS)-1), "start_year": np.repeat(YEARS[:-1], len(REGIONS)),
        "end_year": np.repeat(YEARS[1:], len(REGIONS)), "rank_start": ranks[:-1].ravel(),
        "rank_end": ranks[1:].ravel(), "absolute_rank_move": abs(np.diff(ranks, axis=0)).ravel(),
    })
    write_table(moves, folder, "rank_moves")
    return annual, moves


def contrast_examples(pairs):
    end = pairs.loc[pairs.year.eq(YEARS[-1])]
    qualify = end.loc[end.qualifies].sort_values(["gross_distance", "net_gap"], ascending=[False, True])
    examples = qualify.head(1)
    if examples.empty:
        examples = end.loc[end.mixed_signs & end.net_gap.le(.05 + TOL)].nlargest(1, "gross_distance")
    original = end.loc[end.region_i.eq("Shanghai") & end.region_j.eq("Zhejiang")]
    return pd.concat([examples, original]).drop_duplicates(["region_i", "region_j"])


def correlations(a, b):
    return [float(spearmanr(a, b).statistic), float(kendalltau(a, b).statistic)]


def targeted(raw, meta, minmax, scores, source, folder):
    x = pd.DataFrame(minmax, index=raw.index, columns=meta.index)
    choices = {
        "Only transport-airport density in aviation": ["passengers_per_resident"],
        "Only throughput per resident in aviation": ["transport_airports_per_10000_km2"],
        "Omit technology transactions": ["technology_market_gdp_pct"],
        "Omit cumulative UAS degree approvals": ["uas_degree_approvals_cumulative_per_million"],
        "Omit optical cable density": ["optical_cable_km_per_km2"],
        "Only fixed broadband in digital": ["mobile_per_100","optical_cable_km_per_km2"],
        "Only mobile subscriptions in digital": ["broadband_per_100","optical_cable_km_per_km2"],
        "Only optical cable density in digital": ["broadband_per_100","mobile_per_100"],
        "Omit digital context": meta.index[meta.domain.eq("Digital context")],
        "Omit public commitment": meta.index[meta.domain.eq("Public commitment")],
        "Omit household market context": meta.index[meta.domain.eq("Market")],
    }
    rows = []
    baseline = scores.xs(2024).score
    for design, omit in choices.items():
        selected = meta.drop(index=omit)
        b, g, _ = slots(x, selected)
        result = pd.Series(score_index(b.to_numpy(),g).mean(axis=1), index=raw.index)
        endpoint = result.xs(2024)
        rho, tau = correlations(endpoint, baseline)
        rows.extend([design, 2024, r, score, rank, rho, tau]
                    for r, score, rank in zip(endpoint.index, endpoint, rankdata(-endpoint)))
    airport = "transport_airports_per_10000_km2"
    alternative = indexed(source/"airport_per_capita.csv").reindex(raw.index)
    population_density = alternative["transport_airports_per_million"]
    a = raw.assign(**{airport: population_density})
    normalized_alternative, _ = normalized(a, meta.direction)
    endpoint = total_from_array(normalized_alternative, raw.index, meta).mean(axis=-1)[-len(REGIONS):]
    rho, tau = correlations(endpoint, baseline)
    rows.extend(["Scale transport-airport count by population", 2024, r, score, rank, rho, tau]
                for r, score, rank in zip(REGIONS, endpoint, rankdata(-endpoint)))
    rd_vintage = indexed(source/"rd_revision_2023.csv")
    a = raw.copy()
    a.loc[rd_vintage.index, "rd_gdp_pct"] = rd_vintage["rd_gdp_pct"]
    restandardized, _ = normalized(a, meta.direction)
    vintage_scores = pd.Series(total_from_array(restandardized, raw.index, meta).mean(axis=1), index=raw.index)
    endpoint = vintage_scores.xs(2024)
    rho, tau = correlations(endpoint, baseline)
    rows.extend(["Use revised 2023 R&D bulletin comparison", 2024, r, score, rank, rho, tau]
                for r, score, rank in zip(endpoint.index, endpoint, rankdata(-endpoint)))
    vintage = scores[["score","rank"]].rename(columns={"score":"release_score","rank":"release_rank"})
    vintage["revised_score"] = vintage_scores
    vintage["revised_rank"] = vintage_scores.groupby(level="year").rank(ascending=False)
    write_table(vintage, folder, "rd_vintage_sensitivity", index=True)
    sensitivity = pd.DataFrame(rows, columns=["design", "year", "region", "score", "rank",
                                             "rho_vs_baseline", "tau_b_vs_baseline"])
    write_table(sensitivity, folder, "targeted_sensitivity")
    ga = indexed(source / "supplemental_ga.csv")
    recent = raw.join(ga[["ga_sites_per_10000_km2"]], how="inner", validate="one_to_one")
    if len(recent) != 27 or recent.isna().any().any():
        raise ValueError("The registered general aviation check requires all nine cases, 2022–2024.")
    result = recent.copy().iloc[:, 0:0]
    for label, frame, metadata in [
        ("transport_only", recent[raw.columns], meta),
        ("include_registered_ga", recent,
         pd.concat([meta, pd.DataFrame({"domain": [NAMES[0]], "direction": [1]},
                                       index=["ga_sites_per_10000_km2"])], axis=0)),
    ]:
        values, _ = normalized(frame[metadata.index], metadata.direction)
        profile = total_from_array(values,frame.index,metadata)
        result[label] = profile.mean(axis=-1)
        result[label + "_aviation"] = profile[:, 0]
        result[label + "_rank"] = result[label].groupby(level="year").rank(ascending=False)
    write_table(result, folder, "matched_recent_ga", index=True)
    ga_agreement = []
    for year, sample in result.groupby(level="year"):
        rho, tau = correlations(sample.transport_only, sample.include_registered_ga)
        ga_agreement.append([year, rho, tau, abs(sample.transport_only_rank-sample.include_registered_ga_rank).max()])
    agreement = pd.DataFrame(ga_agreement, columns=["year", "rank_rho", "rank_tau_b", "largest_rank_change"])
    write_table(agreement, folder, "matched_recent_ga_agreement")
    return sensitivity, agreement, result


def monetary_diagnostics(path, folder):
    monetary = indexed(path)
    rows = []
    for values in ("nominal", "real"):
        data = monetary[[f"{values}_grp_per_resident", f"{values}_income_per_resident"]]
        for first in [2010, 2013]:
            window = data.loc[first:]
            for mode, sample in [("pooled", window),
                                 ("year_demeaned", window-window.groupby(level="year").transform("mean"))]:
                n = sample.dropna().shape[0]
                r = sample.corr().iloc[0, 1]
                rows.append([values, first, mode, n, r, 1/(1-r*r)])
    frame = pd.DataFrame(rows, columns=["prices", "first_year", "sample", "rows", "pearson_r", "two_indicator_vif"])
    write_table(frame, folder, "monetary_diagnostics")
    return frame


def external_validation(source, scores, recent, simulated_ranks, folder):
    external = pd.read_csv(source/"external.csv")
    pilot = indexed(source/"caac_licensed_pilots.csv")
    population = indexed(source/"raw_cells.csv").population_10k.loc[pilot.index]
    if len(pilot) != len(REGIONS) or not population.gt(0).all():
        raise ValueError("Nine documented, positive population denominators required for CAAC densities.")
    pilots_total = pilot.assign(metric="CAAC UAS licence-holder count", benchmark=pilot.uas_pilots)
    pilots_rate = pilot.assign(metric="CAAC UAS licence holders per 10,000 residents",
                               benchmark=pilot.uas_pilots/population)
    external = pd.concat([external, pilots_total.reset_index(), pilots_rate.reset_index()], ignore_index=True)
    if external.duplicated(["year", "region", "metric"]).any() or not np.isfinite(external.benchmark).all():
        raise ValueError("External records must be finite and unique.")
    matched = external.merge(scores[["score"]].reset_index(), on=["year", "region"], validate="many_to_one")
    matched = matched.merge(recent[["include_registered_ga"]].reset_index(), how="left",
                            on=["year", "region"], validate="many_to_one")
    write_table(matched, folder, "external_matched")
    rows, deletion = [], []
    for (metric, year), sample in matched.groupby(["metric", "year"], sort=False):
        sample = sample.sort_values("region")
        if sample.benchmark.nunique() <= 1:
            continue
        observed = sample.benchmark.to_numpy()
        rho, tau = correlations(sample.score, observed)
        r = simulated_ranks[:, int(year)-int(YEARS[0]), [REGIONS.index(v) for v in sample.region]]
        r = rankdata(-r, axis=1)
        centered = r-r.mean(axis=1, keepdims=True)
        b = rankdata(observed)
        b = b-b.mean()
        mc = (centered @ b)/(np.linalg.norm(centered, axis=1) * np.linalg.norm(b))
        q = np.nanquantile(mc, [.05, .5, .95])
        binary = set(observed) == {0, 1}
        top3 = len(set(sample.nlargest(3, "score").region) &
                   set(sample.nlargest(3, "benchmark").region)) if not binary else np.nan
        diff = sample.loc[observed == 1, "score"].median()-sample.loc[observed == 0, "score"].median() if binary else np.nan
        rho_ga = correlations(sample.include_registered_ga, observed)[0] if sample.include_registered_ga.notna().all() else np.nan
        rows.append([year, metric, len(sample), rho, tau, top3, diff, *q, rho_ga])
        for row in sample.index:
            keep = sample.drop(row)
            if keep.benchmark.nunique() > 1:
                deletion.append([year, metric, sample.at[row, "region"], *correlations(keep.score, keep.benchmark)])
    frame = pd.DataFrame(rows, columns=["year", "metric", "n", "spearman_rho", "kendall_tau_b", "common_top_three",
                                      "binary_median_difference", "mc_p05_rho", "mc_median_rho", "mc_p95_rho",
                                      "recent_ga_index_rho"])
    write_table(frame, folder, "external_validation")
    write_table(pd.DataFrame(deletion, columns=["year", "metric", "omitted_region", "rho", "tau_b"]),
                folder, "external_leave_one_out")
    return frame


def json_records(frame):
    return json.loads(frame.to_json(orient="records", double_precision=12))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "Data")
    parser.add_argument("--output", type=Path, default=ROOT / "Analysis")
    args = parser.parse_args()
    folder = args.output / "Results"
    folder.mkdir(parents=True, exist_ok=True)
    source = args.data
    unit_checks()
    raw, meta = inputs(source)
    quality = preconstruction(raw * meta.direction, meta, folder)
    transform = normalized(raw, meta.direction)
    normalized_frame = pd.DataFrame(transform[0], index=raw.index, columns=raw.columns)
    baseline_terms, groups, weights_by_term = slots(normalized_frame,meta)
    ordinal_terms, _, _ = slots(pd.DataFrame(transform[1], index=raw.index, columns=raw.columns),meta)
    diagnostics(baseline_terms, folder, "scoring_terms")
    write_table(weights_by_term,folder,"term_dictionary")
    profile = as_cube(score_index(baseline_terms.to_numpy(), groups))
    score = profile.mean(axis=-1)
    w = weights_by_term.set_index("indicator").loc[meta.index]
    weights = w.indicator_share_within_term * w.term_share_within_domain / len(groups)
    np.testing.assert_allclose(transform[0] @ weights, score.ravel(), atol=TOL)
    write_table(meta.assign(baseline_weight=weights), folder, "indicator_weights", index=True)
    write_table(normalized_frame,folder,"normalized_indicators",index=True)
    scores = pd.DataFrame(profile.reshape(-1, len(NAMES)), index=raw.index, columns=NAMES).assign(
        score=score.ravel(), rank=rankdata(-score, axis=1).ravel())
    write_table(scores, folder, "scores", index=True)
    lean = [column for column in raw if column not in ADDED]
    lean_block, lean_groups, _ = slots(normalized_frame,meta.loc[lean])
    lean_scores = as_cube(score_index(lean_block.to_numpy(),lean_groups)).mean(axis=-1)
    annual, moves = annual_descriptives(score, lean_scores, folder)
    mc, ranks = monte_carlo([baseline_terms.to_numpy(),ordinal_terms.to_numpy()],groups,NAMES,YEARS,score,folder)
    profile_inference(profile, NAMES, YEARS, folder)
    gap_sensitivity(profile, NAMES, YEARS, folder)
    sensitivity, ga_agreement, recent = targeted(raw, meta, transform[0], scores, source, folder)
    money = monetary_diagnostics(source / "monetary_audit.csv", folder)
    external = external_validation(source, scores, recent, ranks, folder)
    pairs = pd.read_csv(folder / "pair_details.csv")
    examples = contrast_examples(pairs)
    write_table(examples, folder, "illustrated_pairs")
    endpoint = scores.xs(2024).reset_index().merge(mc.loc[mc.year.eq(2024)], on="region").sort_values("rank")
    endpoint = endpoint.assign(**{f"median_gap_{name}": endpoint[name] - endpoint[name].median() for name in NAMES})
    write_table(endpoint, folder, "endpoint_summary")
    figures(raw * meta.direction, meta, NAMES, scores, annual, mc, pairs, examples, args.output / "Figures")
    permutation = pd.read_csv(folder / "permutation.csv")
    thresholds = pd.read_csv(folder / "pair_grid.csv").query("year == 2024")
    peer = pd.read_csv(folder / "gap_sensitivity.csv")
    flag_summary = peer.groupby(["region","domain"]).flag.agg(["sum","count"]).reset_index()
    summary = {
        "rows": len(raw), "years": YEARS.tolist(), "draws": DRAWS, "model_seed": SEED,
        "permutation_seed": SEED+1, "specification": list(meta.index), "narrow_specification": lean,
        "annual": json_records(annual), "endpoint": json_records(endpoint),
        "rank_moves": {"total": len(moves), "unchanged": int(moves.absolute_rank_move.eq(0).sum()),
                       "largest": float(moves.absolute_rank_move.max())},
        "examples": json_records(examples), "permutation": json_records(permutation),
        "thresholds_2024": json_records(thresholds), "dimensionality": json_records(quality),
        "sensitivity": json_records(sensitivity.drop_duplicates("design")),
        "monetary": json_records(money), "external": json_records(external),
        "matched_ga": json_records(ga_agreement), "gap_stability": json_records(flag_summary),
        "input_sha256": {name: hashlib.sha256((source/name).read_bytes()).hexdigest() for name in
                         ["panel.csv","dictionary.csv","extension_panel.csv","extension_dictionary.csv",
                          "monetary_audit.csv","supplemental_ga.csv",
                          "airport_per_capita.csv","external.csv","rd_revision_2023.csv",
                          "raw_cells.csv","caac_licensed_pilots.csv"]},
    }
    (folder/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(f"{len(raw)} region-years, {DRAWS} joint model draws and {DRAWS} trajectory permutations.")


if __name__ == "__main__":
    main()
