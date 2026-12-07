"use strict";

const marks = new Map();

function start(label) {
  marks.set(label, process.hrtime.bigint());
}

function stop(label) {
  const began = marks.get(label);
  if (began === undefined) return null;
  marks.delete(label);
  return Number(process.hrtime.bigint() - began) / 1e6;
}

module.exports = { start, stop };
