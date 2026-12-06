# Replication for Capability Profiles and Regional Readiness for China's Low-Altitude Economy, 2010–2024

The archive accompanies the revised manuscript. It includes the 135 region–year observations for nine provincial-level units, source locators, Python code and the outputs used in the paper.

## Reproduce the results

Install the pinned Python dependencies and run from this directory.

```sh
python -m pip install -r Analysis/requirements.txt
python Analysis/Code/run.py
python Analysis/Code/verify_results.py
```

For a repeat calculation and byte-level verification, run `python Analysis/Code/run.py --output replay` and then `python Analysis/Code/verify_results.py --repeat replay`. See [the analysis guide](Analysis/README.md) for output file descriptions and [the data guide](Data/README.md) for definitions, provenance and transformations.

The benchmark starts from the eight columns in `Data/panel.csv` and joins three further scored series from `Data/extension_panel.csv` by year and regional unit. The cumulative pilot-host field is contextual. The research and technology transactions term averages separately standardized R&D and technology-market intensity. The model groups ten scoring terms across five domains. This archive contains the complete numerical inputs needed to fit the models.

The optional scripts in `Source_Audit_Code/` document how the workbook and official sources were reconciled. Re-running the workbook import requires the authors' source workbooks and `openpyxl`. Re-running the web-source checks requires access to the listed primary publications. The core scoring and verification scripts run offline from the included CSVs.

Publication/ includes the revised article mean score decomposition. Run python Publication/summarize_domain_growth.py to regenerate the CSV from Analysis/Results/scores.csv.
