import Link from "next/link";
import { RoleGuard } from "@/components/auth/role-guard";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { Card } from "@/components/ui/card";
import { Container } from "@/components/ui/container";

export default function AdminPlaceholderPage() {
  return (
    <>
      <SiteHeader />
      <main className="flex flex-1 items-center py-12 sm:py-16">
        <Container className="max-w-3xl">
          <RoleGuard role="admin">
            <Card className="grid gap-5 p-7 sm:p-10">
              <div>
                <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">
                  Platform administration
                </p>
                <h1 className="mt-2 text-3xl font-semibold tracking-tight text-foreground">
                  Admin account
                </h1>
                <p className="mt-3 leading-7 text-muted">
                  Your administrator session is active. The admin dashboard is
                  not part of this implementation.
                </p>
              </div>
              <Link
                href="/"
                className="inline-flex min-h-11 items-center justify-center justify-self-start rounded-xl border border-border px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Return to storefront
              </Link>
            </Card>
          </RoleGuard>
        </Container>
      </main>
      <SiteFooter />
    </>
  );
}
