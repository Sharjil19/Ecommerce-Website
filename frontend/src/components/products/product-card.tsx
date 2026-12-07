import Link from "next/link";
import { AddToCartButton } from "@/components/cart/add-to-cart-button";
import { ProductImage } from "@/components/products/product-image";
import { Card } from "@/components/ui/card";
import { formatProductPrice } from "@/lib/format-product-price";
import type { ProductResponse } from "@/types/product";

export function ProductCard({ product }: { product: ProductResponse }) {
  return (
    <Card className="flex h-full flex-col overflow-hidden rounded-2xl">
      <Link
        href={`/products/${product.id}`}
        aria-label={`View ${product.name} details`}
        className="group flex flex-1 flex-col focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-brand"
      >
        <ProductImage
          alt={product.name}
          imageUrl={product.image_url}
          sizes="(min-width: 1280px) 25vw, (min-width: 640px) 50vw, 100vw"
          className="aspect-[4/3] w-full"
        />

        <div className="flex flex-1 flex-col p-5">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand">
            {product.category}
          </p>
          <h2 className="mt-2 line-clamp-2 text-lg font-semibold leading-6 text-foreground transition group-hover:text-brand">
            {product.name}
          </h2>
          {product.description?.trim() ? (
            <p className="mt-2 line-clamp-2 text-sm leading-6 text-muted">
              {product.description}
            </p>
          ) : null}
          <div className="mt-auto pt-5">
            <p className="text-xl font-semibold tracking-tight text-foreground">
              {formatProductPrice(product.price)}
            </p>
            <p
              className={`mt-2 text-sm font-medium ${
                product.stock > 0 ? "text-brand" : "text-muted"
              }`}
            >
              {product.stock > 0
                ? `In stock · ${product.stock} available`
                : "Out of stock"}
            </p>
          </div>
        </div>
      </Link>

      <div className="px-5 pb-5">
        <AddToCartButton
          className="w-full"
          productId={product.id}
          productName={product.name}
          quantity={1}
          stock={product.stock}
        />
      </div>
    </Card>
  );
}
