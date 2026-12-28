"""Export public aggregate results only, with no tickers or orders."""
import csv
import json
from pathlib import Path

data = {}
for n in [15, 5]:
    with open(f'research/five_daily_{n}.csv') as f:
        for r in csv.DictReader(f):
            if r['independent'] == 'True':
                data.setdefault(str(n)+r['protocol'], []).append(
                    [r['date'], *[round(float(r[k]),10) for k in ('V0','TwoStage','Hybrid')]])
Path('out').mkdir(exist_ok=True)
Path('out/history.js').write_text('const historyData='+json.dumps(data,separators=(',',':'))+';\n')
