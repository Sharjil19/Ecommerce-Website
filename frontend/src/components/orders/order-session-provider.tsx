"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  useAuth,
  type AuthStatus,
} from "@/components/auth/auth-provider";
import type { OrderResponse } from "@/types/order";

interface RecentOrder {
  customerId: number;
  order: OrderResponse;
  cartRefreshFailed: boolean;
  expiresAt: number;
}

const RECENT_ORDER_TTL_MS = 5 * 60 * 1000;

interface OrderSessionValue {
  recentOrder: RecentOrder | null;
  rememberOrder: (order: OrderResponse) => void;
  markCartRefreshFailed: (orderId: number) => void;
  clearRecentOrder: () => void;
  hasRecentOrderAcknowledgement: (orderId: number) => boolean;
}

const OrderSessionContext = createContext<OrderSessionValue | null>(null);

function OrderSession({
  authStatus,
  children,
  customerId,
}: {
  children: ReactNode;
  customerId: number | null;
  authStatus: AuthStatus;
}) {
  const [recentOrder, setRecentOrder] = useState<RecentOrder | null>(null);
  const expiryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (expiryTimer.current !== null) {
        clearTimeout(expiryTimer.current);
      }
    },
    [],
  );

  const rememberOrder = useCallback(
    (order: OrderResponse) => {
      if (customerId === null) {
        throw new Error("A customer session is required to retain an order.");
      }

      if (expiryTimer.current !== null) {
        clearTimeout(expiryTimer.current);
      }

      const expiresAt = Date.now() + RECENT_ORDER_TTL_MS;
      setRecentOrder({
        customerId,
        order,
        cartRefreshFailed: false,
        expiresAt,
      });
      expiryTimer.current = setTimeout(() => {
        setRecentOrder((current) =>
          current?.order.id === order.id &&
          current.expiresAt === expiresAt
            ? null
            : current,
        );
        expiryTimer.current = null;
      }, RECENT_ORDER_TTL_MS);
    },
    [customerId],
  );

  const markCartRefreshFailed = useCallback((orderId: number) => {
    setRecentOrder((current) =>
      current?.order.id === orderId
        ? { ...current, cartRefreshFailed: true }
        : current,
    );
  }, []);

  const clearRecentOrder = useCallback(() => {
    if (expiryTimer.current !== null) {
      clearTimeout(expiryTimer.current);
      expiryTimer.current = null;
    }
    setRecentOrder(null);
  }, []);

  const hasRecentOrderAcknowledgement = useCallback(
    (orderId: number) =>
      authStatus === "unauthenticated" &&
      recentOrder?.order.id === orderId,
    [authStatus, recentOrder],
  );

  const value = useMemo(
    () => ({
      recentOrder:
        recentOrder &&
        authStatus === "authenticated" &&
        recentOrder.customerId === customerId
          ? recentOrder
          : null,
      rememberOrder,
      markCartRefreshFailed,
      clearRecentOrder,
      hasRecentOrderAcknowledgement,
    }),
    [
      authStatus,
      clearRecentOrder,
      customerId,
      hasRecentOrderAcknowledgement,
      markCartRefreshFailed,
      recentOrder,
      rememberOrder,
    ],
  );

  return (
    <OrderSessionContext.Provider value={value}>
      {children}
    </OrderSessionContext.Provider>
  );
}

export function OrderSessionProvider({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const customerId =
    auth.status === "authenticated" && auth.user?.role === "customer"
      ? auth.user.id
      : null;
  return (
    <OrderSession authStatus={auth.status} customerId={customerId}>
      {children}
    </OrderSession>
  );
}

export function useOrderSession(): OrderSessionValue {
  const context = useContext(OrderSessionContext);
  if (!context) {
    throw new Error(
      "useOrderSession must be used within an OrderSessionProvider.",
    );
  }
  return context;
}
