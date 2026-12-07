import { Button, formatPrice } from "@northwind-labs/ui-kit";

export function renderBuyButton(product) {
  return Button({ label: `Buy for ${formatPrice(product.price, product.currency)}` });
}
