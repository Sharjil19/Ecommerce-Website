"use client";

import { Suspense } from "react";
import type { ReactNode } from "react";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { RoleGuard } from "@/components/auth/role-guard";
import { LoadingIndicator } from "@/components/ui/loading-indicator";

export default function VendorLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteHeader />
      <main className="flex-1 py-10 sm:py-14">
        <Suspense
          fallback={
            <div className="flex min-h-64 items-center justify-center">
              <LoadingIndicator label="Opening your vendor account…" />
            </div>
          }
        >
          <RoleGuard role="vendor">{children}</RoleGuard>
        </Suspense>
      </main>
      <SiteFooter />
    </>
  );
}
