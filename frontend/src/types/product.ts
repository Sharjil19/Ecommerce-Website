export interface ProductCreate {
  name: string;
  description?: string | null;
  price: number;
  stock?: number;
  category: string;
}

export interface ProductUpdate {
  name?: string | null;
  description?: string | null;
  price?: number | null;
  stock?: number | null;
  category?: string | null;
}

export interface ProductResponse extends ProductCreate {
  id: number;
  vendor_id: number | null;
  stock: number;
  image_url?: string | null;
}

export interface ProductImageOperationResponse {
  product: ProductResponse;
  cleanup_warning: string | null;
}
