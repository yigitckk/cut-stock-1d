"""Gilmore–Gomory column generation for multi-stock cutting stock.

Master LP (HiGHS via scipy.optimize.linprog):
    min  sum_p c_p x_p
    s.t. sum_p a_ip x_p >= d_i              (demand of piece type i)
         sum_{p in stock s} x_p <= u_s       (only for stocks with limited quantity, e.g. offcuts)
         x >= 0
Pricing: for every stock s a bounded knapsack  max sum_i y_i a_i  s.t. sum_i w_i a_i <= C_s,
a_i <= min(d_i, C_s // w_i), solved by DP over capacity (binary splitting, numpy).
A column enters if  y·a - z_s > c_s.
Integer solution: the restricted master with integrality (scipy.optimize.milp / HiGHS, time limit),
surplus pieces dropped, then bars downsized.
"""
import copy, math, time
import numpy as np
from scipy.optimize import linprog, milp, LinearConstraint, Bounds

from .core import EPS, ffd, downsize, cost_of, secondary, used_counts


def knapsack(values, weights, bounds, cap):
    """Bounded knapsack by DP over integer capacity. Returns (best value, counts)."""
    chunks = []  # (type, multiplicity)
    for i, (v, wt, ub) in enumerate(zip(values, weights, bounds)):
        if v <= 1e-12 or ub <= 0 or wt > cap:
            continue
        k = 1
        while ub > 0:
            m = min(k, ub)
            chunks.append((i, m)); ub -= m; k *= 2
    dp = np.zeros(cap + 1)
    take = np.zeros((len(chunks), cap + 1), dtype=bool)
    for c, (i, m) in enumerate(chunks):
        W = weights[i] * m
        V = values[i] * m
        cand = dp[:cap + 1 - W] + V
        better = cand > dp[W:] + 1e-12
        take[c, W:] = better
        dp[W:] = np.where(better, cand, dp[W:])
    r = int(np.argmax(dp))
    best = dp[r]
    counts = [0] * len(values)
    for c in range(len(chunks) - 1, -1, -1):
        if take[c, r]:
            i, m = chunks[c]
            counts[i] += m
            r -= weights[i] * m
    return best, counts


