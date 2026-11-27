"""Historical archive ingestion and provenance checks."""
from hashlib import sha256
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

import numpy as np
import pandas as pd

REGIONS = {
    "北京": "Beijing", "天津": "Tianjin", "上海": "Shanghai",
    "江苏": "Jiangsu", "浙江": "Zhejiang", "广东": "Guangdong",
    "四川": "Sichuan", "重庆": "Chongqing", "陕西": "Shaanxi",
}
YEARS = np.arange(2010, 2025)
DOMAINS = {
    "A": "Aviation and connectivity",
    "B": "Innovation base",
    "C": "Market base",
    "D": "Public commitment",
    "E": "Digital context",
}

# Reported sources and processing details accompany the assembled input panel.
# Data/source_register.csv distinguishes reported sources from verified releases.
RECORDS = [
    ("A1", "General aviation airports", "airports", "CAAC general-airport information platform, categories A/B", "General aviation physical capacity", "Early zeros lack an airport-level register or coverage history.", "limited", 1, 0),
    ("A2", "5G base stations per 10,000 residents", "stations per 10,000", "Provincial communications-administration bulletins", "Availability of terrestrial cellular infrastructure", "All 2010–2018 entries set to zero before commercial rollout. Nominal station density represents terrestrial capacity.", "qualified", 1, 1),
    ("A3", "Annual sunshine duration", "hours", "Provincial statistical yearbooks", "General climate exposure", "Annual exposure gives no operating-window, wind or visibility measure.", "proxy", 0, 0),
    ("A4", "Civil transport-airport passengers", "10,000 passenger movements", "CAAC civil transport airport production bulletins", "Scale of civil aviation activity", "Commercial airport throughput also reflects demand shocks and hub concentration.", "higher", 1, 1),
    ("B1", "Low-altitude-related enterprises", "enterprises", "Enterprise registry database, compiled from UAV/general aviation keywords", "Activities linked to the emerging sector", "Exact search strings, extraction date, registration/active-status filters and de-duplication are unavailable.", "limited", 1, 0),
    ("B2", "High-tech enterprises", "enterprises", "EPS Global Statistics", "General high-tech business capacity", "2017 identified as interpolated. Series/vintage and reporting-rule changes are unverified.", "qualified", 1, 0),
    ("B3", "Ordinary higher education institutions", "institutions", "China Economic Information Network statistical database", "General training and research capacity", "The reported countrywide institutional category includes all disciplines.", "higher", 1, 1),
    ("B4", "State key laboratories", "laboratories", "Ministry of Science and Technology reports", "General research facilities", "Rounded linear interpolation between undisclosed anchors. Lab identification and changes are unverified.", "limited", 1, 0),
    ("B5", "Patent grants", "grants", "China Economic Information Network statistical database", "General innovative activity", "An aggregate for all technology categories. Quality and commercialization require separate evidence.", "higher", 1, 1),
    ("C1", "GDP per capita", "10,000 CNY per resident", "Provincial statistical yearbooks", "General economic capacity", "Reported monetary values. No common price-base adjustment documented.", "higher", 1, 1),
    ("C2", "Total retail sales of consumer goods", "100 million CNY", "EPS Global Statistics", "Aggregate consumer-market scale", "Reported monetary values. Retail totals include size and price effects.", "higher", 1, 1),
    ("C3", "Disposable income per capita", "10,000 CNY per resident", "Provincial statistical yearbooks", "General purchasing capacity", "Reported monetary values. Comparable income series vintages are unverified.", "higher", 1, 1),
    ("C4", "Provincial administrative area", "km2", "Provincial statistical yearbooks", "Territorial extent", "The supplied series is administrative area, labelled built-up area in the original report.", "mismatch", 0, 0),
    ("D1", "Low-altitude pilot designation flag", "binary 0/1", "Ministry of Industry and Information Technology announcements", "Recorded pilot designation", "All historical flags before 2024 are zero. Notice identifiers and coverage rules are unavailable.", "limited", 0, 0),
    ("D2", "Count of policy documents", "documents", "Provincial and municipal government websites", "Recorded policy activity", "The document inventory, inclusion dates, level of government and duplicate checks are unavailable.", "limited", 1, 0),
    ("D3", "Fiscal expenditure on science and technology", "100 million CNY", "Provincial statistical yearbooks", "General public science and technology commitment", "The report identifies 2024 as trend extrapolation. Budget classifications and price base are unverified.", "qualified", 1, 0),
    ("E1", "Urban-agglomeration strategy tier", "ordinal 1–3", "National five-year planning documents", "Coded administrative strategic status", "A score of 1 denotes national strategy. Coding intervals are ordinal and provide no measure of realized cooperation.", "proxy", 0, 0),
    ("E2", "Peking University Digital Financial Inclusion Index", "index units", "Institute of Digital Finance, Peking University, September 2024 report, Table 1", "Digital finance context for digitally enabled services", "The 117 inputs for 2011–2023 match the published provincial overall index. The 2010 geometric backcast and the 2024 linear extrapolation reproduce the two archive endpoints.", "verified interior; estimated endpoints", 1, 0),
]
FIELDS = ["indicator", "label", "unit", "reported_source", "economic_meaning",
          "provenance_qualification", "traceability", "core_B", "narrow_C"]
