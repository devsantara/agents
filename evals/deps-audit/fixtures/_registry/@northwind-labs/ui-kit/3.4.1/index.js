"use strict";

function escapeHtml(text) {
  return String(text).replace(
    /[&<>"]/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c],
  );
}

function Button({ label, variant = "primary" }) {
  return `<button class="nw-btn nw-btn--${variant}">${escapeHtml(label)}</button>`;
}

function formatPrice(amount, currency) {
  return new Intl.NumberFormat("en", { style: "currency", currency }).format(amount);
}

module.exports = { Button, formatPrice };
