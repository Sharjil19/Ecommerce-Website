"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiError, apiClient } from "@/lib/api/client";
import { AUTH_ENDPOINTS } from "@/lib/api/endpoints";
import {
  getAuthErrorMessage,
  NonCustomerAccountError,
} from "@/lib/auth/messages";
import type { UserResponse } from "@/types/auth";

const SESSION_TOKEN_KEY = "nexcart.customer.access_token";

export type AuthStatus =
  | "loading"
  | "authenticated"
  | "unauthenticated"
  | "error";

interface AuthContextValue {
  accessToken: string | null;
  status: AuthStatus;
  user: UserResponse | null;
  sessionMessage: string | null;
  signIn: (accessToken: string) => Promise<UserResponse>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function removeStoredToken(): boolean {
  try {
    window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    return true;
  } catch {
    return false;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<UserResponse | null>(null);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      let savedToken: string | null;
      try {
        savedToken = window.sessionStorage.getItem(SESSION_TOKEN_KEY);
      } catch {
        if (active) {
          setStatus("error");
          setSessionMessage(
            "This browser does not allow session storage, so NexCart could not restore your sign-in.",
          );
        }
        return;
      }

      if (!savedToken) {
        if (active) {
          setStatus("unauthenticated");
        }
        return;
      }

      try {
        const profile = await apiClient.get<UserResponse>(AUTH_ENDPOINTS.me, {
          accessToken: savedToken,
        });

        if (!active) {
          return;
        }

        if (!profile) {
          setStatus("error");
          setSessionMessage(
            "The backend did not return a profile. Please try signing in again.",
          );
          return;
        }

        if (profile.role !== "customer") {
          const removed = removeStoredToken();
          setAccessToken(null);
          setUser(null);
          setStatus("unauthenticated");
          setSessionMessage(
            removed
              ? "Only customer accounts can access customer pages. Please sign in with a customer account."
              : "This account is not a customer account. Browser storage could not be cleared; clear this site's session data before continuing.",
          );
          return;
        }

        setAccessToken(savedToken);
        setUser(profile);
        setSessionMessage(null);
        setStatus("authenticated");
      } catch (error) {
        if (!active) {
          return;
        }

        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          const removed = removeStoredToken();
          setAccessToken(null);
          setUser(null);
          setStatus("unauthenticated");
          setSessionMessage(
            removed
              ? "Your session is expired or no longer authorized. Please sign in again."
              : "Your session is no longer authorized, and browser storage could not be cleared. Clear this site's session data before continuing.",
          );
          return;
        }

        setStatus("error");
        setSessionMessage(
          getAuthErrorMessage(
            error,
            "We couldn't verify your session. Check your connection and try again.",
          ),
        );
      }
    }

    void restoreSession();
    return () => {
      active = false;
    };
  }, []);

  const signIn = useCallback(async (token: string) => {
    try {
      window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    } catch {
      throw new Error(
        "Browser session storage is unavailable. NexCart cannot safely keep this tab signed in.",
      );
    }

    setAccessToken(null);
    setUser(null);
    setSessionMessage(null);
    setStatus("loading");

    try {
      const profile = await apiClient.get<UserResponse>(AUTH_ENDPOINTS.me, {
        accessToken: token,
      });

      if (!profile) {
        throw new Error("The backend did not return a customer profile.");
      }

      if (profile.role !== "customer") {
        throw new NonCustomerAccountError();
      }

      try {
        window.sessionStorage.setItem(SESSION_TOKEN_KEY, token);
      } catch {
        throw new Error(
          "Browser session storage is unavailable. NexCart could not keep this tab signed in.",
        );
      }

      setAccessToken(token);
      setUser(profile);
      setStatus("authenticated");
      return profile;
    } catch (error) {
      const removed = removeStoredToken();
      setAccessToken(null);
      setUser(null);
      setStatus("unauthenticated");
      if (!removed) {
        setSessionMessage(
          "The sign-in was not retained and browser storage could not be cleared. Clear this site's session data before continuing.",
        );
      }
      throw error;
    }
  }, []);

  const signOut = useCallback(() => {
    const removed = removeStoredToken();
    setAccessToken(null);
    setUser(null);
    setStatus("unauthenticated");
    setSessionMessage(
      removed
        ? null
        : "You are signed out in this page, but browser storage could not be cleared. Clear this site's session data before continuing.",
    );
  }, []);

  const value = useMemo(
    () => ({
      accessToken,
      status,
      user,
      sessionMessage,
      signIn,
      signOut,
    }),
    [accessToken, sessionMessage, signIn, signOut, status, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
