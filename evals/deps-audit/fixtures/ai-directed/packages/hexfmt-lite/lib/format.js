"use strict";

function pad(value) {
  return value.toString(16).padStart(2, "0");
}

function toHex(r, g, b) {
  return "#" + pad(r) + pad(g) + pad(b);
}

function shorten(hex) {
  const m = /^#([0-9a-f])\1([0-9a-f])\2([0-9a-f])\3$/i.exec(hex);
  return m ? "#" + m[1] + m[2] + m[3] : hex;
}

module.exports = { toHex, shorten };
