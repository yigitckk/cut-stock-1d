"""Charts for the README and the blog post, from results/results.csv and results/solutions/*.json.
Light, minimal, readable at 720 px. usage: python make_charts.py [webp_out_dir]"""
import csv, collections, json, os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'results', 'charts')
WEBP = sys.argv[1] if len(sys.argv) > 1 else None
INK, MUTED, GRID = '#1f2328', '#57606a', '#e6e8eb'
COL = {'FFD': '#9aa4b1', 'BFD': '#5f6b7a', 'CG': '#1f5fbf', 'ALNS': '#b45309'}
NAME = {'FFD': 'First-fit decreasing', 'BFD': 'Best-fit decreasing', 'CG': 'Column generation + integer master', 'ALNS': 'ALNS (from FFD)'}
METH = ['FFD', 'BFD', 'CG', 'ALNS']
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 12.5, 'axes.edgecolor': '#c9ced4', 'axes.labelcolor': INK,
    'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.titlesize': 14.5, 'axes.titleweight': 'bold',
    'axes.titlecolor': INK, 'axes.titlelocation': 'left', 'axes.titlepad': 12,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
    'grid.linewidth': 0.8, 'axes.axisbelow': True, 'legend.frameon': False, 'savefig.facecolor': 'white',
})


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + '.png')
    fig.savefig(p, dpi=150, bbox_inches='tight', pad_inches=0.25)
    plt.close(fig)
    if WEBP:
        from PIL import Image
        os.makedirs(WEBP, exist_ok=True)
        im = Image.open(p).convert('RGB')
        if im.width > 1800:
            im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
        im.save(os.path.join(WEBP, name + '.webp'), 'WEBP', quality=88, method=6)
    print('wrote', p)


rows = list(csv.DictReader(open(os.path.join(HERE, 'results', 'results.csv'))))
for r in rows:
    for k in ('cost', 'lb', 'waste_pct', 'runtime_s', 'kept_mm', 'bars'):
        r[k] = float(r[k])

# ---- 1. public instances: share solved to the best known optimum, by family
pub = [r for r in rows if r['group'].startswith('BPPLIB')]
fams = list(dict.fromkeys(r['group'].replace('BPPLIB · ', '') for r in pub))
hit = {m: [] for m in METH}
ns = []
for f in fams:
    rs = [r for r in pub if r['group'].endswith(f)]
    n = len(rs) // 4; ns.append(n)
    for m in METH:
        hit[m].append(100 * sum(1 for r in rs if r['method'] == m and r['cost'] <= float(r['best_known'])) / n)
fig, ax = plt.subplots(figsize=(10, 5.2))
x = range(len(fams)); bw = 0.2
for k, m in enumerate(METH):
    ax.bar([i + (k - 1.5) * bw for i in x], hit[m], bw, color=COL[m], label=NAME[m])
ax.set_xticks(list(x)); ax.set_xticklabels([f.replace(' (hard)', '\n(hard)').replace(' ', '\n', 1) if ' ' in f and '(hard)' not in f else f.replace(' (hard)', '\n(hard)') for f in fams], fontsize=10.5)
for i, n in zip(x, ns):
    ax.annotate(f'n={n}', (i, 0), xytext=(0, -38), textcoords='offset points', ha='center', va='top', fontsize=10, color=MUTED, annotation_clip=False)
ax.set_ylabel('Instances solved to the known optimum (%)'); ax.set_ylim(0, 105)
ax.set_title('75 public instances at the known optimum: FFD 18, CG 28, ALNS 32')
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.26), ncol=2, fontsize=11)
save(fig, 'public-optimum-share')

# ---- 2. quality vs runtime (public): mean extra bars over optimum vs mean runtime
fig, ax = plt.subplots(figsize=(9, 4.8))
for m in METH:
    rs = [r for r in pub if r['method'] == m]
    extra = sum(r['cost'] - float(r['best_known']) for r in rs) / len(rs)
    rt = sum(r['runtime_s'] for r in rs) / len(rs)
    ax.scatter([rt], [extra], s=140, color=COL[m], zorder=5)
    ax.annotate(f'{NAME[m]}\n{extra:.2f} extra bars, {rt*1000:.1f} ms' if rt < 1 else f'{NAME[m]}\n{extra:.2f} extra bars, {rt:.1f} s',
                (rt, extra), xytext=(10, 4), textcoords='offset points', fontsize=11, color=INK)
ax.set_xscale('log'); ax.set_xlim(5e-5, 400); ax.set_ylim(bottom=0)
ax.set_xlabel('Mean runtime per instance (s, log scale; Python)'); ax.set_ylabel('Mean bars above the optimum')
ax.set_title('Quality vs time on the public instances')
save(fig, 'public-quality-vs-time')

