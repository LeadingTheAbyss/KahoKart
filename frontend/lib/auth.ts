"use client";

import { useCallback, useEffect, useState } from "react";
import { API } from "./api";

export type User = { id: number; name: string; phone: string | null; email?: string | null; deviceId: string };

const TOKEN_KEY = "bolo-token";
const USER_KEY = "bolo-user";
const EVENT = "bolo-auth";

function read<T>(key: string): T | null {
  try {
    const v = localStorage.getItem(key);
    return v ? (JSON.parse(v) as T) : null;
  } catch {
    return null;
  }
}

function store(token: string | null, user: User | null) {
  try {
    if (token && user) {
      localStorage.setItem(TOKEN_KEY, JSON.stringify(token));
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    }
  } catch {
    /* storage blocked: the session lasts for this page only */
  }
  window.dispatchEvent(new Event(EVENT));
}

/** The logged-in person's cart id, if any (used by the order screen). */
export function accountDeviceId(): string | null {
  return read<User>(USER_KEY)?.deviceId ?? null;
}

async function call<T>(path: string, init: RequestInit = {}, token?: string | null): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`${API}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
  } catch {
    throw new Error("Can't reach the server. Is the backend running?");
  }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "Something went wrong. Please try again.");
  return body as T;
}

type AuthResult = { token: string; user: User };

export function useAuth() {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const sync = () => setUser(read<User>(USER_KEY));
    sync();
    setReady(true);
    window.addEventListener(EVENT, sync);
    window.addEventListener("storage", sync);
    // confirm the saved session is still valid on the server
    const token = read<string>(TOKEN_KEY);
    if (token) {
      call<{ user: User }>("/api/auth/me", {}, token)
        .then((r) => store(token, r.user))
        .catch((e: Error) => {
          if (!/reach the server/.test(e.message)) store(null, null);
        });
    }
    return () => {
      window.removeEventListener(EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  const login = useCallback(async (phone: string, password: string) => {
    const r = await call<AuthResult>("/api/auth/login", { method: "POST", body: JSON.stringify({ phone, password }) });
    store(r.token, r.user);
    return r.user;
  }, []);

  const signup = useCallback(async (name: string, phone: string, password: string) => {
    const r = await call<AuthResult>("/api/auth/signup", { method: "POST", body: JSON.stringify({ name, phone, password }) });
    store(r.token, r.user);
    return r.user;
  }, []);

  const googleLogin = useCallback(async (credential: string) => {
    const r = await call<AuthResult>("/api/auth/google", { method: "POST", body: JSON.stringify({ credential }) });
    store(r.token, r.user);
    return r.user;
  }, []);

  const logout = useCallback(async () => {
    const token = read<string>(TOKEN_KEY);
    store(null, null);
    await call("/api/auth/logout", { method: "POST" }, token).catch(() => undefined);
  }, []);

  return { user, ready, login, signup, googleLogin, logout };
}

/** The Google OAuth client id the server is configured with, or null when Google sign-in is off. */
export async function fetchGoogleClientId(): Promise<string | null> {
  try {
    const r = await call<{ googleClientId: string | null }>("/api/auth/config");
    return r.googleClientId;
  } catch {
    return null;
  }
}