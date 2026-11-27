# Panel and reference inputs

`--panel` expects UTF-8 CSV with columns `year,region,A1,A2,A3,A4,B1,B2,B3,B4,B5,C1,C2,C3,C4,D1,D2,D3,E1,E2` in the listed indicator order. The unique key is `year,region`. Use integer years 2010–2024 inclusive and one row each for Beijing, Tianjin, Shanghai, Jiangsu, Zhejiang, Guangdong, Sichuan, Chongqing and Shaanxi in every year. All values are finite numbers. These are the assembled values before orientation and scaling. E1 reverses direction in processing.

`--pku-reference` optionally checks a separately obtained CSV with `year,region,published_e2`. Use the 117 published provincial overall index entries for the nine cases in 2011–2023 at source precision. Use English region names as listed above. Table 1 of the provider's September 2024 release is the reference. The flag compares values at two decimals and the boundary reconstruction is recorded separately. Keep any provider download under its source terms.

`--legacy-prior` accepts an `indicator,weight` CSV in panel mode. Supply the archived prior to reproduce the three legacy benchmark series. The synthetic example defaults to a uniform prior. The archive mode reads the prior from its workbook.

The indicator dictionary describes units and coverage under A, B and C. In pair files `region_i,region_k` are alphabetical keys, and signed domain contributions are oriented from `higher_score` to `lower_score`. `cancelled_share` is a fraction and is empty for an identical profile. A domain omitted by a specification has empty contribution cells. `close_pair` uses a net gap at most 0.05. `gross_at_least_0_10` refers to the gross distance. These are descriptive cutoffs on the unit scale.
