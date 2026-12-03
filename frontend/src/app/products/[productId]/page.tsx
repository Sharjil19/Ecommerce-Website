import { Suspense } from "react";
import { ProductDetails } from "@/components/products/product-details";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { Container } from "@/components/ui/container";
import { LoadingIndicator } from "@/components/ui/loading-indicator";

interface ProductDetailsPageProps {
  params: Promise<{ productId: string }>;
}

export default function ProductDetailsPage({
  params,
}: ProductDetailsPageProps) {
  return (
    <>
      <SiteHeader />
      <main className="flex-1 py-12 sm:py-16">
        <Container className="max-w-6xl">
          <Suspense
            fallback={
              <div className="flex min-h-64 items-center justify-center">
                <LoadingIndicator label="Loading product..." />
              </div>
            }
          >
            <ProductDetailsWithParams params={params} />
          </Suspense>
        </Container>
      </main>
      <SiteFooter />
    </>
  );
}

async function ProductDetailsWithParams({
  params,
}: ProductDetailsPageProps) {
  const { productId } = await params;
  return <ProductDetails productId={productId} />;
}
