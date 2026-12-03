"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth/auth-provider";
import { useOrderSession } from "@/components/orders/order-session-provider";
import { OrderSummary } from "@/components/orders/order-summary";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingIndicator } from "@/components/ui/loading-indicator";
import { ApiError } from "@/lib/api/client";
import {
  getOrderApiErrorMessage,
  getOrderById,
} from "@/lib/api/orders";
import type { OrderResponse } from "@/types/order";

type OrderDetailsState =
  | { orderId: string; customerId: number | null; status: "loading" }
  | {
      orderId: string;
      customerId: number;
      status: "loaded";
      order: OrderResponse;
    }
  | { orderId: string; customerId: number; status: "not-found" }
  | {
      orderId: string;
      customerId: number;
      status: "error";
      message: string;
    };

function isValidOrderId(orderId: string): boolean {
  if (!/^[1-9]\d*$/.test(orderId)) {
    return false;
  }

  const parsedId = Number(orderId);
  return Number.isSafeInteger(parsedId) && parsedId > 0;
}

export function OrderDetails({ orderId }: { orderId: string }) {
  const {
    accessToken,
    sessionMessage,
    signOut,
    status: authStatus,
    user,
  } = useAuth();
  const router = useRouter();
  const { hasRecentOrderAcknowledgement, recentOrder } = useOrderSession();
  const parsedId = isValidOrderId(orderId) ? Number(orderId) : null;
  const fallbackOrder =
    recentOrder?.order.id === parsedId ? recentOrder.order : null;
  const hasUnauthenticatedAcknowledgement =
    authStatus === "unauthenticated" &&
    parsedId !== null &&
    hasRecentOrderAcknowledgement(parsedId);
  const [state, setState] = useState<OrderDetailsState>({
    orderId,
    customerId: null,
    status: "loading",
  });

  useEffect(() => {
    if (!isValidOrderId(orderId) || parsedId === null) {
      return;
    }
    if (authStatus === "unauthenticated" && !hasUnauthenticatedAcknowledgement) {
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
    let active = true;
    void getOrderById(accessToken, parsedId, controller.signal)
      .then((order) => {
        if (active) {
          setState({
            orderId,
            customerId: requestCustomerId,
            status: "loaded",
            order,
          });
        }
      })
      .catch((error: unknown) => {
        if (!active || controller.signal.aborted) {
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          setState({
            orderId,
            customerId: requestCustomerId,
            status: "not-found",
          });
          return;
        }

        if (error instanceof ApiError && error.status === 401) {
          signOut();
          return;
        }

        setState({
          orderId,
          customerId: requestCustomerId,
          status: "error",
          message: getOrderApiErrorMessage(error),
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    authStatus,
    hasUnauthenticatedAcknowledgement,
    orderId,
    parsedId,
    router,
    signOut,
    user?.id,
    user?.role,
  ]);

  const currentCustomerId =
    authStatus === "authenticated" && user?.role === "customer"
      ? user.id
      : fallbackOrder
        ? recentOrder?.customerId ?? null
        : null;
  const stateMatchesCurrentCustomer =
    state.orderId === orderId && state.customerId === currentCustomerId;
  const displayOrder =
    stateMatchesCurrentCustomer && state.status === "loaded"
      ? state.order
      : fallbackOrder;
  const displayNotice =
    stateMatchesCurrentCustomer &&
    state.status === "error" &&
    fallbackOrder !== null
      ? "The latest order details could not be loaded. Showing the confirmation returned when you placed the order."
      : undefined;

  let content;
  if (!isValidOrderId(orderId)) {
    content = (
      <EmptyState
        title="Order not found"
        description="The order link is invalid."
      />
    );
  } else if (
    stateMatchesCurrentCustomer &&
    state.status === "not-found"
  ) {
    content = (
      <div className="grid gap-6">
        <EmptyState
          title="Order not found"
          description="This order may not exist or may not be available to your account."
        />
        <Link
          href="/orders"
          className="justify-self-start rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Go to My Orders
        </Link>
      </div>
    );
  } else if (
    stateMatchesCurrentCustomer &&
    state.status === "error" &&
    !fallbackOrder
  ) {
    content = (
      <div className="grid gap-6">
        <ErrorState title="Order could not be loaded" message={state.message} />
        <Link
          href="/orders"
          className="justify-self-start text-sm font-semibold text-brand hover:text-brand-dark"
        >
          Go to My Orders
        </Link>
      </div>
    );
  } else if (
    authStatus === "unauthenticated" &&
    hasUnauthenticatedAcknowledgement
  ) {
    content = (
      <div
        role="status"
        className="grid gap-4 rounded-2xl border border-brand/20 bg-soft p-6"
      >
        <div>
          <h2 className="font-semibold text-foreground">
            Order submitted successfully
          </h2>
          <p className="mt-2 text-sm leading-6 text-muted">
            Sign in again to view your order details.
          </p>
        </div>
        <Link
          href="/login"
          className="inline-flex min-h-11 items-center justify-center justify-self-start rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Sign in
        </Link>
      </div>
    );
  } else if (displayOrder) {
    content = (
      <div className="grid gap-6">
        {(!stateMatchesCurrentCustomer || state.status === "loading") &&
        !displayNotice ? (
          <p role="status" className="text-sm text-muted">
            Loading the latest order details…
          </p>
        ) : null}
        {displayNotice ? (
          <div
            role="status"
            className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm leading-6 text-amber-950"
          >
            {displayNotice}
          </div>
        ) : null}
        {recentOrder?.order.id === displayOrder.id &&
        recentOrder.cartRefreshFailed ? (
          <div
            role="status"
            className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm leading-6 text-amber-950"
          >
            Your order was created, but the cart could not be refreshed. The
            order is confirmed; no second order was submitted.
          </div>
        ) : null}
        <OrderSummary order={displayOrder}>
          <div className="flex flex-col gap-3 sm:flex-row">
            <Link
              href="/orders"
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              My Orders
            </Link>
            <Link
              href="/products"
              className="inline-flex min-h-11 items-center justify-center rounded-xl border border-border px-5 py-3 text-sm font-semibold text-foreground hover:border-brand hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              Continue shopping
            </Link>
          </div>
        </OrderSummary>
        {authStatus !== "authenticated" ? (
          <Link
            href="/login"
            className="text-sm font-semibold text-brand hover:text-brand-dark"
          >
            Sign in to view the latest order details
          </Link>
        ) : null}
      </div>
    );
  } else if (authStatus === "error") {
    content = (
      <ErrorState
        title="Your session could not be verified"
        message={
          sessionMessage ??
          "Check your connection, then sign in again to view this order."
        }
      />
    );
  } else if (authStatus === "unauthenticated") {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Redirecting to sign in..." />
      </Card>
    );
  } else {
    content = (
      <Card className="p-7 sm:p-10">
        <LoadingIndicator label="Loading order details..." />
      </Card>
    );
  }

  return (
    <div>
      <div className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-brand">
          Order confirmation
        </p>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">
          Order details
        </h1>
      </div>
      {content}
    </div>
  );
}
