# 1D cutting stock: FFD vs column generation vs ALNS

On 75 public BPPLIB instances first-fit decreasing reaches the known optimum on 18, column generation on 28, ALNS on 32. On 18 sign-shop lists built from real job geometry FFD is already at the LP bound on 13; on the combined letter-return list (107 strips) FFD needs 45 strips, CG and ALNS 44 = bound.

## Who this is for

Sign shops and small fabricators that cut raceways, extrusions, steel tube or return strips from fixed-length bars, and want to know whether a better optimiser would save anything on their own lists (often it doesn't — the bound says when). Write-up: https://yigitc.tech/blog/cutting-stock-ffd-vs-column-generation · free tool: https://yigitc.tech/tools/cut-list/

## Result

`results/summary.md` (full tables), `results/results.csv` (every instance × method), `results/validation.md` (browser engine vs this reference: FFD/BFD/ALNS identical bars 93/93, LP equal 93/93), `results/charts/`.

## Method

- FFD / BFD with kerf (no kerf after a piece that ends exactly at the bar end), end trim, offcut threshold (kept vs scrap).
- Column generation (Gilmore–Gomory): LP master via SciPy HiGHS, bounded-knapsack pricing; integer master over generated patterns (HiGHS MIP, 10 s) + FFD repair. LP rounded up = lower bound.
- ALNS: destroy (emptiest / random / most-scrap bars) + greedy repair, accept if not more expensive; 3000 iterations, seed 1.
- Sign-shop lists: `data/build_realistic.py` (needs the author's local CAD files; output anonymised, J1–J5 / D01–D21; id map gitignored). Rules are in its docstring. The order book is simulated (seed 7).

## Data and privacy

`data/bpplib/` holds public benchmark instances (BPPLIB). `data/realistic/` holds piece lengths and quantities only — no geometry, no names: client jobs are J1–J5, catalogue designs D01–D21, and the order book is simulated. The builder script reads private CAD files whose paths live in a gitignored `data/realistic/inputs.local.json`, so it only runs on the author's machine; everything downstream (benchmark, charts, validation) runs from the committed JSON.

## Usage

```
pip install -r requirements.txt
python3 data/prepare_bpplib.py      # needs data/raw (BPPLIB download, gitignored)
python3 run_benchmark.py            # -> results/results.csv, summary.md
python3 make_charts.py [webp_dir]   # -> results/charts/*.png
python3 validate_js.py [engine.js]  # Node; -> results/validation.md
```

## Limits

Built lists, not a saw log; one ALNS seed; CG integer step is time-limited (no branch-and-price); no mitres, bundle sawing or cut sequence. See the write-up's Limits section.

## License

MIT — see [LICENSE](LICENSE).
