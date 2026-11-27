"""Zero-origin, source-coverage and pairwise capability diagnostics."""
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import kendalltau

from data_audit import DOMAINS, SETS, minmax

TOL = 1e-12
CLOSE_GAP = 0.05
MATERIAL_GROSS = 0.10
FOCUS_PAIRS = [("Shanghai", "Zhejiang"), ("Beijing", "Zhejiang")]
SOURCE_CHECKS = ("A1", "B1", "B4", "D2", "D3", "E2")
MONETARY = {"C1", "C2", "C3", "D3"}
SHIFTS = [0.0, 0.1, 0.25, 0.5, 1.0]


def gaps(row):
    scores = row.to_numpy()
    n = len(scores)
    spread = np.abs(scores[:, None] - scores).sum() / (n * (n - 1))
    mean = float(scores.mean())
    gini = (n - 1) * spread / (2 * n * mean) if mean > 0 else np.nan
    return mean, spread, gini


def shift_diagnostic(wide):
    records = []
    for year, row in wide.iterrows():
        mean, gap, gini = gaps(row)
        for shift in SHIFTS:
            shifted_mean, shifted_gap, shifted_gini = gaps(row + shift)
            assert np.isclose(shifted_gap, gap, atol=TOL, rtol=0)
            assert np.isclose(shifted_gini, gini * mean / (mean + shift), atol=TOL, rtol=0)
            records.append((year, shift, shifted_mean, shifted_gap, shifted_gini))
    return pd.DataFrame(records, columns=["year", "shift", "mean_shifted", "absolute_gap", "gini"])


def source_audit(raw, reference):
    if reference is None:
        return None, {}
    published = pd.read_csv(reference, float_precision="round_trip").set_index(["year", "region"]).sort_index()
    archived = raw.loc[2011:2023, "E2"].rename("archive_e2")
    if not published.index.equals(archived.index) or published["published_e2"].isna().any():
        raise ValueError("PKU reference must contain each of the 117 study units and years, 2011–2023.")
    audit = pd.concat([archived, published["published_e2"]], axis=1)
    audit["signed_difference"] = audit.archive_e2 - audit.published_e2
    audit["match_at_published_precision"] = (audit.archive_e2.round(2) == audit.published_e2.round(2))
    early = 2010
    late = 2024
    backcast = published.loc[2011, "published_e2"] ** 2 / published.loc[2012, "published_e2"]
    extrapolation = 2 * published.loc[2023, "published_e2"] - published.loc[2022, "published_e2"]
    bounds = pd.concat({
        early: pd.DataFrame({"archive_e2": raw.loc[early, "E2"], "calculated_e2": backcast,
                             "calculation": "2011^2/2012, constant first proportional growth"}),
        late: pd.DataFrame({"archive_e2": raw.loc[late, "E2"], "calculated_e2": extrapolation,
                            "calculation": "2*2023-2022, last absolute difference"}),
    }, names=["year", "region"])
    bounds["signed_difference"] = bounds.archive_e2 - bounds.calculated_e2
    info = {
        "pku_release": "September 2024 report, Table 1 (2011–2023 provincial overall index)",
        "pku_reference_url": "https://www.idf.pku.edu.cn/docs/2026-03/064a456918cf4cb789d33d6e49952e5a.pdf",
        "pku_matched": int(audit.match_at_published_precision.sum()),
        "pku_checked": len(audit),
        "pku_max_abs_difference": float(audit.signed_difference.abs().max()),
        "pku_2010_geometric_backcast_max_error": float(bounds.loc[early, "signed_difference"].abs().max()),
        "pku_2024_linear_extrapolation_max_error": float(bounds.loc[late, "signed_difference"].abs().max()),
    }
    return (audit.reset_index(), bounds.reset_index()), info


def pair_metrics(domain, wide, year):
    """Return one orientation per unordered pair, signed higher-to-lower."""
    scores = wide.loc[year].sort_values(ascending=False, kind="stable")
    block = domain.loc[year]
    rows = []
    for left, right in combinations(scores.index, 2):
        delta = (block.loc[left] - block.loc[right]) / len(block.columns)
        net, gross = abs(scores[left] - scores[right]), delta.abs().sum()
        assert abs(net - abs(delta.sum())) < TOL
        pos, neg = delta.clip(lower=0).sum(), -delta.clip(upper=0).sum()
        mixed = pos > TOL and neg > TOL
        offset = np.clip(1 - net / gross, 0, 1) if gross > TOL else np.nan
        first, second = sorted((left, right))
        rows.append({"region_i": first, "region_k": second, "higher_score": left,
                     "lower_score": right, "score_gap": net, "profile_distance": gross,
                     "cancelled_share": offset, "opposite_signs": mixed,
                     "close_pair": net <= CLOSE_GAP + TOL,
                     "gross_at_least_0_10": gross >= MATERIAL_GROSS - TOL,
                     **{d: delta.get(d, np.nan) for d in DOMAINS}})
    assert len(rows) == 36
    return pd.DataFrame(rows)