KEYS = [r[0] for r in RECORDS]
SETS = {
    "A": KEYS,
    "B": [r[0] for r in RECORDS if r[-2]],
    "C": [r[0] for r in RECORDS if r[-1]],
}
GROUPS = {
    "North": ["Beijing", "Tianjin"],
    "East/South coast": ["Shanghai", "Jiangsu", "Zhejiang", "Guangdong"],
    "West": ["Sichuan", "Chongqing", "Shaanxi"],
}
# Coordinates are fixed city reference points (provincial capitals or municipal
# seats), rounded to 0.01 degrees. They are not geographic centroids.
SEATS = {
    "Beijing": (39.90, 116.41), "Tianjin": (39.13, 117.20),
    "Shanghai": (31.23, 121.47), "Jiangsu": (32.06, 118.80),
    "Zhejiang": (30.27, 120.16), "Guangdong": (23.13, 113.26),
    "Sichuan": (30.57, 104.07), "Chongqing": (29.56, 106.55),
    "Shaanxi": (34.34, 108.94),
}


def sha(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def oriented_panel(raw):
    data = raw[KEYS].astype(float).copy()
    data["E1"] = -data["E1"]
    return data


def minmax(data, calibration=None, clip=False):
    reference = data if calibration is None else data.loc[calibration]
    minimum, maximum = reference.min(), reference.max()
    span = maximum - minimum
    scaled = (data - minimum) / span.replace(0, np.nan)
    scaled.loc[:, span.eq(0)] = 0
    return scaled.clip(0, 1) if clip else scaled


def canonical(frame):
    frame = frame.copy()
    frame["region"] = frame["region"].replace(REGIONS)
    if frame.duplicated(["year", "region"]).any():
        raise ValueError("The panel repeats a region-year key.")
    panel = frame.set_index(["year", "region"]).sort_index()
    expected = pd.MultiIndex.from_product([YEARS, sorted(REGIONS.values())], names=["year", "region"])
    if not panel.index.equals(expected):
        raise ValueError("Expected exactly nine specified regions for each year 2010–2024.")
    return panel


def checked_panel(frame):
    panel = canonical(frame)
    if list(panel.columns) != KEYS or panel.isna().any().any() or not np.isfinite(panel).all().all():
        raise ValueError("Expected the 18 finite archived indicator columns in dictionary order.")
    return panel


def load_archive(archive):
    """Read every spreadsheet tab, CSV, and script from the supplied ZIP."""
    books, files, inventory = {}, {}, []
    with ZipFile(archive) as packet:
        for info in packet.infolist():
            if info.is_dir():
                continue
            filename = PurePosixPath(info.filename).name
            content = packet.read(info)
            digest = sha256(content).hexdigest()
            if filename.endswith(".xlsx"):
                books[filename] = pd.read_excel(BytesIO(content), sheet_name=None)
                for tab, frame in books[filename].items():
                    inventory.append((filename, tab, *frame.shape, int(frame.isna().sum().sum()),
                                      int(frame.duplicated().sum()), digest))
            if filename.endswith(".csv"):
                files[filename] = pd.read_csv(BytesIO(content), encoding="utf-8-sig")
                frame = files[filename]
                inventory.append((filename, "", *frame.shape, int(frame.isna().sum().sum()),
                                  int(frame.duplicated().sum()), digest))
            if filename.endswith(".py"):
                files[filename] = content.decode("utf-8-sig")
                inventory.append((filename, "source", len(files[filename].splitlines()), 0, 0, 0, digest))
    original = books["预处理后的初始数据.xlsx"]
    raw = checked_panel(original["01_原始插补数据"])
    archived_norm = canonical(original["02_MinMax归一化"])
    norm = minmax(oriented_panel(raw))
    error = np.max(np.abs(norm.to_numpy() - archived_norm[KEYS].to_numpy()))
    if error > 1e-9:
        raise ValueError(f"Archived normalization mismatch: {error:.4g}")
    inventory = pd.DataFrame(inventory, columns=["file", "sheet", "rows", "cols", "empty_cells",
                                                "duplicate_rows", "sha256"])
    return books, files, raw, norm, inventory, float(error)


def vif(data):
    matrix = data.to_numpy(float)
    output = {}
    for j, col in enumerate(data.columns):
        target = matrix[:, j]
        predictors = np.c_[np.ones(len(data)), np.delete(matrix, j, axis=1)]
        beta, *_ = np.linalg.lstsq(predictors, target, rcond=None)
        residual = target - predictors @ beta
        rss = residual @ residual
        tss = ((target - target.mean()) ** 2).sum()
        output[col] = tss / rss if rss > 1e-18 else np.inf
    return pd.Series(output)


def audit_dictionary(raw, norm):
    dictionary = pd.DataFrame(RECORDS, columns=FIELDS).set_index("indicator")
    dictionary["archived_direction"] = ["cost" if col == "E1" else "benefit" for col in KEYS]
    dictionary["assembled_years"] = "2010–2024"
    dictionary["known_early_zero_coding"] = {"A2": "2010–2018"}
    dictionary["reported_interpolation"] = {"B2": "2017", "B4": "unknown anchors; see qualification"}
    dictionary["reported_boundary_estimation"] = {"D3": "2024 extrapolation", "E2": "2010 backcast; 2024 extrapolation"}
    dictionary["row_missingness_log"] = "source-level log unavailable"
    zeros = raw.eq(0).sum()
    all_zero = raw.eq(0).groupby(level="year").all()
    all_constant = raw.groupby(level="year").nunique().eq(1)
    dictionary["zeros"] = zeros
    dictionary["all_zero_years"] = [",".join(map(str, all_zero.index[all_zero[k]])) for k in KEYS]
    dictionary["constant_cross_sections"] = all_constant.sum()
    dictionary["constant_region_histories"] = raw.groupby(level="region").nunique().eq(1).sum()
    dictionary["vif_pooled"] = vif(norm)
    dictionary["vif_year_centered"] = vif(norm - norm.groupby(level="year").transform("mean"))
    dictionary["pooled_max_one_row"] = raw.eq(raw.max()).sum().eq(1)
    return dictionary


def cross_stage_checks(books, files, raw):
    forecasts = files["模型第三部分数据.csv"].copy()
    all_forecasts = files["模型第四部分具体数据.csv"].copy()
    keys = ["year", "province"]
    combined = forecasts.merge(all_forecasts, on=keys, validate="one_to_one")
    expected_combos = {(y, region) for y in range(2025, 2031) for region in REGIONS}
    assert set(map(tuple, combined[keys].to_numpy())) == expected_combos
    absolute_error = {}
    for column in combined.filter(regex=r"^topsis_"):
        absolute_error[column] = float((combined[column] - combined["predicted_topsis"]).abs().max())

    stage2 = books["模型第二部分数据.xlsx"]
    links = next(frame for name, frame in stage2.items() if "引力全面板" in name)
    stage4 = books["模型第四部分数据.xlsx"]
    scores = stage4["TOPSIS预测得分"]
    wide_csv = forecasts.pivot(index="province", columns="year", values="predicted_topsis").sort_index()
    wide_book = scores.set_index("省份").sort_index().rename(columns=lambda c: int(c) if str(c).isdigit() else c)
    score_workbook_error = float(np.max(np.abs(wide_book[wide_csv.columns] - wide_csv).to_numpy()))
    result = {
        "forecast_rows": len(combined),
        "step3_vs_step4_forecast_max_errors": absolute_error,
        "gravity_full_panel_rows": len(links),
        "stage4_forecast_columns": list(map(str, scores.columns)),
        "stage4_forecast_rows": len(scores),
        "stage3_vs_stage4_workbook_max_error": score_workbook_error,
        "source_scripts_require_unbundled_forecast_inputs": [
            path for path in ["original_index.csv", "10_引力对汇总.csv"]
            if path in files["模型第三、四部分代码.py"] and path not in files
        ],
        "c4_histories_constant": int(raw["C4"].groupby(level="region").nunique().eq(1).sum()),
        "b2_2017_linear_matches": int(np.isclose(raw.loc[2017, "B2"],
            0.5 * (raw.loc[2016, "B2"] + raw.loc[2018, "B2"]), atol=0.51, rtol=0).sum()),
    }
    return result
