export const AUTH_ENDPOINTS = {
  register: "/auth/register",
  login: "/auth/login",
  me: "/auth/me",
} as const;

export const VENDOR_ENDPOINTS = {
  profile: "/vendors/profile",
  myProfile: "/vendors/profile/me",
} as const;

export const PRODUCT_ENDPOINTS = {
  list: "/products",
  byId: (productId: number) => `/products/${productId}`,
} as const;

export const CART_ENDPOINTS = {
  current: "/cart/",
  items: "/cart/items",
  itemById: (itemId: number) => `/cart/items/${itemId}`,
} as const;

export const ORDER_ENDPOINTS = {
  create: "/orders/",
  mine: "/orders/my",
  byId: (orderId: number) => `/orders/${orderId}`,
  cancel: (orderId: number) => `/orders/${orderId}/cancel`,
} as const;

export const PAYMENT_ENDPOINTS = {
  createOrder: (orderId: number) => `/payments/orders/${orderId}`,
  verify: "/payments/verify",
} as const;
