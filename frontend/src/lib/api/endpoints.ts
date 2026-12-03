export const AUTH_ENDPOINTS = {
  register: "/auth/register",
  login: "/auth/login",
  me: "/auth/me",
} as const;

export const PRODUCT_ENDPOINTS = {
  list: "/products",
  byId: (productId: number) => `/products/${productId}`,
} as const;
