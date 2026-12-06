"""Validate CAAC airport cells and compare independent recent official tables."""
from email import message_from_bytes
import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re

import pandas as pd
import requests
import xlrd
from bs4 import BeautifulSoup
from openpyxl import load_workbook
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from data_reconstruct import REGIONS, read_csv, write_csv


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
OFFICIAL = DATA / "Reference"
DOWNLOADS = ROOT / "Build/data_official"
FIELDS = "year region variable workbook_value official_value absolute_difference source_url official_locator status".split()


def fetch_workbook(url):
    output = DOWNLOADS / url.rsplit("/", 1)[-1]
    if not output.exists():
        session = requests.Session()
        session.mount("https://", HTTPAdapter(max_retries=Retry(total=2, backoff_factor=0.4)))
        result = session.get(url, timeout=(6, 14))
        result.raise_for_status()
        if not result.content.startswith((b"PK", b"\xd0\xcf", b"MIME-Version:")):
            raise ValueError(f"Unrecognized spreadsheet format: {url}")
        output.write_bytes(result.content)
    return output


def sheet_rows(path):
    blob = path.read_bytes()
    if blob.startswith(b"MIME-Version:"):
        workbook = message_from_bytes(blob)
        part = next(item for item in workbook.walk() if item.get("Content-Location", "").endswith("/sheet001.htm"))
        sheet = BeautifulSoup(part.get_payload(decode=True), "html.parser")
        return [[cell.get_text(" ", strip=True) for cell in row.find_all("td", recursive=False)]
                for row in sheet.find_all("tr")]
    if path.suffix == ".xls":
        book = xlrd.open_workbook(str(path))
        return [book.sheet_by_index(0).row_values(i) for i in range(book.sheet_by_index(0).nrows)]
    book = load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    return list(book.worksheets[0].values)


