"""Build the realistic sign-shop / fabrication cut lists from the author's local CAD project files.

Runs only on the author's machine (paths in the gitignored data/realistic/inputs.local.json). Output is anonymised: lengths and
quantities only, jobs called J1..J5, product-listing designs called D01..D21, no client or brand names.
The id -> source-file map goes to data/realistic/sources.local.json (gitignored).

Sources (read-only):
  * client jobs: one CAD geometry JSON per job — letter-row widths (meta.rows[].width,
    mm) and per-letter outline perimeters (letters[].perim_mm), one geometry file per job.
  * product listings: one geometry JSON per catalogue design —
    channel-letter wordmark widths at six standard letter heights (components.wordmark.sizes[].w_mm).

Derivation rules (assumptions, stated in the README):
  * raceway length = letter-row width − 20 mm. Calibrated on the one job with a designed raceway:
    rows 2121.4 mm, raceways 2098.4 / 2102.2 mm (−23 / −19).
  * rows narrower than 500 mm or with < 3 characters get no raceway (stand-off mounted).
  * a return strip = letter outline perimeter + 15 mm seam overlap, sheared from 2440 mm sheet strips;
    returns longer than the strip are split into equal segments (+15 mm per extra seam).
  * steel support frame per sign (40×40 SHS ladder): 2 rails of (W + 100) mm, uprights of
    (H + 100 − 80) mm every ≤ 1000 mm (ceil((W+100)/1000) + 1 uprights).
  * runs longer than the longest stock bar are split into equal pieces (spliced on site).
"""
import glob, json, math, os, random

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'realistic')

# Source paths are private (they name the clients), so they live in a gitignored file:
# data/realistic/inputs.local.json = {"sign_root": "...", "job_files": [...], "listing_glob": "..."}
INPUTS = os.path.join(OUT, 'inputs.local.json')


def load_inputs():
    cfg = json.load(open(INPUTS))
    return os.path.expanduser(cfg['sign_root']), cfg['job_files'], cfg['listing_glob']


def split(L, maxlen, seam=0):
    n = max(1, math.ceil((L + seam) / maxlen))
    while math.ceil((L + seam * (n - 1)) / n) > maxlen:
        n += 1
    return [math.ceil((L + seam * (n - 1)) / n)] * n


def tally(pieces):
    d = {}
    for p in pieces:
        d[p] = d.get(p, 0) + 1
    return [[L, q] for L, q in sorted(d.items(), reverse=True)]


def frame(W, H):
    rail = round(W + 100)
    n_up = math.ceil(rail / 1000) + 1
    up = round(H + 100 - 80)
    return split(rail, 6000) * 2 + [up] * n_up