def column_generation(inst, max_iter=2000, mip_time=10.0, log=False):
    t0 = time.perf_counter()
    w, caps, d = inst.w, inst.caps, inst.demand
    m, S = len(w), len(inst.stocks)
    costs = [st['cost'] for st in inst.stocks]
    lim = [s for s, st in enumerate(inst.stocks) if st['qty'] is not None]
    cols, cstock = [], []
    seen = set()

    def add(s, a):
        key = (s, tuple(a))
        if key in seen:
            return False
        seen.add(key); cols.append(a); cstock.append(s)
        return True

    # initial columns: homogeneous patterns on every stock + the FFD patterns
    for s in range(S):
        for i in range(m):
            k = min(d[i], caps[s] // w[i])
            if k > 0:
                a = [0] * m; a[i] = k; add(s, a)
    for s, items, _ in ffd(inst):
        a = [0] * m
        for i in items:
            a[i] += 1
        add(s, a)

    it = 0
    lp_val = None
    while True:
        it += 1
        A = np.array(cols, dtype=float).T  # m x P
        c = np.array([costs[s] for s in cstock])
        A_ub = [-A]; b_ub = [-np.array(d, float)]
        for s in lim:
            A_ub.append(np.array([[1.0 if cs == s else 0.0 for cs in cstock]]))
            b_ub.append(np.array([float(inst.stocks[s]['qty'])]))
        res = linprog(c, A_ub=np.vstack(A_ub), b_ub=np.concatenate(b_ub), bounds=(0, None), method='highs')
        if res.status != 0:
            raise RuntimeError(f'master LP failed: {res.message}')
        lp_val = res.fun
        duals = -res.ineqlin.marginals
        y = duals[:m]
        z = {s: duals[m + k] for k, s in enumerate(lim)}
        added = 0
        if it <= max_iter:
            for s in range(S):
                ub = [min(d[i], caps[s] // w[i]) for i in range(m)]
                val, a = knapsack(list(y), w, ub, caps[s])
                if val - z.get(s, 0.0) > costs[s] + 1e-9 * max(1.0, costs[s]):
                    added += add(s, a)
        if log:
            print(f'  CG it {it}: LP={lp_val:.6f} cols={len(cols)} added={added}')
        if not added:
            break
    lp_time = time.perf_counter() - t0
    x_lp = res.x

    # integer master on the generated columns
    A = np.array(cols, dtype=float).T
    c = np.array([costs[s] for s in cstock])
    cons = [LinearConstraint(A, lb=np.array(d, float), ub=np.inf)]
    for s in lim:
        cons.append(LinearConstraint(np.array([[1.0 if cs == s else 0.0 for cs in cstock]]), lb=0, ub=inst.stocks[s]['qty']))
    t1 = time.perf_counter()
    mres = milp(c, constraints=cons, integrality=np.ones(len(c)), bounds=Bounds(0, np.inf),
                options={'time_limit': mip_time, 'disp': False})
    mip_time_used = time.perf_counter() - t1
    if mres.x is None:
        raise RuntimeError('MIP found no solution')
    xi = np.round(mres.x).astype(int)
    mip_bars = _to_bars(inst, cols, cstock, xi)
    rnd_bars = round_down_ffd(inst, cols, cstock, x_lp)
    key = lambda b: (cost_of(inst, b), -secondary(inst, b))
    bars, src = (mip_bars, 'mip') if key(mip_bars) <= key(rnd_bars) else (rnd_bars, 'rounding')
    return {
        'bars': bars, 'source': src, 'lp': lp_val, 'iters': it, 'columns': len(cols), 'lp_time': lp_time,
        'mip_time': mip_time_used, 'mip_status': mres.status, 'mip_proven': mres.status == 0,
        'mip_cost': cost_of(inst, mip_bars), 'round_cost': cost_of(inst, rnd_bars),
        'x_lp': x_lp, 'cols': cols, 'cstock': cstock,
    }


def round_down_ffd(inst, cols, cstock, x):
    """Classic rounding: floor the LP pattern counts, cover the residual demand with FFD."""
    xi = np.floor(np.asarray(x) + 1e-9).astype(int)
    bars = _to_bars(inst, cols, cstock, xi)
    have = [0] * len(inst.w)
    for b in bars:
        for i in b[1]:
            have[i] += 1
    used = used_counts(inst, bars)
    rest = copy.copy(inst)
    rest.demand = [d - h for d, h in zip(inst.demand, have)]
    rest.stocks = [dict(st, qty=None if st['qty'] is None else st['qty'] - used[s]) for s, st in enumerate(inst.stocks)]
    if sum(rest.demand) > 0:
        bars = bars + ffd(rest)
    return downsize(inst, bars)


def _to_bars(inst, cols, cstock, xi):
    """Expand integer pattern counts to bars and drop over-produced pieces (from the fullest bars last)."""
    w = inst.w
    bars = []
    for p, k in enumerate(xi):
        for _ in range(int(k)):
            items = []
            for i, a in enumerate(cols[p]):
                items += [i] * a
            bars.append([cstock[p], items, sum(w[i] for i in items)])
    have = [0] * len(w)
    for b in bars:
        for i in b[1]:
            have[i] += 1
    for i in range(len(w)):
        extra = have[i] - inst.demand[i]
        # remove surplus from the least-loaded bars first so the full ones stay intact
        for b in sorted(bars, key=lambda b: b[2]):
            while extra > 0 and i in b[1]:
                b[1].remove(i); b[2] -= w[i]; extra -= 1
    bars = [b for b in bars if b[1]]
    return downsize(inst, bars)


def lp_bound(inst, lp_val):
    """Integer lower bound from the LP: ceil for unit-cost single stock, else the LP value itself."""
    costs = {st['cost'] for st in inst.stocks}
    if len(costs) == 1 and all(st['qty'] is None for st in inst.stocks):
        c = next(iter(costs))
        return math.ceil(lp_val / c - 1e-6) * c
    return lp_val
