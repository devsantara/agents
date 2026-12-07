const leftPad = require("left-pad");
const isNumber = require("is-number");
const escapeStringRegexp = require("escape-string-regexp");
const ms = require("ms");

const STALE_AFTER = ms("36h");

function column(value, width) {
  const text = isNumber(value) ? Number(value).toFixed(2) : String(value);
  return leftPad(text, width);
}

function stripDelimiter(text, delimiter) {
  return text.replace(new RegExp(escapeStringRegexp(delimiter), "g"), " ");
}

function isStale(generatedAt, now = Date.now()) {
  return now - generatedAt > STALE_AFTER;
}

module.exports = { column, stripDelimiter, isStale };
