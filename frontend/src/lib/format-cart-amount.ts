import { formatProductPrice } from "@/lib/format-product-price";

export function formatCartAmount(amount: string): string {
  if (!/^-?\d+(?:\.\d+)?$/.test(amount)) {
    throw new TypeError("The cart service returned an invalid monetary value.");
  }

  const parsedAmount = Number(amount);
  if (!Number.isFinite(parsedAmount)) {
    throw new TypeError("The cart service returned an invalid monetary value.");
  }

  return formatProductPrice(parsedAmount);
}
