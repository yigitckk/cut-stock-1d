"""Validate the browser engine (public/tools/cut-list/engine.js) against this Python reference.

For every benchmark instance:
  * FFD, BFD and ALNS (3000 iterations, seed 1, from FFD) must give the *identical* bars;
  * the engine's own LP (revised simplex + knapsack pricing) must equal the HiGHS LP value;
  * the engine's CG integer step (round down + FFD) is compared with the Python CG (integer master).
Writes results/validation.md.  usage: python validate_js.py [path/to/engine.js]
"""
import csv, json, os, subprocess, sys, tempfile

from cutstock.core import ffd, bfd, alns, lb_l1, cost_of
from run_benchmark import instances, ALNS_ITERS, ALNS_SEED, HERE, RES


def main():
    eng = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'js', 'engine.js')
    insts = list(instances())
    payload = [{'name': I.name, 'lengths': I.lengths, 'demand': I.demand,
                'stocks': [{'length': s['length'], 'cost': s['cost'], 'qty': s['qty']} for s in I.stocks],
                'kerf': I.kerf, 'trim': I.trim, 'minReuse': I.min_reuse, 'alnsIters': ALNS_ITERS, 'alnsSeed': ALNS_SEED}
               for I in insts]
    tmp = tempfile.mkdtemp()
    pin, pout = os.path.join(tmp, 'in.json'), os.path.join(tmp, 'out.json')
    json.dump(payload, open(pin, 'w'))
    subprocess.run(['node', os.path.join(HERE, 'js', 'validate_runner.js'), eng, pin, pout], check=True)
    js = {r['name']: r for r in json.load(open(pout))}
    py = {}
    for r in csv.DictReader(open(os.path.join(RES, 'results.csv'))):
        py.setdefault(r['instance'], {})[r['method']] = r
    rows, n_same, n_lp, n = [], {'FFD': 0, 'BFD': 0, 'ALNS': 0}, 0, 0
    worst_lp = 0.0
    cg_cmp = {'same': 0, 'js_better': 0, 'py_better': 0}
    for I in insts:
        j = js[I.name]
        f = ffd(I); b = bfd(I); a, _ = alns(I, f, ALNS_ITERS, ALNS_SEED, lb_l1(I))
        same = {'FFD': f == j['ffd'], 'BFD': b == j['bfd'], 'ALNS': a == j['alns']}
        for k, v in same.items():
            n_same[k] += v
        lp_py = float(py[I.name]['CG']['lp'])
        dlp = abs(lp_py - j['lp']) / max(1.0, abs(lp_py)) if j['lp'] is not None else float('inf')
        worst_lp = max(worst_lp, dlp)
        n_lp += dlp < 1e-6
        cpy = float(py[I.name]['CG']['cost'])
        cjs = j['cgCost']
        cg_cmp['same' if abs(cjs - cpy) < 1e-9 else 'js_better' if cjs < cpy else 'py_better'] += 1
        n += 1
        rows.append((I.name, same, lp_py, j['lp'], cpy, cjs, j['cgCheck'], j['toolCost'], j['toolBest'], j['msHeur'], j['msCG']))
    L = ['# Browser engine vs Python reference', '',
         f'Engine: `{os.path.relpath(eng, HERE) if eng.startswith(HERE) else eng}` run in Node {subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()} on all {n} benchmark instances.', '',
         f'* FFD identical bars: **{n_same["FFD"]}/{n}**', f'* BFD identical bars: **{n_same["BFD"]}/{n}**',
         f'* ALNS ({ALNS_ITERS} iterations, seed {ALNS_SEED}) identical bars: **{n_same["ALNS"]}/{n}**',
         f'* LP value (engine revised simplex vs HiGHS) equal within 1e-6 relative: **{n_lp}/{n}** (worst relative difference {worst_lp:.1e})',
         f'* CG integer step: engine round-down + FFD vs Python integer master (HiGHS MIP, 10 s) + rounding: same cost on {cg_cmp["same"]}, '
         f'engine better on {cg_cmp["js_better"]}, Python better on {cg_cmp["py_better"]}', '',
         '| instance | FFD | BFD | ALNS | LP Python | LP engine | CG Python | CG engine | tool pipeline (best) | engine ms heur / CG |', '|---|---|---|---|---:|---:|---:|---:|---|---|']
    for name, same, lpp, lpj, cpy, cjs, chk, tc, tb, mh, mc in rows:
        ok = lambda v: '✔' if v else '✘'
        L.append(f'| {name} | {ok(same["FFD"])} | {ok(same["BFD"])} | {ok(same["ALNS"])} | {lpp:.4f} | {lpj:.4f} | {cpy:g} | {cjs:g}{"" if chk == "ok" else " ⚠ " + str(chk)} | {tc:g} ({tb}) | {mh} / {mc} |')
    open(os.path.join(RES, 'validation.md'), 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L[:10]))


if __name__ == '__main__':
    main()
