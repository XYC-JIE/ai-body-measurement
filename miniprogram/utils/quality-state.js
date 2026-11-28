function canMeasure({ height, frontLevel, sideLevel, checking, measuring, override }) {
  if (!height || !frontLevel || !sideLevel) return false;
  if (checking || measuring) return false;
  const blocked = frontLevel === 'fail' || sideLevel === 'fail';
  return !blocked || !!override;
}

module.exports = { canMeasure };
