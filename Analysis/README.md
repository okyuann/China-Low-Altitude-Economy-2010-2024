# Empirical reproduction

Python 3.13.9 and the versions in `requirements.txt` were used for the paper. Run from the archive root, where `Data/` and `Analysis/` sit side by side.

```sh
python -m pip install -r Analysis/requirements.txt
python Analysis/Code/run.py
python Analysis/Code/verify_results.py
```

For a second complete run in a fresh directory, followed by file and independent arithmetic checks:

```sh
python Analysis/Code/run.py --output replay
python Analysis/Code/verify_results.py --repeat replay
```

The script checks the balanced panel, indicator dictionary, score bounds, fitted min–max scaling, top-three frequencies and design choices. The alternate verifier recomputes each domain score, composite and rank with Decimal arithmetic. It also checks the 540 region-pair distances, threshold flags, annual gaps and the 135 model rank interval records.

| Result | File(s) under `Analysis/Results/` |
|---|---|
| Input diagnostics | `input_correlation_pooled.csv`, `input_correlation_year_demeaned.csv`, `input_vif.csv`, `dimensionality.csv`, `pca_loadings.csv`, `within_domain.csv`, `monetary_diagnostics.csv` |
| Score construction and trends | `normalized_indicators.csv`, `indicator_weights.csv`, `scores.csv`, `annual_descriptives.csv`, `rank_moves.csv` |
| Model uncertainty | `mc_designs.csv`, `mc_intervals.csv`, `endpoint_summary.csv`, `targeted_sensitivity.csv` |
| Profile comparisons | `pair_details.csv`, `pair_grid.csv`, `permutation.csv`, `permutation_counts.csv`, `illustrated_pairs.csv`, `gap_sensitivity.csv` |
| Auxiliary observations and series | `matched_recent_ga.csv`, `matched_recent_ga_agreement.csv`, `rd_vintage_sensitivity.csv`, `external_matched.csv`, `external_validation.csv`, `external_leave_one_out.csv` |

The model uses the same design in every year of each of 10,000 draws. Recorded design positions are zero-based in `term_dictionary.csv`. This maps the eleven measured series to ten scoring terms. Research expenditure intensity and technology transactions as a share of GRP enter the same term after separate normalization. Their average carries the same Innovation weight as the invention term and the degree-approval term. Simulation draws keep or omit both inputs to the research/transactions term together. The rank 5th–95th percentiles describe measurement-design sensitivity. The conditional close-and-different share in the pair stability file uses arithmetic min–max draws, so threshold scale and score decomposition match the baseline. Province permutations move intact annual trajectories within a domain and retain the first domain as the reference. Reported permutation tail probabilities use the plus-one correction.

The eleven-indicator baseline fits all 135 observations jointly. In the earlier eight-indicator comparison, the innovation domain uses research intensity and invention grants, and the digital domain uses fixed broadband and mobile penetration. It uses the same per-indicator scales. The separate sensitivity to observed general aviation airport counts refits both recent variants on identical 2022–2024 rows and compares ranks between them. Raw and transformed GDP and disposable income are kept in the data audit. Their correlation and two-variable VIF are computed with and without the early years preceding the integrated household survey.

Six results figures are produced in `Analysis/Figures/`. Authoring source and compilation files for the manuscript are distributed separately. The source register identifies the primary official records and workbook row/column lineage.
