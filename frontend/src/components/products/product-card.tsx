import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatProductPrice } from "@/lib/format-product-price";
import type { ProductResponse } from "@/types/product";

export function ProductCard({ product }: { product: ProductResponse }) {
  const cartNoteId = `cart-note-${product.id}`;

  return (
    <Card className="flex h-full flex-col overflow-hidden rounded-2xl">
      <Link
        href={`/products/${product.id}`}
        aria-label={`View ${product.name} details`}
        className="group flex flex-1 flex-col focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-brand"
      >
        <div
          aria-hidden="true"
          className="relative flex aspect-[4/3] items-center justify-center overflow-hidden bg-gradient-to-br from-soft via-white to-[#e0eee4]"
        >
          <span className="absolute -left-8 -top-8 h-32 w-32 rounded-full border-[18px] border-white/60" />
          <span className="absolute -bottom-12 -right-8 h-40 w-40 rounded-full bg-[#d6eadc]/70" />
          <svg
            viewBox="0 0 64 64"
            fill="none"
            className="relative h-16 w-16 text-brand"
            stroke="currentColor"
            strokeWidth="1.7"
          >
            <path
              d="m12 22 20-10 20 10v22L32 54 12 44V22Z"
              strokeLinejoin="round"
            />
            <path d="m12 22 20 11 20-11M32 33v21" strokeLinejoin="round" />
            <path d="m22 17 20 11" strokeLinecap="round" />
          </svg>
        </div>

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
        <Button
          className="w-full"
          disabled
          aria-describedby={cartNoteId}
        >
          Add to cart · Coming soon
        </Button>
        <p id={cartNoteId} className="mt-2 text-center text-xs text-muted">
          Cart integration is coming in the next update.
        </p>
      </div>
    </Card>
  );
}
