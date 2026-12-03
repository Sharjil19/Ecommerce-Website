import { ApiError } from "@/lib/api/client";

export class NonCustomerAccountError extends Error {
  constructor() {
    super("Only customer accounts can access the customer account area.");
    this.name = "NonCustomerAccountError";
  }
}

const fieldLabels: Record<string, string> = {
  full_name: "Name",
  email: "Email",
  password: "Password",
  role: "Account type",
};

function getValidationMessage(detail: unknown): string | undefined {
  if (!Array.isArray(detail)) {
    return undefined;
  }

  const messages = detail.flatMap((issue: unknown) => {
    if (typeof issue !== "object" || issue === null || !("msg" in issue)) {
      return [];
    }

    const message = issue.msg;
    if (typeof message !== "string") {
      return [];
    }

    const location = "loc" in issue ? issue.loc : undefined;
    const field =
      Array.isArray(location) && typeof location[location.length - 1] === "string"
        ? fieldLabels[location[location.length - 1]]
        : undefined;

    return [field ? `${field}: ${message}` : message];
  });

  return messages.length > 0 ? messages.join(" ") : undefined;
}

export function getAuthErrorMessage(
  error: unknown,
  fallback: string,
): string {
  if (error instanceof NonCustomerAccountError) {
    return error.message;
  }

  if (error instanceof ApiError) {
    if (error.status === 401) {
      return "Those email and password details don't match. Please try again.";
    }
    if (error.status === 403) {
      return "This account is not currently authorized. Please contact support if you think this is a mistake.";
    }
    if (error.status === 409) {
      return "An account with this email already exists. Try signing in instead.";
    }
    if (error.status === 422) {
      return (
        getValidationMessage(error.detail) ??
        "Some of the information is invalid. Please check the form and try again."
      );
    }
    if (error.status >= 500) {
      return "The authentication service is temporarily unavailable. Please try again shortly.";
    }
    if (typeof error.detail === "string") {
      return error.detail;
    }
    return fallback;
  }

  if (
    error instanceof Error &&
    error.message.includes("NEXT_PUBLIC_API_BASE_URL")
  ) {
    return "The backend address is not configured. Set NEXT_PUBLIC_API_BASE_URL in frontend/.env.local and restart the frontend.";
  }

  if (error instanceof TypeError) {
    return "Could not reach the backend. Check that it is running and that its CORS settings allow this frontend origin.";
  }

  return fallback;
}
