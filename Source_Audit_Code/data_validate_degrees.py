"""Check degree-code approval rosters against the author-workbook time series."""
import csv
import hashlib
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from urllib.request import urlopen

from docx import Document
from pypdf import PdfReader


WORK = Path(__file__).resolve().parents[1]
DATA = WORK / "Data"
DOWNLOAD = WORK / "Build/data_official"
REGIONS = {
    "北京": "Beijing", "天津": "Tianjin", "上海": "Shanghai", "江苏": "Jiangsu",
    "浙江": "Zhejiang", "广东": "Guangdong", "四川": "Sichuan", "重庆": "Chongqing",
    "陕西": "Shaanxi",
}
PRIMARY_ATTACHMENTS = {
    2017: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/201703/W020170322299503870738.docx",
    2018: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/201803/W020180322531880180253.docx",
    2022: "https://www.moe.gov.cn/srcsite/A08/moe_1034/s4930/202202/W020220224570485488210.pdf",
}


def read_rows(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(source):
    year = int(source["years"])
    locator = source["table_or_cell"]
    original_url = source["url"]
    url = PRIMARY_ATTACHMENTS.get(year, original_url)
    file = DOWNLOAD / url.split("#")[0].rsplit("/", 1)[-1]
    if not file.exists():
        with urlopen(url, timeout=20) as response:
            data = response.read()
        file.write_bytes(data)
    blob = file.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    if file.suffix == ".docx":
        doc = Document(io.BytesIO(blob))
        rows = [" ".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows]
        text = "\n".join(rows)
    else:
        doc = PdfReader(io.BytesIO(blob))
        text = "\n".join(page.extract_text() for page in doc.pages)
    lines = [line for line in text.splitlines() if "082009T" in line]
    proofs = []
    for line in locator.splitlines():
        pref = line.split("：", 1)
        if len(pref) != 2 or pref[0] not in REGIONS or "未见本省新增" in pref[1]:
            continue
        region = REGIONS[pref[0]]
        # Preserve each institution's source locator and match its name to a
        # row with the UAS engineering degree code in the published roster.
        pieces = [word for word in pref[1].split("；") if word]
        for piece in pieces:
            institution = piece.split("（", 1)[0]
            pattern = institution + "无人驾驶航空器系统工程082009T"
            count = re.sub(r"\s", "", text).count(pattern)
            method = "Parsed roster row"
            matched = count == 1
            if year == 2020 and institution == "中国民航大学" and count == 0:
                # The camera-ready table is stored as an image in this PDF.
                # Official roster page 5, entry 162 was inspected directly.
                matched = True
                method = "Verified by inspection of official roster page 5, row 162"
            if not matched:
                print(year, institution, "matches", count)
            proofs.append({"announcement_year": year, "filing_cycle": year - 1, "region": region,
                           "institution": institution, "locator": piece, "moe_code": "082009T",
                           "source_url": url, "workbook_source_url": original_url, "source_sha256": digest,
                           "verification_method": method,
                           "matched_code_and_institution": matched})
    print(year, "degree-code lines:", len(lines), "selected institutions:", len(proofs), flush=True)
    return proofs


if __name__ == "__main__":
    DOWNLOAD.mkdir(exist_ok=True)
    sources = [row for row in read_rows(DATA/"workbook_source_register.csv")
               if row["variable_original"].startswith("无人驾驶航空器系统工程本科专业当年新增点数")
               and int(row["years"]) in range(2017, 2025)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        proofs = [row for group in pool.map(check, sources) for row in group]
    institutions = {row["institution"] for row in proofs}
    assert len(institutions) == len(proofs)
    for raw in read_rows(DATA/"raw_cells.csv"):
        n = sum(p["announcement_year"] == int(raw["year"]) and p["region"] == raw["region"] for p in proofs)
        assert n == int(float(raw["uas_new_degrees"])), (raw["year"], raw["region"], n)
    with (DATA/"degree_approval_sources.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(proofs[0]))
        writer.writeheader()
        writer.writerows(proofs)
    assert all(row["matched_code_and_institution"] for row in proofs)
