const _ = require("lodash");

const defaults = { currency: "IDR", locale: "id-ID" };

// Customers can upload their own invoice email layout from the dashboard.
function renderInvoice(templateSource, invoice) {
  const compiled = _.template(templateSource, { variable: "invoice" });
  return compiled(_.merge({}, defaults, invoice));
}

function formatTotal(invoice) {
  return new Intl.NumberFormat(invoice.locale, {
    style: "currency",
    currency: invoice.currency,
  }).format(invoice.total);
}

module.exports = { renderInvoice, formatTotal };