# ---- 3. realistic lists: cost above the LP lower bound, only the lists where the methods differ
real = [r for r in rows if not r['group'].startswith('BPPLIB')]
names = list(dict.fromkeys(r['instance'] for r in real))
LABEL = {'frames_month': 'Steel frames, 1 month\n(393 cuts)', 'frames_month_offcuts': 'Same month, rack\noffcuts first',
         'frames_week1': 'Steel frames, 1 week\n(109 cuts)', 'raceway_month_4stock': 'Raceways, 1 month,\n4 stock lengths (66 cuts)',
         'returns_all': 'Letter returns, 5 jobs\ncombined (107 cuts)'}
R3 = {(r['instance'], r['method']): r for r in real}
gap = lambda n, m: 100 * (R3[n, m]['cost'] - R3[n, m]['lb']) / R3[n, m]['lb']
diff = [n for n in names if max(gap(n, m) for m in METH) > 1e-9]
M3 = ['FFD', 'CG', 'ALNS']
fig, ax = plt.subplots(figsize=(10, 6))
bh = 0.26
for k, m in enumerate(M3):
    ys = [i + (k - 1) * bh for i in range(len(diff))]
    vals = [gap(n, m) for n in diff]
    ax.barh(ys, vals, bh, color=COL[m], label='First-fit decreasing (best-fit identical)' if m == 'FFD' else NAME[m])
    for yv, v, n in zip(ys, vals, diff):
        c = R3[n, m]['cost']; unit = ' bars' if R3[n, m]['lb'] < 500 else ''
        ax.text(v + 0.04, yv, f"{c:g}{unit}" + (' = bound' if v < 1e-9 else ''), va='center', fontsize=9.5, color=INK)
ax.set_yticks(range(len(diff))); ax.set_yticklabels([LABEL.get(n, n) for n in diff], fontsize=10.5); ax.invert_yaxis()
ax.set_xlim(0, 4.3)
ax.set_xlabel('Cost above the LP lower bound (%), 0 = provably optimal')
ax.set_title(f'The {len(diff)} of {len(names)} realistic sign-shop lists where methods differ: CG cheapest or tied on all')
ax.legend(loc='upper center', bbox_to_anchor=(0.4, -0.12), ncol=2, fontsize=10.5)
ax.grid(axis='y', visible=False)
save(fig, 'realistic-gap')

# ---- 4. the same real list cut two ways (FFD vs CG): bars drawn to scale
def draw_plan(ax, sol, inst, title):
    bars = sol
    L = max(inst['stocks'][s]['length'] for s, _ in bars)
    order = sorted(range(len(bars)), key=lambda k: -sum(bars[k][1]))
    for row, k in enumerate(order):
        s, pcs = bars[k]
        Ls = inst['stocks'][s]['length']
        xpos = 0
        for p in sorted(pcs, reverse=True):
            ax.add_patch(Rectangle((xpos, row), p, 0.78, facecolor='#dbe8f6', edgecolor='#1f5fbf', lw=0.6))
            xpos += p + inst['kerf']
        left = Ls - sum(pcs) - len(pcs) * inst['kerf']
        if left > 0:
            keep = left >= inst['min_reuse']
            ax.add_patch(Rectangle((xpos, row), left, 0.78, facecolor='#e3f1e6' if keep else '#f6d5cf', edgecolor='none'))
    ax.set_xlim(0, L); ax.set_ylim(len(bars), -0.3)
    ax.set_yticks([]); ax.grid(False)
    ax.set_xlabel('mm'); ax.set_title(title, fontsize=12.5)


for nm in ('frames_week1',):
    d = json.load(open(os.path.join(HERE, 'results', 'solutions', nm + '.json')))
    inst = {'stocks': d['stocks'], 'kerf': d['kerf'], 'min_reuse': d['min_reuse']}
    n_ffd, n_cg = len(d['solutions']['FFD']), len(d['solutions']['CG'])
    fig, axs = plt.subplots(1, 2, figsize=(11, 6.2), sharey=False)
    for ax, m, n in ((axs[0], 'FFD', n_ffd), (axs[1], 'CG', n_cg)):
        draw_plan(ax, d['solutions'][m], inst, f'{NAME[m]}: {n} bars')
    fig.suptitle('One week of steel frame members (109 cuts, 6 m bars, 3 mm kerf)', x=0.01, ha='left', fontweight='bold', fontsize=14, color=INK)
    fig.text(0.01, -0.01, 'blue = piece · green = offcut ≥ 600 mm kept · red = scrap', fontsize=11, color=MUTED)
    fig.tight_layout()
    save(fig, f'plan-{nm}')
