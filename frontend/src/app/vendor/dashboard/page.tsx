"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { RoleGuard } from "@/components/auth/role-guard";
import { useAuth } from "@/components/auth/auth-provider";
import { Card } from "@/components/ui/card";
import { Container } from "@/components/ui/container";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingIndicator } from "@/components/ui/loading-indicator";
import { ApiError } from "@/lib/api/client";
import { getMyVendorProfile } from "@/lib/api/vendors";

function ApprovedVendorDashboard() {
  const auth = useAuth();
  const router = useRouter();
  const [profileReady, setProfileReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!auth.accessToken) {
      return;
    }

    const controller = new AbortController();
    void getMyVendorProfile(auth.accessToken, controller.signal)
      .then(() => {
        if (!controller.signal.aborted) {
          setProfileReady(true);
        }
      })
      .catch((requestError: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (requestError instanceof ApiError && requestError.status === 404) {
          router.replace("/vendor/profile?setup=1");
          return;
        }
        setError(
          requestError instanceof Error
            ? requestError.message
            : "Unable to verify your vendor profile.",
        );
      });

    return () => controller.abort();
  }, [auth.accessToken, router]);

  if (error) {
    return <ErrorState title="Vendor dashboard unavailable" message={error} />;
  }

  if (!profileReady) {
    return (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Checking your vendor profile…" />
      </Card>
    );
  }

  return (
    <Card className="grid gap-6 p-7 sm:p-10">
      <div>
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">
          Approved vendor
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
          Vendor dashboard
        </h1>
        <p className="mt-3 leading-7 text-muted">
          Your account is active and approved. Manage your product listings
          from your vendor workspace.
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <Link
          href="/vendor/products"
          className="inline-flex min-h-11 items-center justify-center rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Manage Products
        </Link>
        <Link
          href="/vendor/profile"
          className="inline-flex min-h-11 items-center justify-center rounded-xl border border-border px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          View or edit vendor profile
        </Link>
      </div>
    </Card>
  );
}

export default function VendorDashboardPage() {
  return (
    <Container className="max-w-4xl">
      <RoleGuard role="vendor" requireApprovedVendor>
        <ApprovedVendorDashboard />
      </RoleGuard>
    </Container>
  );
}