def score_checks(oriented, normalized, domain_profiles, domain_builder):
    """Use full-window scales for deletions and refit within each shorter window."""
    scenarios = []
    for design, cols in SETS.items():
        scenarios.append((design, "As specified", (), domain_profiles[design]))
        removals = [(f"Drop {k}", {k}) for k in SOURCE_CHECKS if k in cols]
        removals.extend([
            ("Drop source-uncertain series", set(SOURCE_CHECKS)),
            ("Drop monetary series", MONETARY),
        ])
        seen = set()
        for label, excluded in removals:
            dropped = tuple(c for c in cols if c in excluded)
            if not dropped or (dropped in seen and label == "Drop source-uncertain series"):
                continue
            seen.add(dropped)
            scenarios.append((design, label, dropped,
                              domain_builder(normalized[[c for c in cols if c not in dropped]])))
        for start, end in [(2011, 2023), (2018, 2023)]:
            within = oriented.loc[start:end, cols]
            varying = within.columns[within.nunique().gt(1)]
            window = domain_builder(minmax(within[varying]))
            scenarios.append((design, f"{start}–{end}, refit", tuple(c for c in cols if c not in varying), window))

    details, stats, changes = [], [], []
    for design, label, dropped, domains in scenarios:
        wide = domains.mean(axis=1).unstack("region")
        start, end = wide.index[[0, -1]]
        first, last = wide.iloc[0], wide.iloc[-1]
        pairs = pair_metrics(domains, wide, end)
        pairs.insert(0, "endpoint", end)
        pairs.insert(0, "scenario", label)
        pairs.insert(0, "set", design)
        details.append(pairs)
        close = pairs.loc[pairs.close_pair]
        named = pairs.set_index(["region_i", "region_k"])
        stats.append({
            "set": design, "scenario": label, "start_year": start, "end_year": end,
            "excluded_criteria": " ".join(dropped), "domains": " ".join(domains.columns),
            "n_pairs": len(pairs), "opposite_signs_pairs": int(pairs.opposite_signs.sum()),
            "median_gross_all": pairs.profile_distance.median(),
            "median_offset_all": pairs.cancelled_share.median(), "close_pairs": len(close),
            "close_opposite_signs": int(close.opposite_signs.sum()),
            "close_gross_at_least_0_10": int(close.gross_at_least_0_10.sum()),
            "close_median_gross": close.profile_distance.median(),
            "close_median_offset": close.cancelled_share.median(),
            "shanghai_zhejiang_offset": named.at[FOCUS_PAIRS[0], "cancelled_share"],
            "beijing_zhejiang_offset": named.at[FOCUS_PAIRS[1], "cancelled_share"],
        })
        mean0, gap0, gini0 = gaps(first)
        mean1, gap1, gini1 = gaps(last)
        tertiles = (wide.rank(axis=1, method="first", ascending=True).astype(int) - 1) // 3
        moves = int((tertiles.to_numpy()[1:] != tertiles.to_numpy()[:-1]).sum())
        changes.append({
            "set": design, "scenario": label, "start_year": start, "end_year": end,
            "excluded_criteria": " ".join(dropped), "domains": " ".join(domains.columns),
            "mean_start": mean0, "mean_end": mean1, "absolute_gap_start": gap0, "absolute_gap_end": gap1,
            "gini_start": gini0, "gini_end": gini1,
            "regions_with_gain": int((last > first).sum()),
            "endpoint_rank_tau_b": kendalltau(first, last).statistic,
            "rank_tertile_moves": moves, "rank_transitions": (len(wide) - 1) * len(wide.columns),
        })
    pairs = pd.concat(details, ignore_index=True)
    base = pairs.loc[pairs.scenario.eq("As specified")]
    common_patterns = base.groupby(["region_i", "region_k"]).agg(
        sets_with_opposite_signs=("opposite_signs", "sum"), sets_close=("close_pair", "sum")).reset_index()
    return pairs, pd.DataFrame(stats), pd.DataFrame(changes), common_patterns
