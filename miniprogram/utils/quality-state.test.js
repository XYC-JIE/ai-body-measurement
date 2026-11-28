const assert = require('assert');
const { canMeasure } = require('./quality-state.js');

const base = {
  height: '170',
  frontLevel: 'pass',
  sideLevel: 'pass',
  checking: false,
  measuring: false,
  override: false
};

assert.strictEqual(canMeasure({ ...base, height: '' }), false, 'missing height');
assert.strictEqual(canMeasure({ ...base, frontLevel: '' }), false, 'front not checked');
assert.strictEqual(canMeasure({ ...base, sideLevel: '' }), false, 'side not checked');
assert.strictEqual(canMeasure(base), true, 'both pass');
assert.strictEqual(canMeasure({ ...base, frontLevel: 'warn' }), true, 'warn allows continue');
assert.strictEqual(canMeasure({ ...base, frontLevel: 'unchecked' }), true, 'unchecked allows continue');
assert.strictEqual(canMeasure({ ...base, frontLevel: 'fail' }), false, 'fail blocks');
assert.strictEqual(canMeasure({ ...base, frontLevel: 'fail', override: true }), true, 'fail with override');
assert.strictEqual(canMeasure({ ...base, checking: true }), false, 'checking blocks');
assert.strictEqual(canMeasure({ ...base, measuring: true }), false, 'measuring blocks');
assert.strictEqual(canMeasure({ ...base, sideLevel: 'fail' }), false, 'side fail blocks');

console.log('quality-state tests passed');
