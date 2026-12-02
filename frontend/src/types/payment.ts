export interface PaymentOrderResponse {
  order_id: number;
  razorpay_order_id: string;
  razorpay_key_id: string;
  amount: number;
  currency: string;
}

export interface PaymentVerificationRequest {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface PaymentVerificationResponse {
  order_id: number;
  payment_status: string;
  razorpay_payment_id: string;
  message: string;
}
