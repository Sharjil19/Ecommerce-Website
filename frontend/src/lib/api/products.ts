import { ApiError, apiClient } from "@/lib/api/client";
import { PRODUCT_ENDPOINTS } from "@/lib/api/endpoints";
import type {
  ProductCreate,
  ProductImageOperationResponse,
  ProductResponse,
  ProductUpdate,
} from "@/types/product";

function requireProduct(
  product: ProductResponse | undefined,
): ProductResponse {
  if (!product || typeof product !== "object") {
    throw new Error("The product service did not return a product.");
  }

  return product;
}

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

export async function getMyProducts(
  accessToken: string,
  signal?: AbortSignal,
): Promise<ProductResponse[]> {
  const products = await apiClient.get<ProductResponse[]>(
    PRODUCT_ENDPOINTS.mine,
    { accessToken, signal },
  );

  if (!Array.isArray(products)) {
    throw new Error("The product service did not return a product list.");
  }

  return products;
}

export async function createProduct(
  accessToken: string,
  product: ProductCreate,
): Promise<ProductResponse> {
  return requireProduct(
    await apiClient.post<ProductResponse>(
      PRODUCT_ENDPOINTS.create,
      product,
      { accessToken },
    ),
  );
}

export async function updateProduct(
  accessToken: string,
  productId: number,
  product: ProductUpdate,
): Promise<ProductResponse> {
  if (!Number.isSafeInteger(productId) || productId < 1) {
    throw new RangeError("Product ID must be a positive integer.");
  }

  return requireProduct(
    await apiClient.put<ProductResponse>(
      PRODUCT_ENDPOINTS.byId(productId),
      product,
      { accessToken },
    ),
  );
}

function requireImageOperation(
  result: ProductImageOperationResponse | undefined,
): ProductImageOperationResponse {
  if (!result || typeof result !== "object" || !result.product) {
    throw new Error("The product service did not return an image result.");
  }

  return result;
}

export async function uploadProductImage(
  accessToken: string,
  productId: number,
  file: File,
  onUploadProgress?: (percentage: number) => void,
): Promise<ProductImageOperationResponse> {
  if (!Number.isSafeInteger(productId) || productId < 1) {
    throw new RangeError("Product ID must be a positive integer.");
  }

  const formData = new FormData();
  formData.append("file", file, "product-image");
  return requireImageOperation(
    await apiClient.postForm<ProductImageOperationResponse>(
      PRODUCT_ENDPOINTS.image(productId),
      formData,
      { accessToken, onUploadProgress },
    ),
  );
}

export async function removeProductImage(
  accessToken: string,
  productId: number,
): Promise<ProductImageOperationResponse> {
  if (!Number.isSafeInteger(productId) || productId < 1) {
    throw new RangeError("Product ID must be a positive integer.");
  }

  return requireImageOperation(
    await apiClient.delete<ProductImageOperationResponse>(
      PRODUCT_ENDPOINTS.image(productId),
      { accessToken },
    ),
  );
}

export async function getProductById(
  productId: number,
  signal?: AbortSignal,
): Promise<ProductResponse> {
  if (!Number.isSafeInteger(productId) || productId < 1) {
    throw new RangeError("Product ID must be a positive integer.");
  }

  return requireProduct(
    await apiClient.get<ProductResponse>(PRODUCT_ENDPOINTS.byId(productId), {
      signal,
    }),
  );
}

export function getProductApiErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (
      error.status === 503 &&
      typeof error.detail === "string" &&
      error.detail.startsWith("Cloudinary configuration is missing:")
    ) {
      return error.detail;
    }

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
