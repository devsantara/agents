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

function Badge({ label, tone = "neutral" }) {
  return `<span class="nw-badge nw-badge--${tone}">${escapeHtml(label)}</span>`;
}

function formatPrice(amount, currency, locale = "en") {
  return new Intl.NumberFormat(locale, { style: "currency", currency }).format(amount);
}

module.exports = { Button, Badge, formatPrice };