def main():
    SIGN, JOB_FILES, LISTING_GLOB = load_inputs()
    rnd = random.Random(7)
    os.makedirs(OUT, exist_ok=True)
    src = {}
    jobs = []
    for i, rel in enumerate(JOB_FILES, 1):
        d = json.load(open(os.path.join(SIGN, rel)))
        jid = f'J{i}'
        src[jid] = rel
        rows = [r for r in d['meta']['rows'] if len(r['text'].replace(' ', '')) >= 3 and r['width'] >= 500]
        jobs.append({
            'id': jid,
            'rows': [(r['width'], r['cap']) for r in rows],
            'perims': [l['perim_mm'] for l in d['letters']],
            'sign': (max(r['width'] for r in d['meta']['rows']),
                     sum(r['cap'] for r in d['meta']['rows']) + 100 * (len(d['meta']['rows']) - 1)),
        })
    designs = []
    for k, p in enumerate(sorted(glob.glob(os.path.join(SIGN, LISTING_GLOB))), 1):
        d = json.load(open(p))
        wm = d['components'].get('wordmark')
        if not wm:
            continue
        did = f'D{k:02d}'
        src[did] = os.path.relpath(p, SIGN)
        designs.append({'id': did, 'sizes': [(s['w_mm'], s['h_mm']) for s in wm['sizes']]})

    # ---- order book: every client job + 48 random (design, size) listing orders, in 4 weekly batches
    orders = [{'kind': 'job', 'ref': j['id'], 'rows': j['rows'], 'sign': j['sign']} for j in jobs]
    for _ in range(48):
        dsg = rnd.choice(designs)
        w, h = rnd.choice(dsg['sizes'])
        orders.append({'kind': 'listing', 'ref': dsg['id'], 'rows': [(w, h)], 'sign': (w, h)})
    rnd.shuffle(orders)
    weeks = [orders[i::4] for i in range(4)]

    def raceways(ords):
        out = []
        for o in ords:
            for w, _ in o['rows']:
                out += split(round(w - 20), 6000)
        return out

    def frames(ords):
        out = []
        for o in ords:
            out += frame(*o['sign'])
        return out

    inst = []
    single6 = [{'length': 6000, 'cost': 1}]
    for k, wk in enumerate(weeks, 1):
        inst.append({'name': f'raceway_week{k}', 'group': 'sign raceway', 'stocks': single6, 'kerf': 4, 'min_reuse': 500,
                     'items': tally(raceways(wk)), 'note': f'{len(wk)} orders'})
    month_rw = raceways(orders)
    inst.append({'name': 'raceway_month', 'group': 'sign raceway', 'stocks': single6, 'kerf': 4, 'min_reuse': 500,
                 'items': tally(month_rw), 'note': f'{len(orders)} orders'})
    # imperial extrusion lengths 12/16/20/24 ft; illustrative prices: per-metre price falls with length
    imp = [{'length': 3658, 'cost': 46.0}, {'length': 4877, 'cost': 58.5}, {'length': 6096, 'cost': 70.0}, {'length': 7315, 'cost': 82.0}]
    inst.append({'name': 'raceway_month_4stock', 'group': 'sign raceway', 'stocks': imp, 'kerf': 4, 'min_reuse': 500,
                 'items': tally(month_rw), 'note': '12/16/20/24 ft bars, illustrative prices'})

    allret = []
    for j in jobs:
        pcs = []
        for pr in j['perims']:
            pcs += split(round(pr + 15), 2440, seam=15)
        allret += pcs
        inst.append({'name': f'returns_{j["id"]}', 'group': 'letter returns', 'stocks': [{'length': 2440, 'cost': 1}],
                     'kerf': 0, 'min_reuse': 300, 'items': tally(pcs), 'note': f'{len(j["perims"])} letters'})
    inst.append({'name': 'returns_all', 'group': 'letter returns', 'stocks': [{'length': 2440, 'cost': 1}],
                 'kerf': 0, 'min_reuse': 300, 'items': tally(allret), 'note': f'{sum(len(j["perims"]) for j in jobs)} letters, 5 jobs'})

    fr = frames(orders)
    for k, wk in enumerate(weeks, 1):
        inst.append({'name': f'frames_week{k}', 'group': 'steel frames', 'stocks': single6, 'kerf': 3, 'min_reuse': 600,
                     'items': tally(frames(wk)), 'note': f'{len(wk)} signs'})
    inst.append({'name': 'frames_month', 'group': 'steel frames', 'stocks': single6, 'kerf': 3, 'min_reuse': 600,
                 'items': tally(fr), 'note': f'{len(orders)} signs'})
    rack = [{'length': 6000, 'cost': 1}, {'length': 2400, 'cost': 0, 'qty': 3}, {'length': 1800, 'cost': 0, 'qty': 4},
            {'length': 1200, 'cost': 0, 'qty': 5}]
    inst.append({'name': 'frames_month_offcuts', 'group': 'steel frames', 'stocks': rack, 'kerf': 3, 'min_reuse': 600,
                 'items': tally(fr), 'note': 'new 6 m bars + 12 offcuts from the rack (free)'})

    for it in inst:
        json.dump(it, open(os.path.join(OUT, it['name'] + '.json'), 'w'), indent=1)
        n = sum(q for _, q in it['items'])
        print(f'{it["name"]:24s} types={len(it["items"]):3d} pieces={n:4d} total={sum(L*q for L,q in it["items"])/1000:8.1f} m')
    json.dump(src, open(os.path.join(OUT, 'sources.local.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
