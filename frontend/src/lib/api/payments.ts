import { apiClient } from "@/lib/api/client";
import { PAYMENT_ENDPOINTS } from "@/lib/api/endpoints";
import type {
  PaymentOrderResponse,
  PaymentVerificationRequest,
  PaymentVerificationResponse,
} from "@/types/payment";

function requirePaymentOrderResponse(
  response: PaymentOrderResponse | undefined,
): PaymentOrderResponse {
  if (!response || typeof response !== "object") {
    throw new Error("The payment service did not return a payment order.");
  }

  return response;
}

function requirePaymentVerificationResponse(
  response: PaymentVerificationResponse | undefined,
): PaymentVerificationResponse {
  if (!response || typeof response !== "object") {
    throw new Error("The payment service did not return a verification result.");
  }

  return response;
}

export async function createPaymentOrder(
  accessToken: string,
  orderId: number,
): Promise<PaymentOrderResponse> {
  if (!Number.isSafeInteger(orderId) || orderId < 1) {
    throw new RangeError("Order ID must be a positive integer.");
  }

  return requirePaymentOrderResponse(
    await apiClient.post<PaymentOrderResponse>(
      PAYMENT_ENDPOINTS.createOrder(orderId),
      undefined,
      { accessToken },
    ),
  );
}

export async function verifyPayment(
  accessToken: string,
  payload: PaymentVerificationRequest,
): Promise<PaymentVerificationResponse> {
  return requirePaymentVerificationResponse(
    await apiClient.post<PaymentVerificationResponse>(
      PAYMENT_ENDPOINTS.verify,
      payload,
      { accessToken },
    ),
  );
}
