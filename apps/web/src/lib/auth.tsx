"use client";

/**
 * Minimal auth state: JWT + user cached in localStorage, verified against
 * /auth/me on load. Demo-scope simplicity (see api.ts note on the
 * localStorage trade-off).
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, getToken, setToken, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: {
    name: string;
    email: string;
    password: string;
    role: "customer" | "vendor";
    store_name?: string;
  }) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

const USER_KEY = "qk_user";

function readCachedUser(): User | null {
  if (typeof window === "undefined") return null;
  try {
    const cached = window.localStorage.getItem(USER_KEY);
    return cached ? (JSON.parse(cached) as User) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  // Lazy initialisers: the cached user (if any) is the first render's
  // state; the effect below only verifies it against /auth/me and updates
  // state from promise callbacks.
  const [user, setUser] = useState<User | null>(readCachedUser);
  const [loading, setLoading] = useState<boolean>(
    () => typeof window !== "undefined" && !!getToken() && !readCachedUser()
  );

  useEffect(() => {
    if (!getToken()) return;
    let cancelled = false;
    api
      .me()
      .then((u) => {
        if (cancelled) return;
        setUser(u);
        window.localStorage.setItem(USER_KEY, JSON.stringify(u));
      })
      .catch(() => {
        if (cancelled) return;
        setToken(null);
        window.localStorage.removeItem(USER_KEY);
        setUser(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const accept = useCallback((token: string, u: User) => {
    setToken(token);
    window.localStorage.setItem(USER_KEY, JSON.stringify(u));
    setUser(u);
    return u;
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const resp = await api.login(email, password);
      return accept(resp.access_token, resp.user);
    },
    [accept]
  );

  const register = useCallback(
    async (payload: Parameters<AuthState["register"]>[0]) => {
      const resp = await api.register(payload);
      return accept(resp.access_token, resp.user);
    },
    [accept]
  );

  const logout = useCallback(() => {
    setToken(null);
    window.localStorage.removeItem(USER_KEY);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/**
 * Guard for protected pages (defect D-4): once auth state has loaded,
 * an anonymous visitor is redirected to /login with a `next` parameter
 * pointing back here, instead of being shown a dead-end message.
 * Logged-in users with the wrong role are NOT bounced — pages keep
 * their own "wrong account" notice for that case. Returns the same
 * { user, loading } pair as useAuth so pages can swap it in directly.
 */
export function useRequireRole(): AuthState {
  const auth = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const { user, loading } = auth;
  useEffect(() => {
    if (!loading && !user) {
      router.replace(`/login?next=${encodeURIComponent(pathname ?? "/")}`);
    }
  }, [user, loading, router, pathname]);
  return auth;
}
