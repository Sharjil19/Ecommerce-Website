"use client";

import type { ReactNode } from "react";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { RoleGuard } from "@/components/auth/role-guard";

export default function VendorLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteHeader />
      <main className="flex-1 py-10 sm:py-14">
        <RoleGuard role="vendor">{children}</RoleGuard>
      </main>
      <SiteFooter />
    </>
  );
}
