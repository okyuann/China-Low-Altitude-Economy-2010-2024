# Replication for Capability Profiles and Regional Readiness for China's Low-Altitude Economy, 2010–2024

## Revised Manuscript — December 2026

This repository accompanies the revised manuscript submitted to *Sustainability*. It supersedes the original 18/14/7-indicator implementation.

The revised analysis comprises:

- Nine Chinese provincial-level units from 2010 to 2024;
- 135 empirical region–year observations;
- Eleven indicators organized into ten scoring terms and five readiness domains;
- 10,000 joint measurement specifications for uncertainty and sensitivity analysis;
- 10,000 trajectory permutations for evaluating pairwise capability contrasts;
- External comparisons using published low-altitude economy development rankings, pilot-area designations, and civil UAS licence-holder statistics.

The repository provides empirical analytical inputs, source documentation, Python scripts, numerical outputs, and additional supplementary materials supporting the revised manuscript.

## Repository Structure

| File or directory | Description |
|---|---|
| `Data/` | Empirical input panels, variable definitions, source records, and data reconciliation materials |
| `Analysis/` | Python scripts, statistical dependencies, analytical results, and replication instructions |
| `Publication/` | Additional calculations and numerical tables supporting the manuscript |
| `Reference/` | Documentation and locators for original data sources |
| `Source_Audit_Code/` | Scripts for reconstructing and checking source data |
| `Supplementary_File_S2.zip` | Additional source verification, statistical diagnostics, robustness analyses, and external benchmark comparisons |

## Empirical Data and Indicator Construction

The benchmark analysis starts from eight scored inputs in `Data/panel.csv` and joins three additional scored series from `Data/extension_panel.csv` by region and year. The cumulative pilot-host field is retained as contextual information and does not enter the composite score.

The research and technology transaction term averages separately normalized R&D intensity and technology-market turnover intensity. The eleven indicators therefore form ten scoring terms across five readiness domains.

The data documentation describes indicator definitions, measurement units, population and area denominators, price adjustments, source locators, and transformation procedures.

See [Data/README.md](Data/README.md) for further information.

## Reproducing the Baseline Results

Install the specified Python dependencies and execute the following commands from the repository root:

```sh
python -m pip install -r Analysis/requirements.txt
python Analysis/Code/run.py
python Analysis/Code/verify_results.py
```

For a repeat calculation and byte-level verification, run:

```sh
python Analysis/Code/run.py --output replay
python Analysis/Code/verify_results.py --repeat replay
```

The analysis guide provides further details on the computational workflow and numerical outputs.

See [Analysis/README.md](Analysis/README.md).

The baseline scoring and verification procedures can be executed offline using the empirical CSV files included in the repository.

## Supplementary File S2 — Additional Revision Analyses

[Supplementary_File_S2.zip](Supplementary_File_S2.zip) provides additional analytical materials developed during the manuscript revision.

The supplementary package contains the following components:

| Component | Description |
|---|---|
| `Data/nbs_regional_crosscheck.csv` | 1,728 primary-source comparisons covering thirteen raw data series |
| `Data/rd_bulletin_crosscheck.csv` | 135 R&D intensity observations checked against fifteen annual statistical releases |
| `Publication/verify_source_coverage.py` | Independent reconstruction of all 1,485 region–year–indicator values |
| `Publication/diagnostic_loadings.csv` | Principal component loadings and indicator redundancy diagnostics |
| `Publication/design_conclusions.csv` | Robustness of major conclusions across joint measurement specifications |
| `Publication/controlled_weights.csv` | Additional controlled-weight comparisons |
| `Publication/economic_comparators.csv` | External sector benchmarks and general economic indicator comparisons |
| `Publication/annual_domain_variance.csv` | Annual domain-level covariance contributions to composite-score variance |
| `Publication/endpoint_2023_pairs.csv` | Pairwise capability comparisons using the shortened observation window |
| `Publication/endpoint_2023_profiles.csv` | Regional capability profiles under alternative historical scaling anchors |
| `Publication/sign_tolerance_2024.csv` | Sensitivity of pair classifications to numerical sign tolerances |
| `Publication/reviewer_checks.py` | Reproduction of additional diagnostic and sensitivity tables |
| `Publication/variance_and_endpoint_checks.py` | Reproduction of variance allocation, shortened-window, and sign-tolerance analyses |

### Installing Supplementary File S2

Supplementary File S2 is an incremental replication package rather than a standalone dataset or software package.

The reference repository snapshot is available at:

[Baseline replication snapshot — commit 069ec0e](https://github.com/okyuann/China-Low-Altitude-Economy-2010-2024/tree/069ec0e6987f4856a20d5c811dc2bac98437834f)

Download or clone the reference repository and extract Supplementary File S2 into its root directory, preserving the original directory structure. The package contains both additional files and updated versions of selected existing files.

After extraction, run the baseline analysis commands described above.

### Reproducing the Additional Analyses

Execute the following commands from the repository root:

```sh
python Publication/summarize_domain_growth.py
python Publication/variance_and_endpoint_checks.py
python Publication/verify_source_coverage.py
python Publication/reviewer_checks.py
```

These scripts reproduce the additional domain contribution analyses, source reconstruction checks, multivariate diagnostics, measurement uncertainty assessments, controlled-weight comparisons, and external benchmark analyses.

The additional numerical tables are stored in the `Publication/` directory. The corresponding primary-source comparisons are stored in `Data/`.

## Data Provenance and Source Verification

The regional data were assembled by the authors from published statistical and administrative records.

The original source documentation identifies publication authorities, observation years, geographical coverage, measurement units, and table or cell locations.

The supplementary source checks cover the retained indicator inputs, including civil transport airport observations, R&D intensity, technology-market transactions, invention patent grants, UAS engineering degree approvals, population, regional prices, fiscal expenditure, and telecommunications resources.

The source reconstruction procedure verifies the transformations used to construct the eleven indicators.

The optional scripts in `Source_Audit_Code/` document the reconciliation of author-compiled workbooks with original publications.

Re-running the workbook import requires the corresponding source workbooks and `openpyxl`. Re-running web-based source checks requires access to the original statistical publications.

To refresh the NBS and R&D comparisons, install the optional dependencies:

```sh
python -m pip install requests beautifulsoup4
```

Then execute:

```sh
python Source_Audit_Code/check_nbs_panel.py --output refreshed_nbs.csv
python Source_Audit_Code/check_rd_bulletins.py --output refreshed_rd.csv
```

The submitted source comparisons preserve the statistical vintages used in the manuscript. Subsequent official publications may revise historical observations.

## Version and Reproducibility Notes

The revised empirical analysis should be distinguished from earlier versions of the repository that used alternative indicator systems and analytical procedures.

The baseline repository and Supplementary File S2 together document the revised analytical workflow and the additional evidence developed during peer review.

Users should consult the relevant commit history, data documentation, and supplementary replication instructions when reproducing the results of a particular manuscript version.

The regional comparisons concern the nine selected provincial-level units and should not be interpreted as nationally representative estimates of China's low-altitude economy.

## Citation

## Manuscript Information

**Title:** Capability Profiles and Regional Readiness for China's Low-Altitude Economy, 2010–2024

**Journal:** Sustainability

**Version:** Revised manuscript, December 2026

This repository provides empirical data, source documentation, analytical scripts, numerical outputs, and supplementary materials supporting the transparency and reproducibility of the study.
