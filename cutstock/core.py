"""Shared model, evaluation and the deterministic heuristics (FFD, BFD, ALNS).

Everything here is integer-length and mirrors public/tools/cut-list/engine.js line by line, so
the browser tool can be validated against this reference (same inputs -> same bars).

Kerf model: a bar of length L with trim t has capacity C = L - t + kerf and every piece takes
l + kerf. n pieces then need n-1 kerfs if they fill the bar exactly, n kerfs otherwise.
"""
from dataclasses import dataclass, field
import math

EPS = 1e-9


class Mulberry32:
    """Same 32-bit generator as the JS engine (mulberry32), so ALNS runs identically."""

    def __init__(self, seed):
        self.a = seed & 0xFFFFFFFF

    def __call__(self):
        self.a = (self.a + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.a
        t = _imul(t ^ (t >> 15), t | 1)
        t ^= (t + _imul(t ^ (t >> 7), t | 61)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    def int(self, n):
        return int(self() * n)


def _imul(a, b):
    return (a * b) & 0xFFFFFFFF


@dataclass
class Instance:
    name: str
    lengths: list          # item type lengths (int)
    demand: list           # item type demands (int)
    stocks: list           # [{'length','cost','qty'(None=unlimited)}]
    kerf: int = 0
    trim: int = 0
    min_reuse: int = 0
    group: str = ''
    meta: dict = field(default_factory=dict)

    @property
    def w(self):
        return [l + self.kerf for l in self.lengths]

    @property
    def caps(self):
        return [s['length'] - self.trim + self.kerf for s in self.stocks]

    def n_pieces(self):
        return sum(self.demand)


def load_json_instance(d):
    items = sorted(d['items'], key=lambda x: -x[0])
    return Instance(name=d['name'], lengths=[int(a) for a, _ in items], demand=[int(b) for _, b in items],
                    stocks=[{'length': int(s['length']), 'cost': float(s['cost']), 'qty': s.get('qty')} for s in d['stocks']],
                    kerf=int(d.get('kerf', 0)), trim=int(d.get('trim', 0)), min_reuse=int(d.get('min_reuse', 0)),
                    group=d.get('group', ''), meta={'note': d.get('note', '')})


def load_bpplib(path, name=None):
    tok = open(path).read().split()
    m, cap = int(tok[0]), int(tok[1])
    L, D = [], []
    for i in range(m):
        L.append(int(tok[2 + 2 * i])); D.append(int(tok[3 + 2 * i]))
    order = sorted(range(m), key=lambda i: -L[i])
    return Instance(name=name or path, lengths=[L[i] for i in order], demand=[D[i] for i in order],
                    stocks=[{'length': cap, 'cost': 1.0, 'qty': None}], group='BPPLIB')


# ---------------------------------------------------------------- solution helpers
# a solution is a list of bars: [stock_index, [item type indices...], load]

def item_list(inst):
    """Expanded pieces sorted by length desc, ties by type index (types are already sorted desc)."""
    out = []
    for i, d in enumerate(inst.demand):
        out += [i] * d
    w = inst.w
    out.sort(key=lambda i: (-w[i], i))
    return out


def pick_new_stock(inst, wt, used):
    """Cheapest cost per capacity among stocks that fit wt and are still available; tie: longer, then lower index."""
    caps = inst.caps
    best = -1
    for s, st in enumerate(inst.stocks):
        if caps[s] < wt or (st['qty'] is not None and used[s] >= st['qty']):
            continue
        if best < 0:
            best = s; continue
        a = st['cost'] * caps[best]; b = inst.stocks[best]['cost'] * caps[s]
        if a < b - EPS or (abs(a - b) <= EPS and caps[s] > caps[best]):
            best = s
    return best


def used_counts(inst, bars):
    used = [0] * len(inst.stocks)
    for b in bars:
        used[b[0]] += 1
    return used


def downsize(inst, bars):
    """Move every bar to the cheapest available stock that still holds its load (strictly cheaper only)."""
    caps = inst.caps
    used = used_counts(inst, bars)
    for b in bars:
        cur = b[0]
        best = cur
        for s, st in enumerate(inst.stocks):
            if s == cur or caps[s] < b[2] or (st['qty'] is not None and used[s] >= st['qty']):
                continue
            cb = inst.stocks[best]['cost']
            if st['cost'] < cb - EPS or (abs(st['cost'] - cb) <= EPS and best != cur and caps[s] < caps[best]):
                best = s
        if best != cur:
            used[cur] -= 1; used[best] += 1; b[0] = best
    return bars


def cost_of(inst, bars):
    c = 0.0
    for b in bars:
        c += inst.stocks[b[0]]['cost']
    return c


def secondary(inst, bars):
    """Sum of load^2/capacity over bars, scaled by the longest capacity: rewards full bars and one big leftover."""
    caps = inst.caps
    lmax = max(caps)
    s = 0.0
    for b in bars:
        s += b[2] * b[2] / caps[b[0]]
    return s / lmax


def lb_l1(inst):
    """Trivial bound: total piece length / longest capacity, times the cheapest cost per capacity unit."""
    w = inst.w
    tot = sum(w[i] * d for i, d in enumerate(inst.demand))
    caps = inst.caps
    if len(inst.stocks) == 1:
        return math.ceil(tot / caps[0] - EPS) * inst.stocks[0]['cost']
    rate = min(st['cost'] / caps[s] for s, st in enumerate(inst.stocks))
    return tot * rate


# ---------------------------------------------------------------- FFD / BFD

def _greedy(inst, best_fit):
    w, caps = inst.w, inst.caps
    bars = []
    used = [0] * len(inst.stocks)
    for i in item_list(inst):
        wi = w[i]
        tgt = -1
        if best_fit:
            res = None
            for k, b in enumerate(bars):
                r = caps[b[0]] - b[2] - wi
                if r >= 0 and (res is None or r < res):
                    res = r; tgt = k
        else:
            for k, b in enumerate(bars):
                if caps[b[0]] - b[2] >= wi:
                    tgt = k; break
        if tgt < 0:
            s = pick_new_stock(inst, wi, used)
            if s < 0:
                raise ValueError(f'piece {inst.lengths[i]} fits no available stock')
            used[s] += 1
            bars.append([s, [], 0]); tgt = len(bars) - 1
        bars[tgt][1].append(i); bars[tgt][2] += wi
    return downsize(inst, bars)


def ffd(inst):
    return _greedy(inst, False)


def bfd(inst):
    return _greedy(inst, True)


# ---------------------------------------------------------------- ALNS on the bar assignment

def _clone(bars):
    return [[b[0], b[1][:], b[2]] for b in bars]


def alns(inst, init, iters=3000, seed=1, stop_at=None):
    """Destroy-and-repair on whole bars (least-filled or random) plus a few random pieces;
    repair = best fit, descending (70 %) or shuffled (30 %); new bars by pick_new_stock; then downsize.
    Accept: lower cost always; equal cost if the fill score does not drop, else with SA probability.
    Never accepts a cost increase. Deterministic for a given seed (mulberry32)."""
    rng = Mulberry32(seed)
    w, caps = inst.w, inst.caps
    cur = _clone(init)
    cur_c, cur_s = cost_of(inst, cur), secondary(inst, cur)
    best, best_c, best_s = _clone(cur), cur_c, cur_s
    T0 = 0.05
    it = 0
    for it in range(iters):
        if stop_at is not None and best_c <= stop_at + EPS:
            break
        T = T0 * (1 - it / iters) + 1e-6
        cand = _clone(cur)
        pool = []
        nb = len(cand)
        q = 1 + rng.int(min(3, nb))
        if rng() < 0.5:
            order = sorted(range(nb), key=lambda k: (cand[k][2] / caps[cand[k][0]], k))
            kill = sorted(order[:q], reverse=True)
            for k in kill:
                pool += cand[k][1]; cand.pop(k)
        else:
            for _ in range(q):
                if not cand:
                    break
                k = rng.int(len(cand))
                pool += cand[k][1]; cand.pop(k)
        extra = rng.int(4)
        for _ in range(extra):
            if not cand:
                break
            k = rng.int(len(cand))
            b = cand[k]
            j = rng.int(len(b[1]))
            i = b[1].pop(j)
            b[2] -= w[i]
            pool.append(i)
            if not b[1]:
                cand.pop(k)
        if rng() < 0.7:
            pool.sort(key=lambda i: (-w[i], i))
        else:
            for a in range(len(pool) - 1, 0, -1):
                j = rng.int(a + 1)
                pool[a], pool[j] = pool[j], pool[a]
        used = used_counts(inst, cand)
        for i in pool:
            wi = w[i]
            tgt, res = -1, None
            for k, b in enumerate(cand):
                r = caps[b[0]] - b[2] - wi
                if r >= 0 and (res is None or r < res):
                    res = r; tgt = k
            if tgt < 0:
                s = pick_new_stock(inst, wi, used)
                used[s] += 1
                cand.append([s, [], 0]); tgt = len(cand) - 1
            cand[tgt][1].append(i); cand[tgt][2] += wi
        downsize(inst, cand)
        c, s2 = cost_of(inst, cand), secondary(inst, cand)
        acc = False
        if c < cur_c - EPS:
            acc = True
        elif abs(c - cur_c) <= EPS:
            if s2 >= cur_s - 1e-12:
                acc = True
            elif rng() < math.exp((s2 - cur_s) / T):
                acc = True
        if acc:
            cur, cur_c, cur_s = cand, c, s2
            if c < best_c - EPS or (abs(c - best_c) <= EPS and s2 > best_s + 1e-12):
                best, best_c, best_s = _clone(cand), c, s2
    return best, it + 1


# ---------------------------------------------------------------- metrics

def evaluate(inst, bars):
    """Check feasibility and return the metrics the benchmark reports."""
    caps, w = inst.caps, inst.w
    cnt = [0] * len(inst.lengths)
    used = [0] * len(inst.stocks)
    bought = piece = kept = 0
    for s, items, load in bars:
        assert load == sum(w[i] for i in items), 'load mismatch'
        assert load <= caps[s], 'over capacity'
        used[s] += 1
        for i in items:
            cnt[i] += 1
        L = inst.stocks[s]['length']
        pl = sum(inst.lengths[i] for i in items)
        left = max(0, L - inst.trim - pl - len(items) * inst.kerf)
        bought += L; piece += pl
        if inst.min_reuse > 0 and left >= inst.min_reuse:
            kept += left
    assert cnt == inst.demand, 'demand not met exactly'
    for s, st in enumerate(inst.stocks):
        assert st['qty'] is None or used[s] <= st['qty'], 'stock availability exceeded'
    waste = bought - piece - kept
    return {'bars': len(bars), 'cost': round(cost_of(inst, bars), 6), 'bought_mm': bought, 'piece_mm': piece,
            'kept_mm': kept, 'waste_mm': waste, 'waste_pct': 100.0 * waste / bought if bought else 0.0,
            'bars_by_stock': used}
