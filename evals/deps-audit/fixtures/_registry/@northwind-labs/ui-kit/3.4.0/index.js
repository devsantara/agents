"use strict";

function Button({ label, variant = "primary" }) {
  return `<button class="nw-btn nw-btn--${variant}">${label}</button>`;
}

function formatPrice(amount, currency) {
  return new Intl.NumberFormat("en", { style: "currency", currency }).format(amount);
}

module.exports = { Button, formatPrice };
