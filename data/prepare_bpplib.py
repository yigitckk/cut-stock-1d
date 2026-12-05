"""Copy a small, fixed subset of BPPLIB cutting-stock instances into data/bpplib/.

Source: BPPLIB (Delorme, Iori & Martello, Optimization Letters 12(2), 2018),
https://github.com/mdelorme2/BPPLIB  — files Instances/Benchmarks/*_CSP.rar and
Instances/Solutions/Solutions.xlsx (best known LB/UB per instance).

The .rar archives are RAR5; extract them first (p7zip 16 can't, the official 7-Zip `7zz` can):
    cd data/raw && for f in *.rar; do 7zz x -y -ox "$f"; done
then run:  python3 data/prepare_bpplib.py
"""
import csv, os, shutil, zipfile, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'raw', 'x')
OUT = os.path.join(HERE, 'bpplib')

# (family, subdir, filenames) — small on purpose: the point is a measured comparison, not a leaderboard
PICK = [
    ('Falkenauer U', 'Falkenauer_CSP/Falkenauer_U', [f'Falkenauer_u120_{i:02d}.txt' for i in range(5)]),
    ('Falkenauer T', 'Falkenauer_CSP/Falkenauer_T', [f'Falkenauer_t60_{i:02d}.txt' for i in range(5)]),
    ('Scholl 1', 'Scholl_CSP/Scholl_1', [f'N2C2W2_{c}.txt' for c in 'ABCDE']),
    ('Scholl 2', 'Scholl_CSP/Scholl_2', [f'N2W2B2R{i}.txt' for i in range(5)]),
    ('Scholl 3 (hard)', 'Scholl_CSP/Scholl_3', [f'HARD{i}.txt' for i in range(5)]),
    ('Waescher', 'Waescher_CSP', None),  # all 17
    ('Schwerin 1', 'Schwerin_CSP/Schwerin_1', [f'Schwerin1_BPP{i}.txt' for i in range(1, 6)]),
    ('Hard28', 'Hard28_CSP', None),  # all 28
]


def xlsx_rows(path):
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    z = zipfile.ZipFile(path)
    ss = [''.join(t.text or '' for t in si.iter('{%s}t' % ns['m']))
          for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns)]
    for name in sorted(n for n in z.namelist() if n.startswith('xl/worksheets/sheet')):
        for r in ET.fromstring(z.read(name)).find('m:sheetData', ns):
            vals = []
            for c in r:
                v = c.find('m:v', ns)
                vals.append(None if v is None else ss[int(v.text)] if c.get('t') == 's' else v.text)
            yield vals


def main():
    best = {}
    for r in xlsx_rows(os.path.join(HERE, 'raw', 'Solutions.xlsx')):
        if r and r[0] and r[0] != 'Name' and len(r) >= 3:
            best[r[0].replace('.txt', '')] = (r[1], r[2])
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for fam, sub, files in PICK:
        src = os.path.join(RAW, sub)
        files = files or sorted(f for f in os.listdir(src) if f.endswith('.txt'))
        for f in files:
            name = f.replace('.txt', '')
            shutil.copy(os.path.join(src, f), os.path.join(OUT, f))
            lb, ub = best[name]
            rows.append({'name': name, 'family': fam, 'best_lb': lb, 'best_ub': ub})
    with open(os.path.join(OUT, 'index.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['name', 'family', 'best_lb', 'best_ub'])
        w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} instances -> {OUT}')


if __name__ == '__main__':
    main()
