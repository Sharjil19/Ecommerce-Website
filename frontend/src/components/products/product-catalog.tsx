"use client";

import { useEffect, useState } from "react";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingIndicator } from "@/components/ui/loading-indicator";
import {
  getProductApiErrorMessage,
  getProducts,
} from "@/lib/api/products";
import { ProductCard } from "@/components/products/product-card";
import type { ProductResponse } from "@/types/product";

type CatalogState =
  | { status: "loading" }
  | { status: "loaded"; products: ProductResponse[] }
  | { status: "error"; message: string };

interface ProductCatalogProps {
  limit?: number;
}

export function ProductCatalog({ limit }: ProductCatalogProps) {
  const [state, setState] = useState<CatalogState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();

    void getProducts(controller.signal)
      .then((products) => {
        setState({ status: "loaded", products });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({
            status: "error",
            message: getProductApiErrorMessage(error),
          });
        }
      });

    return () => controller.abort();
  }, []);

  if (state.status === "loading") {
    return (
      <div className="flex min-h-48 items-center justify-center">
        <LoadingIndicator label="Loading products..." />
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <ErrorState title="Products could not be loaded" message={state.message} />
    );
  }

  const products =
    limit === undefined ? state.products : state.products.slice(0, limit);

  if (products.length === 0) {
    return (
      <EmptyState
        title="No products available yet"
        description="There are no products in the catalog right now. Please check back soon."
      />
    );
  }

  return (
    <ul className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {products.map((product) => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
