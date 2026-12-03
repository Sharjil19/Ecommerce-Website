import { ApiError, apiClient } from "@/lib/api/client";
import { PRODUCT_ENDPOINTS } from "@/lib/api/endpoints";
import type { ProductResponse } from "@/types/product";

export async function getProducts(
  signal?: AbortSignal,
): Promise<ProductResponse[]> {
  const products = await apiClient.get<ProductResponse[]>(
    PRODUCT_ENDPOINTS.list,
    { signal },
  );

  if (!Array.isArray(products)) {
    throw new Error("The product service did not return a product list.");
  }

  return products;
}

export async function getProductById(
  productId: number,
  signal?: AbortSignal,
): Promise<ProductResponse> {
  if (!Number.isSafeInteger(productId) || productId < 1) {
    throw new RangeError("Product ID must be a positive integer.");
  }

  const product = await apiClient.get<ProductResponse>(
    PRODUCT_ENDPOINTS.byId(productId),
    { signal },
  );

  if (!product || typeof product !== "object") {
    throw new Error("The product service did not return a product.");
  }

  return product;
}

export function getProductApiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status >= 500) {
      return "The product service is temporarily unavailable. Please try again shortly.";
    }

    if (typeof error.detail === "string") {
      return error.detail;
    }
  }

  if (error instanceof TypeError) {
    return "Could not reach the product service. Check your connection and try again.";
  }

  if (
    error instanceof Error &&
    error.message.includes("NEXT_PUBLIC_API_BASE_URL")
  ) {
    return "The backend address is not configured. Set NEXT_PUBLIC_API_BASE_URL in frontend/.env.local and restart the frontend.";
  }

  return error instanceof Error
    ? error.message
    : "Unable to load products. Please try again.";
}
