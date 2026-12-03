"use client";

import Link from "next/link";
import { useRef, useState, type FormEvent } from "react";
import { AuthPageShell } from "@/components/auth/auth-page-shell";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api/client";
import { AUTH_ENDPOINTS } from "@/lib/api/endpoints";
import { getAuthErrorMessage } from "@/lib/auth/messages";
import type { UserRegister, UserResponse } from "@/types/auth";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type RegistrationField = "full_name" | "email" | "password" | "confirmPassword";
type RegistrationErrors = Partial<Record<RegistrationField, string>>;

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<RegistrationErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [registered, setRegistered] = useState(false);
  const submissionInFlight = useRef(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submissionInFlight.current) {
      return;
    }

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();
    const errors: RegistrationErrors = {};

    if (!trimmedName) {
      errors.full_name = "Enter your name.";
    }
    if (!trimmedEmail) {
      errors.email = "Enter your email address.";
    } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
      errors.email = "Enter a valid email address.";
    }
    if (!password) {
      errors.password = "Enter a password.";
    } else if (password.length < 8) {
      errors.password = "Use at least 8 characters.";
    }
    if (!confirmPassword) {
      errors.confirmPassword = "Confirm your password.";
    } else if (password !== confirmPassword) {
      errors.confirmPassword = "The passwords do not match.";
    }

    setFieldErrors(errors);
    setFormError(null);
    if (Object.keys(errors).length > 0) {
      return;
    }

    submissionInFlight.current = true;
    setIsSubmitting(true);

    const requestBody: UserRegister = {
      full_name: trimmedName,
      email: trimmedEmail,
      password,
      role: "customer",
    };

    try {
      const response = await apiClient.post<UserResponse>(
        AUTH_ENDPOINTS.register,
        requestBody,
      );

      if (!response || response.role !== "customer") {
        throw new Error(
          "The backend did not confirm the customer registration. Please try again.",
        );
      }

      setRegistered(true);
      setPassword("");
      setConfirmPassword("");
    } catch (error) {
      setFormError(
        getAuthErrorMessage(
          error,
          "We couldn't complete registration. Please try again.",
        ),
      );
    } finally {
      submissionInFlight.current = false;
      setIsSubmitting(false);
    }
  }

  if (registered) {
    return (
      <AuthPageShell
        eyebrow="Registration complete"
        title="Your customer account is ready."
        description="Registration does not sign you in automatically. Sign in to continue to your account."
      >
        <div className="rounded-2xl border border-[#cfe6d7] bg-soft p-5">
          <p className="font-medium text-brand-dark">
            Your account was created successfully.
          </p>
        </div>
        <Link
          href="/login"
          className="mt-6 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white transition hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Continue to login
        </Link>
      </AuthPageShell>
    );
  }

  return (
    <AuthPageShell
      eyebrow="Create a customer account"
      title="Join NexCart."
      description="Create your customer account to get started."
    >
      <form className="grid gap-5" noValidate onSubmit={handleSubmit}>
        {formError && <ErrorState title="Registration unsuccessful" message={formError} />}

        <Input
          autoComplete="name"
          error={fieldErrors.full_name}
          id="register-full-name"
          label="Full name"
          onChange={(event) => setFullName(event.target.value)}
          required
          value={fullName}
        />
        <Input
          autoComplete="email"
          error={fieldErrors.email}
          id="register-email"
          label="Email"
          onChange={(event) => setEmail(event.target.value)}
          required
          type="email"
          value={email}
        />
        <Input
          autoComplete="new-password"
          error={fieldErrors.password}
          id="register-password"
          label="Password"
          onChange={(event) => setPassword(event.target.value)}
          required
          type="password"
          value={password}
        />
        <Input
          autoComplete="new-password"
          error={fieldErrors.confirmPassword}
          id="register-confirm-password"
          label="Confirm password"
          onChange={(event) => setConfirmPassword(event.target.value)}
          required
          type="password"
          value={confirmPassword}
        />
        <p className="-mt-2 text-xs leading-5 text-muted">
          Passwords must contain at least 8 characters.
        </p>

        <Button className="w-full" disabled={isSubmitting} type="submit">
          {isSubmitting ? "Creating account…" : "Create customer account"}
        </Button>

        <p className="text-center text-sm text-muted">
          Already have an account?{" "}
          <Link
            href="/login"
            className="font-semibold text-brand hover:text-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            Login
          </Link>
        </p>
      </form>
    </AuthPageShell>
  );
}
