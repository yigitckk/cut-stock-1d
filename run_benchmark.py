"""Run the 1D cutting-stock benchmark: FFD, BFD, column generation (+ integer master), ALNS.

    python run_benchmark.py            # everything (~10-15 min, serial)
    python run_benchmark.py --quick    # 1 instance per family + the realistic lists

Writes results/results.csv, results/summary.md and results/solutions/*.json (bars per method,
for the realistic lists).
"""
import argparse, csv, glob, json, os, platform, sys, time

import scipy

from cutstock.core import load_bpplib, load_json_instance, ffd, bfd, alns, evaluate, lb_l1, cost_of
from cutstock.cg import column_generation, lp_bound

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'results')
ALNS_ITERS, ALNS_SEED, MIP_TIME = 3000, 1, 10.0


def instances(quick=False):
    idx = list(csv.DictReader(open(os.path.join(HERE, 'data/bpplib/index.csv'))))
    seen = set()
    for r in idx:
        if quick and r['family'] in seen:
            continue
        seen.add(r['family'])
        I = load_bpplib(os.path.join(HERE, 'data/bpplib', r['name'] + '.txt'), r['name'])
        I.group = 'BPPLIB · ' + r['family']
        I.meta['best_known'] = int(r['best_ub'])
        I.meta['best_lb'] = int(r['best_lb'])
        yield I
    for p in sorted(glob.glob(os.path.join(HERE, 'data/realistic/*.json'))):
        if p.endswith('.local.json'):
            continue
        yield load_json_instance(json.load(open(p)))


def timed(fn, *a, **k):
    t = time.perf_counter()
    r = fn(*a, **k)
    return r, time.perf_counter() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quick', action='store_true')
    args = ap.parse_args()
    os.makedirs(os.path.join(RES, 'solutions'), exist_ok=True)
    rows = []
    for I in instances(args.quick):
        f, tf = timed(ffd, I)
        b, tb = timed(bfd, I)
        cg, tc = timed(column_generation, I, mip_time=MIP_TIME)
        (a, n_it), ta = timed(alns, I, f, ALNS_ITERS, ALNS_SEED, lb_l1(I))
        lb = lp_bound(I, cg['lp'])
        best_known = I.meta.get('best_known')
        sols = {'FFD': (f, tf), 'BFD': (b, tb), 'CG': (cg['bars'], tc), 'ALNS': (a, ta)}
        for meth, (bars, t) in sols.items():
            ev = evaluate(I, bars)
            rows.append({
                'instance': I.name, 'group': I.group, 'pieces': I.n_pieces(), 'types': len(I.lengths),
                'method': meth, 'bars': ev['bars'], 'cost': ev['cost'], 'lp': round(cg['lp'], 6), 'lb': round(lb, 6),
                'best_known': best_known if best_known is not None else '',
                'gap_lb_pct': round(100 * (ev['cost'] - lb) / lb, 3),
                'gap_best_pct': round(100 * (ev['cost'] - best_known) / best_known, 3) if best_known else '',
                'waste_pct': round(ev['waste_pct'], 3), 'kept_mm': ev['kept_mm'], 'waste_mm': ev['waste_mm'],
                'runtime_s': round(t, 4),
                'extra': (f"cg_iters={cg['iters']} cols={cg['columns']} lp_s={cg['lp_time']:.2f} mip_s={cg['mip_time']:.2f} "
                          f"mip_status={cg['mip_status']} mip_cost={cg['mip_cost']} round_cost={cg['round_cost']} src={cg['source']}"
                          if meth == 'CG' else f'iters={n_it}' if meth == 'ALNS' else ''),
            })
        if I.group and not I.group.startswith('BPPLIB'):
            json.dump({'instance': I.name, 'lengths': I.lengths, 'demand': I.demand, 'stocks': I.stocks, 'kerf': I.kerf,
                       'min_reuse': I.min_reuse, 'lp': cg['lp'], 'lb': lb,
                       'solutions': {m: [[s, [I.lengths[i] for i in items]] for s, items, _ in bars] for m, (bars, _) in sols.items()}},
                      open(os.path.join(RES, 'solutions', I.name + '.json'), 'w'))
        r4 = rows[-4:]
        print(f'{I.name:26s} LB={lb:8.2f} ' + '  '.join(f"{r['method']}={r['cost']:g}({r['runtime_s']:.2f}s)" for r in r4)
              + (f'  best={best_known}' if best_known else ''), flush=True)

    out = os.path.join(RES, 'results_quick.csv' if args.quick else 'results.csv')
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    if not args.quick:
        write_summary(rows)
    print('wrote', out)


def write_summary(rows):
    import collections
    env = f'Python {platform.python_version()}, SciPy {scipy.__version__} (HiGHS), {platform.machine()}, serial'
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        by[r['group']][r['method']].append(r)
    meths = ['FFD', 'BFD', 'CG', 'ALNS']
    L = ['# Benchmark summary', '', f'Environment: {env}. ALNS {ALNS_ITERS} iterations, seed {ALNS_SEED}; CG integer master time limit {MIP_TIME:g} s.', '',
         '## Public instances (BPPLIB): instances solved to the best known optimum', '',
         '| family | n | ' + ' | '.join(meths) + ' | mean runtime FFD / CG / ALNS (s) |', '|---|---:|' + '---:|' * len(meths) + '---|']
    for g, d in by.items():
        if not g.startswith('BPPLIB'):
            continue
        n = len(d['FFD'])
        hit = [sum(1 for r in d[m] if r['cost'] <= r['best_known']) for m in meths]
        rt = [sum(r['runtime_s'] for r in d[m]) / n for m in ('FFD', 'CG', 'ALNS')]
        L.append(f"| {g.replace('BPPLIB · ', '')} | {n} | " + ' | '.join(f'{h}/{n}' for h in hit) + f" | {rt[0]:.3f} / {rt[1]:.2f} / {rt[2]:.2f} |")
    tot = {m: [r for g, d in by.items() if g.startswith('BPPLIB') for r in d[m]] for m in meths}
    n = len(tot['FFD'])
    L.append(f'| **all** | {n} | ' + ' | '.join(f"**{sum(1 for r in tot[m] if r['cost'] <= r['best_known'])}/{n}**" for m in meths) + ' | |')
    L += ['', 'Extra bars over the best known optimum, summed over all public instances: ' +
          ', '.join(f"{m} {sum(r['cost'] - r['best_known'] for r in tot[m]):g}" for m in meths), '',
          '## Realistic lists (sign raceways, letter returns, steel frames)', '',
          '| instance | pieces | LB (LP) | ' + ' | '.join(f'{m} cost' for m in meths) + ' | ' + ' | '.join(f'{m} waste %' for m in meths) + ' | kept offcut m (FFD→best) |',
          '|---|---:|---:|' + '---:|' * (2 * len(meths)) + '---|']
    for g, d in by.items():
        if g.startswith('BPPLIB'):
            continue
        for k in range(len(d['FFD'])):
            rs = [d[m][k] for m in meths]
            best = min(rs, key=lambda r: (r['cost'], r['waste_mm']))
            L.append(f"| {rs[0]['instance']} | {rs[0]['pieces']} | {rs[0]['lb']:g} | " + ' | '.join(f"{r['cost']:g}" for r in rs)
                     + ' | ' + ' | '.join(f"{r['waste_pct']:.1f}" for r in rs) + f" | {rs[0]['kept_mm']/1000:.1f} → {best['kept_mm']/1000:.1f} |")
    open(os.path.join(RES, 'summary.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
