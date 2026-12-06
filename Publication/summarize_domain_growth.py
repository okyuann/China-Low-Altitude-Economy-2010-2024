
"""Reproduce the paper's endpoint mean decomposition from published model results."""
from argparse import ArgumentParser
from csv import DictReader, writer
from decimal import Decimal
from pathlib import Path

domains=['Aviation and connectivity','Innovation','Market','Public commitment','Digital context']
public=Path(__file__).resolve().parents[1]
parser=ArgumentParser(description=__doc__)
parser.add_argument('--scores',type=Path,default=public/'Analysis/Results/scores.csv')
parser.add_argument('--output',type=Path,default=Path(__file__).with_name('domain_growth_contributions.csv'))
args=parser.parse_args()
with args.scores.open(encoding='utf-8-sig',newline='') as f:
    endpoints={year:[] for year in ('2010','2024')}
    for row in DictReader(f):
        if row['year'] in endpoints:
            endpoints[row['year']].append(row)
assert all(len(s)==9 and len({r['region'] for r in s})==9 for s in endpoints.values())
mean={yr:{d:sum(Decimal(s[d]) for s in rows)/len(rows) for d in domains+['score']}
      for yr,rows in endpoints.items()}
delta=mean['2024']['score']-mean['2010']['score']
contributions={d:(mean['2024'][d]-mean['2010'][d])/len(domains) for d in domains}
assert abs(sum(contributions.values())-delta)<Decimal('0.000000001')
with args.output.open('w',encoding='utf8',newline='') as f:
    w=writer(f)
    w.writerow(['domain','mean_2010','mean_2024','weighted_change','percent_of_change'])
    for d in domains:
        w.writerow([d,f'{mean["2010"][d]:.12g}',f'{mean["2024"][d]:.12g}',
                      f'{contributions[d]:.12g}',f'{contributions[d]/delta*100:.12g}'])
    w.writerow(['Overall score',f'{mean["2010"]["score"]:.12g}',f'{mean["2024"]["score"]:.12g}',f'{delta:.12g}','100'])
