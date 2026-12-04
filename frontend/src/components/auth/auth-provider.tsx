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
import { getAuthErrorMessage } from "@/lib/auth/messages";
import type { UserResponse, UserRole } from "@/types/auth";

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
  accountUnavailable: boolean;
  signIn: (accessToken: string) => Promise<UserResponse>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function isUserRole(role: unknown): role is UserRole {
  return role === "customer" || role === "vendor" || role === "admin";
}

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
  const [accountUnavailable, setAccountUnavailable] = useState(false);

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
          setAccountUnavailable(false);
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

        if (!profile || !isUserRole(profile.role)) {
          removeStoredToken();
          setAccessToken(null);
          setUser(null);
          setStatus("error");
          setSessionMessage(
            "The backend did not return a valid account profile. Please sign in again.",
          );
          return;
        }

        if (!profile.is_active) {
          const removed = removeStoredToken();
          setAccessToken(null);
          setUser(null);
          setAccountUnavailable(true);
          setStatus("unauthenticated");
          setSessionMessage(
            removed
              ? "This account is inactive and cannot access protected pages."
              : "This account is inactive, and browser storage could not be cleared. Clear this site's session data before continuing.",
          );
          return;
        }

        setAccessToken(savedToken);
        setUser(profile);
        setSessionMessage(null);
        setAccountUnavailable(false);
        setStatus("authenticated");
      } catch (error) {
        if (!active) {
          return;
        }

        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          const removed = removeStoredToken();
          setAccessToken(null);
          setUser(null);
          const unavailable = error.status === 403;
          setAccountUnavailable(unavailable);
          setStatus("unauthenticated");
          setSessionMessage(
            unavailable
              ? removed
                ? "This account is inactive and cannot access protected pages."
                : "This account is inactive, and browser storage could not be cleared. Clear this site's session data before continuing."
              : removed
                ? "Your session is expired or no longer authorized. Please sign in again."
                : "Your session is no longer authorized, and browser storage could not be cleared. Clear this site's session data before continuing.",
          );
          return;
        }

        setAccountUnavailable(false);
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
    setAccountUnavailable(false);
    setStatus("loading");

    try {
      const profile = await apiClient.get<UserResponse>(AUTH_ENDPOINTS.me, {
        accessToken: token,
      });

      if (!profile || !isUserRole(profile.role)) {
        throw new Error("The backend did not return a valid account profile.");
      }

      if (!profile.is_active) {
        throw new Error("This account is inactive.");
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
      setAccountUnavailable(false);
      setStatus("authenticated");
      return profile;
    } catch (error) {
      const removed = removeStoredToken();
      setAccessToken(null);
      setUser(null);
      const unavailable =
        error instanceof ApiError && error.status === 403;
      setAccountUnavailable(unavailable);
      setStatus("unauthenticated");
      if (unavailable) {
        setSessionMessage(
          removed
            ? "This account is inactive and cannot access protected pages."
            : "This account is inactive, and browser storage could not be cleared. Clear this site's session data before continuing.",
        );
      } else if (!removed) {
        setSessionMessage(
          "The sign-in was not retained and browser storage could not be cleared. Clear this site's session data before continuing.",
        );
      } else {
        setSessionMessage(null);
      }
      throw error;
    }
  }, []);

  const signOut = useCallback(() => {
    const removed = removeStoredToken();
    setAccessToken(null);
    setUser(null);
    setAccountUnavailable(false);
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
      accountUnavailable,
      signIn,
      signOut,
    }),
    [
      accessToken,
      accountUnavailable,
      sessionMessage,
      signIn,
      signOut,
      status,
      user,
    ],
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
