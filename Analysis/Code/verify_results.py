"""Independently check submitted scores, contrasts, ranks and output repeatability."""
import argparse
import csv
from decimal import Decimal, getcontext
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

getcontext().prec = 34
TOL = Decimal("1E-10")
ROOT = Path(__file__).resolve().parents[2]


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def key(row):
    return row["year"], row["region"]


def close(actual, expected):
    assert abs(actual-Decimal(str(expected))) < TOL, (str(actual), expected)


def check(source, out):
    files = json.loads((out/"summary.json").read_text(encoding="utf8"))["input_sha256"]
    for name, expected in files.items():
        assert sha256((source/name).read_bytes()).hexdigest() == expected
    raw = table(source/"panel.csv")
    definition = table(source/"dictionary.csv")
    added = ["technology_market_gdp_pct", "uas_degree_approvals_cumulative_per_million", "optical_cable_km_per_km2"]
    extras = {key(row):{v:row[v] for v in added} for row in table(source/"extension_panel.csv")}
    raw = [{**item,**extras[key(item)]} for item in raw]
    definition.extend(r for r in table(source/"extension_dictionary.csv") if r["indicator"] in added)
    domains = {}
    for item in definition:
        domains.setdefault(item["domain"], []).append(item["indicator"])
    transformed = {}
    for item in definition:
        column = item["indicator"]
        series = [Decimal(cell[column])*int(item["direction"]) for cell in raw]
        lower, upper = min(series), max(series)
        transformed[column] = [(x-lower)/(upper-lower) for x in series]
    exact = {}
    published = {key(r):r for r in table(out/"scores.csv")}
    for j, row in enumerate(raw):
        domain = {d: sum(transformed[c][j] for c in columns)/len(columns) for d, columns in domains.items()}
        innovation = transformed["inventions_per_10000"][j] + transformed["uas_degree_approvals_cumulative_per_million"][j]
        research_and_transactions = (transformed["rd_gdp_pct"][j]+transformed["technology_market_gdp_pct"][j])/2
        domain["Innovation"] = (innovation+research_and_transactions)/3
        score = sum(domain.values())/len(domain)
        exact[key(row)] = (domain,score)
        for label, value in {**domain, "score":score}.items():
            close(value, published[key(row)][label])
    years = sorted({y for y, _ in exact})
    by_year = {y: sorted(r for year, r in exact if year == y) for y in years}
    pair = {(r["year"],r["region_i"],r["region_j"]):r for r in table(out/"pair_details.csv")}
    annual = {r["year"]:r for r in table(out/"annual_descriptives.csv")}
    for year, regions in by_year.items():
        annual_scores = {r:exact[(year,r)][1] for r in regions}
        s = list(annual_scores.values())
        close(sum(s)/len(s), annual[year]["mean_score"])
        distances = []
        for region, score in annual_scores.items():
            rank = Decimal(1+sum(a>score for a in s)) + Decimal(sum(a==score for a in s)-1)/2
            close(rank, published[(year,region)]["rank"])
        for left,right in combinations(regions,2):
            d1,s1 = exact[(year,left)]
            d2,s2 = exact[(year,right)]
            contrib = {d:(d1[d]-d2[d])/len(domains) for d in domains}
            gross = sum(abs(v) for v in contrib.values())
            net = abs(s1-s2)
            mixed = max(contrib.values()) > Decimal("1e-12") and min(contrib.values()) < Decimal("-1e-12")
            qualifies = mixed and net <= Decimal(".050000000001") and gross >= Decimal(".099999999999")
            row = pair[(year,left,right)]
            close(net, row["net_gap"])
            close(gross, row["gross_distance"])
            assert row["mixed_signs"] == str(mixed) and row["qualifies"] == str(qualifies)
            for d, v in contrib.items():
                close(v,row["contribution_"+d])
            distances.append(net)
        close(sum(distances)/len(distances), annual[year]["absolute_mean_pair_gap"])
    assert len(exact) == len(published) == 135 and len(pair) == 15*36
    assert len(table(out/"mc_designs.csv")) == len(table(out/"permutation_counts.csv")) == 10000
    intervals = table(out/"mc_intervals.csv")
    assert {key(r) for r in intervals} == set(exact) and len(intervals) == 135
    for year in years:
        close(sum(Decimal(r["top3_frequency"]) for r in intervals if r["year"] == year), 3)
    for row in intervals:
        a,b,c = (Decimal(row[x]) for x in ("rank_p05","rank_median","rank_p95"))
        assert 1 <= a <= b <= c <= 9
    return {"checked_panel_rows":len(exact),"checked_distances":len(pair),"checked_rank_intervals":len(intervals)}


def repeated(origin, repeat):
    contents = lambda p:{f.relative_to(p) for d in ["Figures","Results"] for f in (p/d).glob("*") if f.is_file()}
    files = contents(origin)
    assert files == contents(repeat)
    for path in sorted(files):
        assert sha256((origin/path).read_bytes()).digest() == sha256((repeat/path).read_bytes()).digest(), path
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT/"Data")
    parser.add_argument("--analysis", type=Path, default=ROOT/"Analysis")
    parser.add_argument("--repeat", type=Path)
    args = parser.parse_args()
    results = check(args.data, args.analysis/"Results")
    if args.repeat:
        results["byte_identical_complete_replay_files"] = repeated(args.analysis, args.repeat)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
