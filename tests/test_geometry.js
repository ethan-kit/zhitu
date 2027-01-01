// Run: node tests/test_geometry.js
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const src = fs.readFileSync(path.join(__dirname, '../skills/zhitu/assets/js/geometry.js'), 'utf8');
const g = new Function(`${src}; return { port, stepOut, pruneBacktracks, segHitsBoxes, roundedPath };`)();
const box = { id: 'a', x: 0, y: 0, w: 100, h: 50 };
assert.deepStrictEqual(g.port(box, 'right'), [100, 25]);
assert.deepStrictEqual(g.port(box, 'top', 5), [92, 0]);
assert.deepStrictEqual(g.stepOut([10, 10], 'left', 4), [6, 10]);
assert.deepStrictEqual(g.pruneBacktracks([[0, 0], [0, 10], [0, 5], [8, 5]]), [[0, 0], [0, 5], [8, 5]]);
assert.strictEqual(g.segHitsBoxes([box], -10, 25, 200, 25), true);
assert.strictEqual(g.segHitsBoxes([box], -10, 25, 200, 25, 'a'), false);
assert.strictEqual(g.segHitsBoxes([box], -10, 80, 200, 80), false);
assert.ok(g.roundedPath([[0, 0], [20, 0], [20, 20]], 8).startsWith('M 0.0 0.0'));
console.log('geometry tests passed');
