// Node runner for validate_js.py: runs the shipped browser engine on every benchmark instance.
// usage: node js/validate_runner.js <engine.js> <instances.json> <out.json>
const fs = require('fs');
const [engPath, inPath, outPath] = process.argv.slice(2);
const E = require(require('path').resolve(engPath));
const insts = JSON.parse(fs.readFileSync(inPath, 'utf8'));
const out = [];
for (const raw of insts) {
  const I = E.prepare(raw);
  const t0 = Date.now();
  const f = E.ffd(I), b = E.bfd(I);
  const a = E.alns(I, f, raw.alnsIters, raw.alnsSeed, E.lbL1(I));
  const t1 = Date.now();
  let cg = null, cgBars = null, err = null;
  try { cg = E.columnGeneration(I); cgBars = E.roundDownFFD(I, cg); } catch (e) { err = String(e.message || e); }
  const t2 = Date.now();
  // also the full tool pipeline (what a user gets): best of FFD/BFD/CG-round, then ALNS
  const full = E.solveAll(raw, { iters: raw.alnsIters, seed: raw.alnsSeed });
  out.push({
    name: raw.name, ffd: f, bfd: b, alns: a.bars, alnsIters: a.iters,
    lp: cg ? cg.lp : null, cgIters: cg ? cg.iters : null, cgCost: cgBars ? E.costOf(I, cgBars) : null, cgErr: err,
    cgCheck: cgBars ? (() => { try { E.evaluate(I, cgBars); return 'ok'; } catch (e) { return String(e.message); } })() : null,
    toolBest: full.best, toolCost: full.methods[full.best].eval.cost,
    msHeur: t1 - t0, msCG: t2 - t1,
  });
  process.stderr.write('.');
}
fs.writeFileSync(outPath, JSON.stringify(out));
process.stderr.write('\n');
