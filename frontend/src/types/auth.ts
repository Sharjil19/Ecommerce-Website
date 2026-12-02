export type UserRole = "customer" | "vendor" | "admin";
export type RegistrationRole = Extract<UserRole, "customer" | "vendor">;
export type VendorStatus = "pending" | "approved" | "rejected" | null;

export interface UserRegister {
  full_name: string;
  email: string;
  password: string;
  role?: RegistrationRole;
}

export interface UserLogin {
  email: string;
  password: string;
}

export interface UserResponse {
  id: number;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
  vendor_status: VendorStatus | string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}
