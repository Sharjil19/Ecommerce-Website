import { VendorProductEditor } from "@/components/vendor/vendor-product-editor";

export default async function EditVendorProductPage({
  params,
}: {
  params: Promise<{ productId: string }>;
}) {
  const { productId } = await params;

  return <VendorProductEditor productId={productId} />;
}