def check_airport(args):
    source, raw = args
    year, url = int(source["years"]), source["url"]
    path = fetch_workbook(url)
    rows = sheet_rows(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    comparisons = []
    airport_rows = []
    for line in source["table_or_cell"].splitlines():
        label = line.split("：")[0]
        if label not in REGIONS:
            continue
        region = REGIONS[label]
        coordinates = re.findall(r"\b([A-Z]+)(\d+)\b", line)
        coordinates = [(col, int(row)) for col, row in coordinates]
        if not coordinates:
            raise ValueError(f"{year}/{region} has an empty airport-cell list")
        volume = 0
        for col, i in coordinates:
            assert col == "C", (year, coordinates)
            name = rows[i-1][0]
            passengers = int(str(rows[i-1][2]).replace(",", "").split(".")[0])
            assert passengers > 0, (year, region, i, rows[i-1])
            volume += passengers
            airport_rows.append({"year": year, "region": region, "airport_designation": name,
                                 "passengers": passengers, "release_sheet": 1, "release_cell": f"C{i}",
                                 "source_url": url, "source_sha256": digest})
        baseline = raw[year, region]
        for variable, official in [("transport_airports", len(coordinates)),
                                   ("passenger_movements_10k", volume/10_000)]:
            value = float(baseline[variable])
            diff = abs(value - official)
            comparisons.append(dict(zip(FIELDS, [year, region, variable, value, official, diff,
                                                   url, line, "match" if diff < 1e-7 else "difference"], strict=True)))
    assert len(comparisons) == 18
    return comparisons, airport_rows


def crosscheck_recent():
    main = pd.read_csv(DATA / "raw_cells.csv")
    earlier = pd.read_csv(OFFICIAL / "recent_official_values.csv")
    pairs = {
        "population_10k": "population_10000",
        "fiscal_budget_100m": "budget_100m_cny",
        "fiscal_st_100m": "st_budget_100m_cny",
        "domestic_invention_grants": "invention_grants",
        "broadband_10k": "broadband_subscriptions_10000",
        "rd_gdp_pct": "rd_gdp_pct",
    }
    source_rows = pd.read_csv(OFFICIAL / "recent_official_sources.csv")
    year_span = source_rows["statistical_year"].map(lambda s: [int(y) for y in re.findall(r"\d{4}", str(s))])
    z = main.merge(earlier.rename(columns={name: name + "_check" for name in pairs.values()}),
                   on=["year", "region"], validate="one_to_one")
    rds = z.loc[z.year == 2023, ["year", "region", "rd_gdp_pct_check"]].rename(columns={"rd_gdp_pct_check": "rd_gdp_pct"})
    rds.to_csv(DATA / "rd_revision_2023.csv", index=False)
    checks = []
    for item in z.to_dict("records"):
        for var, independent in pairs.items():
            first, second = item[var], item[independent + "_check"]
            diff = abs(first - second)
            meaningful = diff > (0.05000000001 if var == "fiscal_budget_100m" else 1e-7)
            assert not meaningful or (var == "rd_gdp_pct" and item["year"] == 2023)
            source = source_rows[source_rows["input_field"].str.contains(independent, regex=False)
                                 & year_span.map(lambda span: min(span) <= item["year"] <= max(span))]
            assert len(source) == 1, (independent, item["year"], source)
            publication = source.iloc[0]
            checks.append({"year": item["year"], "region": item["region"], "variable": var,
                           "workbook_value": first, "separately_extracted_value": second,
                           "absolute_difference": diff,
                           "status": "official revision of GDP denominator" if meaningful else "match to published precision",
                           "table": publication["table"], "source_url": publication["direct_source_url"],
                           "source_sha256": publication["retrieved_file_sha256"]})
    write_csv(DATA / "recent_official_crosscheck.csv", checks)
    province = pd.read_csv(OFFICIAL / "provincial_passenger_bulletins.csv")
    z = main.merge(province, on=["year", "region"], validate="one_to_one")
    checks = []
    for item in z.to_dict("records"):
        first, second = item["passenger_movements_10k"], item["airport_passenger_throughput_10000"]
        diff = abs(first - second)
        assert diff < 0.05, (item["year"], item["region"], first, second)
        checks.append({"year": item["year"], "region": item["region"], "workbook_value": first,
                       "provincial_table_value": second, "absolute_difference": diff,
                       "table": item["locator"], "source_url": item["table_url"]})
    write_csv(DATA / "caac_provincial_bulletin_crosscheck.csv", checks)


def check_baseline_anchors(raw):
    # Direct transcriptions from the published area and telecom tables.
    values = {
        "Beijing": (1.6, 498.4, 121.4, 123530),
        "Chongqing": (8.2, 263.1, 58.2, 258550),
        "Guangdong": (17.9, 1400, 99.9, 761532),
        "Jiangsu": (10.3, 1048.4, 76.7, 814464),
        "Shaanxi": (20.6, 308.3, 66.8, 293513),
        "Shanghai": (0.6, 486.7, 122.9, 153365),
        "Sichuan": (48.5, 526.4, 50.8, 562131),
        "Tianjin": (1.2, 173, 88.7, 67098),
        "Zhejiang": (10.2, 869.5, 97.4, 646457),
    }
    area_url = "https://xcoss.henan.gov.cn/typtfile/20250519/3b486788680f41e49fdad2750987492f.pdf#page=63"
    telecom_url = "https://wap.miit.gov.cn/gxsj/tjfx/txy/art/2020/art_55e8ca61f0f44b33bf832a5c748ee872.html"
    checks = []
    for region, (area, broadband, mobile, cables) in values.items():
        inputs = [
            (2018, "fixed_area_km2", area * 10_000, area_url, "p. 57, area", 1e-7),
            (2010, "broadband_10k", broadband, telecom_url, "table 4, broadband access subscribers", 1e-7),
            (2010, "mobile_per_100", mobile, telecom_url, "table 5, mobile phone penetration rate", 0.050000001),
            (2010, "optical_cable_km", cables, telecom_url, "table 5, optical cable network length", 1e-7),
        ]
        for year, field, source_value, link, locator, tolerance in inputs:
            value = float(raw[year, region][field])
            delta = abs(value - source_value)
            assert delta <= tolerance, (year, region, field, value, source_value)
            checks.append({"year": year, "region": region, "variable": field, "workbook_value": value,
                           "published_value": source_value, "absolute_difference": delta,
                           "locator": locator, "source_url": link})
    write_csv(DATA / "first_year_and_area_crosscheck.csv", checks)


def check_technology_market(raw):
    # China Statistical Yearbook, values in RMB 10,000.
    early = {
        "Beijing": [15795367, 18902752, 24585034],
        "Chongqing": [794410, 681453, 540188],
        "Guangdong": [2358949, 2750647, 3649384],
        "Jiangsu": [2493406, 3334316, 4009141],
        "Shaanxi": [1024140, 2153664, 3348153],
        "Shanghai": [4314374, 4807491, 5187473],
        "Sichuan": [547393, 678330, 1112438],
        "Tianjin": [1193390, 1693819, 2323275],
        "Zhejiang": [603478, 718968, 813079],
    }
    published_2013_to_2024 = {
        "Beijing": [28517239, 31371854, 34538855, 39409752, 44868872, 49578246, 56952843, 63161622, 70056517, 79475111, 85369394, 91532557],
        "Chongqing": [902760, 1562007, 572366, 1471870, 513581, 1883529, 566518, 1177865, 1845180, 5594685, 7184904, 9438160],
        "Guangdong": [5293936, 4132478, 6625775, 7581650, 9370755, 13654186, 22230844, 32672142, 40996121, 39674797, 38667832, 20276738],
        "Jiangsu": [5275020, 5431585, 5729178, 6356425, 7784223, 9914475, 14715193, 20878468, 26061663, 29867776, 33310038, 50191367],
        "Shaanxi": [5332787, 6400198, 7218211, 8027887, 9209395, 11252908, 14673473, 17587198, 23434411, 30487345, 41184641, 48259063],
        "Shanghai": [5316804, 5924481, 6637838, 7809858, 8106177, 12251857, 14223539, 15832248, 25454910, 38707329, 46423364, 50093186],
        "Sichuan": [1485752, 1990506, 2823202, 2993006, 4058307, 9967010, 12119539, 12445928, 13886947, 16435301, 19421478, 25964750],
        "Tianjin": [2761575, 3885631, 5034369, 5526361, 5514411, 6855875, 9092549, 10895598, 12568262, 16508667, 19285572, 21202501],
        "Zhejiang": [814958, 872527, 980966, 1983716, 3247310, 5906641, 8880078, 14033228, 18557774, 24350738, 43237082, 50152199],
    }
    checks = []
    for region, series in published_2013_to_2024.items():
        for year, value_10k in zip(range(2010, 2025), early[region] + series, strict=True):
            if year < 2013:
                url = "https://www.stats.gov.cn/sj/ndsj/2018/html/EN2022.jpg"
            else:
                edition = 2021 if year < 2017 else 2025
                url = f"https://www.stats.gov.cn/sj/ndsj/{edition}/html/E20-26.jpg"
            workbook_value = float(raw[year, region]["technology_market_turnover_100m"])
            value = value_10k / 10_000
            diff = abs(workbook_value - value)
            assert diff < 0.005001, (year, region, workbook_value, value)
            checks.append({"year": year, "region": region, "workbook_value": workbook_value,
                           "yearbook_value": value, "units": "100 million CNY", "absolute_difference": diff,
                           "source_url": url})
    write_csv(DATA / "technology_turnover_crosscheck.csv", checks)


if __name__ == "__main__":
    crosscheck_recent()
    DOWNLOADS.mkdir(exist_ok=True)
    rows = read_csv(DATA / "raw_cells.csv")
    keyed = {(int(row["year"]), row["region"]): row for row in rows}
    check_baseline_anchors(keyed)
    check_technology_market(keyed)
    airport_sources = [row for row in read_csv(DATA / "workbook_source_register.csv")
                       if row["variable_original"].startswith("有旅客吞吐量的运输机场数")]
    comparisons, airport_observations, skipped = [], [], []
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [(source, executor.submit(check_airport, (source, keyed))) for source in airport_sources]
        for source, future in futures:
            try:
                comparisons_, observations = future.result()
                comparisons.extend(comparisons_)
                airport_observations.extend(observations)
                print(source["years"], len(comparisons_), sum(r["status"] == "match" for r in comparisons_))
            except Exception as exc:
                print(source["years"], repr(exc))
                skipped.append({**source, "error": repr(exc)})
    if comparisons:
        write_csv(DATA / "caac_airport_crosscheck.csv", comparisons)
        write_csv(DATA / "caac_airport_observations.csv", airport_observations)
    if skipped:
        write_csv(DOWNLOADS / "caac_unavailable.csv", skipped)
