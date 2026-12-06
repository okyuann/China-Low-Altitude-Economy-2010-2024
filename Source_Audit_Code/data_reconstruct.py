"""Extract and check the scored panel against the two author workbooks.

Run with the two Excel paths in raw, processed order. Output goes to
Revision_V2/Data by default. The Excel inputs are opened read-only.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from openpyxl import load_workbook


REGIONS = {
    "北京": "Beijing", "天津": "Tianjin", "上海": "Shanghai", "江苏": "Jiangsu",
    "浙江": "Zhejiang", "广东": "Guangdong", "四川": "Sichuan", "重庆": "Chongqing",
    "陕西": "Shaanxi",
}
COUNTS = (
    "transport_airports", "sunshine_hours", "precipitation_mm",
    "passenger_movements_10k", "cities_positive", "cities_covered",
    "hightech_zone_firms", "he_institutions", "uas_new_degrees",
    "domestic_all_grants", "domestic_invention_grants", "rd_100m",
    "rd_gdp_pct", "technology_market_turnover_100m", "nominal_grp_per_resident",
    "nominal_retail_100m", "nominal_income_per_resident", "reported_area_km2",
    "fixed_area_km2", "pilot_new_designation", "pilot_cumulative_designation",
    "regulation_title_hits", "work_report_mention", "fiscal_st_100m",
    "broadband_10k", "mobile_per_100", "optical_cable_km", "trade_usd_thousand",
    "population_10k", "nominal_grp_100m", "grp_growth_index",
    "regional_cpi_previous100", "fiscal_budget_100m", "usd_fx_per_100",
)
RAW_POS = dict(zip(COUNTS, [*range(2, 30), *range(31, 37)], strict=True))

INDICATORS = [
    ("transport_airports_per_10000_km2", "Aviation and connectivity",
     "Civil transport airports with positive passenger movements", "airports/10,000 km2",
     "Transport airport count × 10,000 / fixed 2018 land area"),
    ("passengers_per_resident", "Aviation and connectivity",
     "Civil transport-airport passenger movements per resident", "passenger movements/resident",
     "Passenger throughput in ten thousands / year-end residents in ten thousands"),
    ("rd_gdp_pct", "Innovation", "Official R&D expenditure intensity", "%",
     "Published provincial R&D expenditure as a share of gross regional product"),
    ("inventions_per_10000", "Innovation", "Domestic invention grants per 10,000 residents",
     "grants/10,000 residents", "Domestic invention grants / year-end residents in ten thousands"),
    ("real_retail_per_resident", "Market", "Real retail sales per resident",
     "2010 CNY/resident", "Retail sales in CNY 100 million × 10,000 / residents in ten thousands / chained CPI relative to 2010"),
    ("fiscal_st_pct", "Public commitment", "Science and technology share of local public spending",
     "%", "Local general public budget science and technology expenditure × 100 / total expenditure on the same basis"),
    ("broadband_per_100", "Digital context", "Fixed broadband subscriptions per 100 residents",
     "subscriptions/100 residents", "Fixed broadband subscribers in ten thousands × 100 / residents in ten thousands"),
    ("mobile_per_100", "Digital context", "Mobile telephone subscriptions per 100 residents",
     "subscriptions/100 residents", "Published provincial mobile telephone penetration rate"),
]

EXTENSION = [
    ("technology_market_gdp_pct", "Innovation", "Technology-market turnover as a share of GRP", "%",
     "Annual booked technology-market contract turnover × 100 / same-year nominal GRP"),
    ("optical_cable_km_per_km2", "Digital context", "Optical fibre cable density", "km of cable/km2",
     "Total reported optical cable route length / fixed 2018 provincial land area"),
    ("pilot_designation_cumulative", "Public commitment", "Host of at least one documented national pilot designation", "binary",
     "Province has hosted a program site in the NDRC 2017 general aviation demonstration list or a CAAC 2020/2022 test-base list, as of that year"),
    ("uas_degree_approvals_cumulative_per_million", "Innovation",
     "Cumulative UAS engineering degree approvals per million residents", "approvals/million residents",
     "Cumulative new approval/registration sites for degree code 082009T through the annual announcement year / current year-end population in millions"),
]


def read_workbook(path):
    with path.open("rb") as stream:
        workbook = load_workbook(stream, read_only=True, data_only=True)
        return [list(sheet.values) for sheet in workbook.worksheets]


def rows_by_key(rows):
    keyed = {(int(values[1]), REGIONS[values[0]]): (row_number, values)
             for row_number, values in enumerate(rows[1:], 2)}
    expected = {(year, region) for year in range(2010, 2025) for region in REGIONS.values()}
    assert len(keyed) == len(rows) - 1 and keyed.keys() == expected
    return keyed


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def write_csv(path, rows, fieldnames=None):
    if fieldnames is None:
        fieldnames = list(rows[0])
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def reconstruct(raw_path, proc_path, previous_path, out):
    [raw_rows, sources] = read_workbook(raw_path)
    [proc_rows] = read_workbook(proc_path)
    raw = rows_by_key(raw_rows)
    proc = rows_by_key(proc_rows)
    keyed = {(year, region): {name: float(row[index]) for name, index in RAW_POS.items()}
             for (year, region), (_, row) in raw.items()}
    panel, extracted, money, differences, context, airports, extension = [], [], [], [], [], [], []
    for region in sorted(REGIONS.values()):
        cpi = 1
        volume = keyed[2010, region]["nominal_grp_100m"]
        uas_approvals = 0
        for year in range(2010, 2025):
            key = (year, region)
            values = keyed[key]
            assert all(math.isfinite(value) and value >= 0 for value in values.values()), key
            assert all(values[column] > 0 for column in (
                "population_10k", "fiscal_budget_100m", "fixed_area_km2",
                "regional_cpi_previous100", "grp_growth_index")), key
            assert values["transport_airports"].is_integer()
            assert values["fiscal_st_100m"] <= values["fiscal_budget_100m"]
            if year > 2010:
                cpi *= values["regional_cpi_previous100"] / 100
                volume *= values["grp_growth_index"] / 100
            pop = values["population_10k"]
            uas_approvals += values["uas_new_degrees"]
            keys = {"year": year, "region": region}
            scored = {
                **keys,
                "transport_airports_per_10000_km2": values["transport_airports"] * 10_000 / values["fixed_area_km2"],
                "passengers_per_resident": values["passenger_movements_10k"] / pop,
                "rd_gdp_pct": values["rd_gdp_pct"],
                "inventions_per_10000": values["domestic_invention_grants"] / pop,
                "real_retail_per_resident": values["nominal_retail_100m"] * 10_000 / pop / cpi,
                "fiscal_st_pct": 100 * values["fiscal_st_100m"] / values["fiscal_budget_100m"],
                "broadband_per_100": 100 * values["broadband_10k"] / pop,
                "mobile_per_100": values["mobile_per_100"],
            }
            # Apply the linked implicit GRP deflator to the published
            # per-capita series, which uses the national accounts denominator.
            grp_deflator = values["nominal_grp_100m"] / volume
            monetary = {
                **keys,
                "nominal_grp_per_resident": values["nominal_grp_per_resident"],
                "nominal_income_per_resident": values["nominal_income_per_resident"],
                "real_grp_per_resident": values["nominal_grp_per_resident"] / grp_deflator,
                "real_income_per_resident": values["nominal_income_per_resident"] / cpi,
                "cpi_2010_100": 100 * cpi,
                "nominal_retail_per_resident": values["nominal_retail_100m"] * 10_000 / pop,
                "real_retail_per_resident": scored["real_retail_per_resident"],
                "real_fiscal_st_per_resident": values["fiscal_st_100m"] * 10_000 / pop / cpi,
                "fiscal_st_pct": scored["fiscal_st_pct"],
                "integrated_income_survey_period": int(year >= 2013),
            }
            checks = {
                "transport_airports_per_10000_km2": (3, 1),
                "passengers_per_resident": (4, 0.0001),
                "rd_gdp_pct": (15, 1),
                "inventions_per_10000": (13, 1),
                "real_retail_per_resident": (19, 1),
                "fiscal_st_pct": (28, 1),
                "broadband_per_100": (30, 1),
                "mobile_per_100": (31, 1),
                "real_grp_per_resident": (17, 1),
                "real_income_per_resident": (20, 1),
                "cpi_2010_100": (37, 1),
                "real_fiscal_st_per_resident": (27, 1),
            }
            rownum, supplied = proc[key]
            calculated = {**scored, **monetary}
            for column, (index, conversion) in checks.items():
                ref = float(supplied[index]) * conversion
                differences.append({**keys, "column": column, "rebuilt": calculated[column],
                                    "processed_in_panel_units": ref, "absolute_difference": abs(calculated[column] - ref),
                                    "processed_excel_row": rownum,
                                    "processed_header": proc_rows[0][index]})
            panel.append(scored)
            extension.append({
                **keys,
                "technology_market_gdp_pct": values["technology_market_turnover_100m"] * 100 / values["nominal_grp_100m"],
                "optical_cable_km_per_km2": values["optical_cable_km"] / values["fixed_area_km2"],
                "pilot_designation_cumulative": int(values["pilot_cumulative_designation"]),
                "uas_degree_approvals_cumulative_per_million": uas_approvals * 100 / pop,
            })
            airports.append({**keys, "transport_airports_per_million": values["transport_airports"] * 100 / pop})
            money.append(monetary)
            extracted.append({**keys, "raw_excel_row": raw[key][0], **values})
            context.append({
                **keys,
                "uas_new_degree_sites": int(values["uas_new_degrees"]),
                "uas_new_degree_sites_per_million": 100 * values["uas_new_degrees"] / pop,
                "cities_with_represented_firms_pct": 100 * values["cities_positive"] / values["cities_covered"],
                "policy_new_flag": int(values["pilot_new_designation"]),
                "policy_ever_flag": int(values["pilot_cumulative_designation"]),
            })
    def ordered(rows):
        return sorted(rows, key=lambda row: (row["year"], row["region"]))
    write_csv(out / "panel.csv", ordered(panel))
    write_csv(out / "extension_panel.csv", ordered(extension))
    write_csv(out / "extension_dictionary.csv", [
        {"indicator": name, "domain": domain, "label": label, "unit": unit, "direction": 1, "transformation": transform}
        for name, domain, label, unit, transform in EXTENSION])
    write_csv(out / "airport_per_capita.csv", ordered(airports))
    write_csv(out / "raw_cells.csv", ordered(extracted))
    write_csv(out / "monetary_audit.csv", ordered(money))
    write_csv(out / "workbook_reconciliation.csv", ordered(differences))
    write_csv(out / "sector_context.csv", ordered(context))
    write_csv(out / "dictionary.csv", [
        {"indicator": name, "domain": domain, "label": label, "unit": unit, "direction": 1, "transformation": transform}
        for name, domain, label, unit, transform in INDICATORS])
    write_csv(out / "raw_dictionary.csv", [
        {"column": name, "header_original": raw_rows[0][idx], "excel_column": idx + 1}
        for name, idx in RAW_POS.items()])
    source_fields = ["variable_original", "years", "geography", "publication", "table_or_cell", "url"]
    write_csv(out / "workbook_source_register.csv",
              [dict(zip(source_fields, row[:6], strict=True)) for row in sources[1:] if any(row)])
    ga_rows = read_csv(previous_path / "airport_counts.csv")
    ga = []
    for row in ga_rows:
        region = row["region"]
        for year in range(2022, 2025):
            sites = int(row[str(year)])
            vals = keyed[year, region]
            ga.append({"year": year, "region": region, "ga_sites": sites,
                       "ga_sites_per_10000_km2": sites * 10_000 / vals["fixed_area_km2"],
                       "ga_sites_per_million": sites * 100 / vals["population_10k"]})
    assert len(ga) == 27
    write_csv(out / "supplemental_ga.csv", ordered(ga))
    external = read_csv(previous_path / "external.csv")
    write_csv(out / "external.csv", external)
    pilot_rows = read_csv(previous_path / "caac_licensed_pilots.csv")
    write_csv(out / "caac_licensed_pilots.csv", pilot_rows)
    stats = {
        "developed_from": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [raw_path, proc_path]},
        "region_years": len(panel),
        "scored_values_rebuilt": len(panel) * len(INDICATORS),
        "source_records": len(sources) - 1,
        "reconciled": {
            name: {
                "n": sum(d["column"] == name for d in differences),
                "number_abs_diff_gt_1e-7": sum(d["column"] == name and d["absolute_difference"] > 1e-7 for d in differences),
                "max_abs_diff": max(d["absolute_difference"] for d in differences if d["column"] == name),
            }
            for name in checks
        },
    }
    (out / "reconstruction_checks.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("processed", type=Path)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--reference", type=Path, default=root / "Data/Reference")
    parser.add_argument("--output", type=Path, default=root / "Data")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    reconstruct(args.raw, args.processed, args.reference, args.output)
