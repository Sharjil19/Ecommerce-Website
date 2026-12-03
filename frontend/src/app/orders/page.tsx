"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth/auth-provider";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { OrderSummary } from "@/components/orders/order-summary";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Container } from "@/components/ui/container";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingIndicator } from "@/components/ui/loading-indicator";
import {
  getMyOrders,
  getOrderApiErrorMessage,
} from "@/lib/api/orders";
import { ApiError } from "@/lib/api/client";
import type { OrderResponse } from "@/types/order";

type OrderHistoryState =
  | { customerId: number | null; status: "loading" }
  | { customerId: number; status: "loaded"; orders: OrderResponse[] }
  | { customerId: number; status: "error"; message: string };

export default function OrdersPage() {
  const {
    accessToken,
    sessionMessage,
    signOut,
    status: authStatus,
    user,
  } = useAuth();
  const router = useRouter();
  const [state, setState] = useState<OrderHistoryState>({
    customerId: null,
    status: "loading",
  });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (authStatus === "unauthenticated") {
      router.replace("/login");
      return;
    }
    if (
      authStatus === "authenticated" &&
      (user?.role !== "customer" || !accessToken)
    ) {
      router.replace("/login");
      return;
    }
    if (
      authStatus !== "authenticated" ||
      user?.role !== "customer" ||
      !accessToken
    ) {
      return;
    }

    const controller = new AbortController();
    const requestCustomerId = user.id;
    void getMyOrders(accessToken, controller.signal)
      .then((orders) => {
        if (!controller.signal.aborted) {
          setState({
            customerId: requestCustomerId,
            status: "loaded",
            orders,
          });
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          signOut();
          router.replace("/login");
          return;
        }
        setState({
          customerId: requestCustomerId,
          status: "error",
          message: getOrderApiErrorMessage(error),
        });
      });
    return () => controller.abort();
  }, [
    accessToken,
    authStatus,
    reloadKey,
    router,
    signOut,
    user?.id,
    user?.role,
  ]);

  const currentState =
    state.customerId === (user?.id ?? null)
      ? state
      : { customerId: user?.id ?? null, status: "loading" as const };

  let content;
  if (authStatus === "loading") {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Restoring your customer session..." />
      </Card>
    );
  } else if (authStatus === "error") {
    content = (
      <ErrorState
        title="Your session could not be verified"
        message={
          sessionMessage ??
          "Check your connection, then sign in again to view your orders."
        }
      />
    );
  } else if (authStatus === "unauthenticated") {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Redirecting to sign in..." />
      </Card>
    );
  } else if (user?.role !== "customer" || !accessToken) {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Redirecting to sign in..." />
      </Card>
    );
  } else if (currentState.status === "loading") {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Loading your orders..." />
      </Card>
    );
  } else if (currentState.status === "error") {
    content = (
      <div className="grid gap-5">
        <ErrorState
          title="Your orders could not be loaded"
          message={currentState.message}
        />
        <Button
          className="justify-self-start"
          onClick={() => {
            setState({
              customerId: user?.id ?? null,
              status: "loading",
            });
            setReloadKey((key) => key + 1);
          }}
          variant="outline"
        >
          Retry
        </Button>
      </div>
    );
  } else if (currentState.orders.length === 0) {
    content = (
      <div className="grid gap-6">
        <EmptyState
          title="No orders yet"
          description="Orders you place will appear here."
        />
        <Link
          href="/products"
          className="justify-self-start rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Browse products
        </Link>
      </div>
    );
  } else {
    content = (
      <div className="grid gap-6">
        {currentState.orders.map((order) => (
          <OrderSummary key={order.id} order={order} showShippingAddress={false}>
            <Link
              href={`/orders/${order.id}`}
              aria-label={`View details for order ${order.id}`}
              className="justify-self-start rounded-xl border border-border px-4 py-2.5 text-sm font-semibold text-foreground transition hover:border-brand hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              View details
            </Link>
          </OrderSummary>
        ))}
      </div>
    );
  }

  return (
    <>
      <SiteHeader />
      <main className="flex-1 py-12 sm:py-16">
        <Container className="max-w-4xl">
          <div className="mb-9 max-w-2xl">
            <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">
              Your account
            </p>
            <h1 className="mt-3 text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">
              My Orders
            </h1>
            <p className="mt-4 leading-7 text-muted">
              Your order history, with status and item details returned by NexCart.
            </p>
          </div>
          {content}
        </Container>
      </main>
      <SiteFooter />
    </>
  );
}
