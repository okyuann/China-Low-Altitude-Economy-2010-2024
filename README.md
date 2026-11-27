
# Capability Profiles and Regional Readiness for China's Low-Altitude Economy, 2010–2024

## Overview

This repository provides the analytical code, data documentation, and synthetic example accompanying the manuscript:

**Capability Profiles and Regional Readiness for China's Low-Altitude Economy, 2010–2024**

Submitted to Sustainability.

## Authors

- Yueyuan Xu
- Dawei He
- Zhuoran Zhang
- Dinglong Wang
- Xinying Fan (Corresponding Author)

## Study Scope

- Study period: 2010–2024
- Study areas: 9 Chinese provincial-level units
- Panel observations: 135 region-year records
- Full indicator set: 18 indicators
- Core indicator set: 14 indicators
- Narrow indicator set: 7 indicators
- Core capability domains: 5

The five capability domains are:

1. Aviation and connectivity
2. Innovation base
3. Market base
4. Public commitment
5. Digital context

## Analytical Framework

The study examines regional readiness for the low-altitude economy through:

- Fixed-scale normalization and composite indicators
- Domain-level capability profiles
- Alternative weighting and aggregation methods
- Gini coefficients and Dagum decomposition
- Absolute pairwise score gaps
- Fixed-level and rank-based mobility analysis
- Pairwise capability offset diagnostics
- Spatial diagnostics and sensitivity analysis

## Repository Structure

- `Code/`: Python scripts for analysis, data auditing, sensitivity tests, and figure and table generation.
- `Data/example/`: Synthetic example dataset.
- `Data/data_dictionary.csv`: Indicator definitions and processing documentation.
- `Data/panel_schema.md`: Input data structure.
- `Data/source_register.csv`: Data sources and verification records.
- `requirements.txt`: Python package dependencies.
- `CITATION.cff`: Citation information.

## Software Requirements

Python 3.12

Required packages are listed in `requirements.txt`.

Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the Synthetic Example

```bash
python Code/run.py --panel Data/example/synthetic_panel_135.csv --output reproduction
```

The synthetic dataset is provided to demonstrate the computational workflow and input structure. It does not contain the empirical observations used in the manuscript and is not intended to reproduce the reported empirical results.

## Data Availability

The derived regional indicator panel and additional numerical outputs are available from the authors upon reasonable request, subject to the terms of the respective data providers.

The September 2024 Peking University Digital Financial Inclusion Index release is available directly from the original provider.

## Citation

Please cite the accompanying manuscript and the relevant repository release when using these materials.

## Publication Status

Manuscript submitted to Sustainability.
