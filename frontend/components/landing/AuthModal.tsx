"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { fetchGoogleClientId } from "@/lib/auth";

type Mode = "login" | "signup";

export function AuthModal({
  open,
  initialMode = "login",
  onClose,
  login,
  signup,
  onGoogle,
}: {
  open: boolean;
  initialMode?: Mode;
  onClose: () => void;
  login: (phone: string, password: string) => Promise<{ name: string }>;
  signup: (name: string, phone: string, password: string) => Promise<{ name: string }>;
  onGoogle: (credential: string) => Promise<void>;
}) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setMode(initialMode);
    setError(null);
    setPassword("");
    const prev = document.activeElement as HTMLElement | null;
    document.body.style.overflow = "hidden";
    setTimeout(() => first.current?.focus(), 30);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && dialog.current) {
        // keep keyboard focus inside the dialog
        const f = dialog.current.querySelectorAll<HTMLElement>("button, input, a[href]");
        const list = Array.from(f).filter((el) => !el.hasAttribute("disabled"));
        if (!list.length) return;
        const a = list[0];
        const z = list[list.length - 1];
        if (e.shiftKey && document.activeElement === a) {
          e.preventDefault();
          z.focus();
        } else if (!e.shiftKey && document.activeElement === z) {
          e.preventDefault();
          a.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
      prev?.focus?.();
    };
  }, [open, initialMode, onClose]);

  useEffect(() => {
    setError(null);
    setTimeout(() => first.current?.focus(), 30);
  }, [mode]);

  if (!open) return null;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const u = mode === "login" ? await login(phone, password) : await signup(name, phone, password);
      toast.success(mode === "login" ? `Welcome back, ${u.name}!` : `Account created. Welcome, ${u.name}!`);
      setName("");
      setPhone("");
      setPassword("");
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const field =
    "w-full rounded-xl border border-sand-6 bg-white px-4 py-3 text-base text-sand-12 placeholder:text-sand-9 transition focus:border-grass-9 focus:outline-none focus:ring-4 focus:ring-grass-4";

  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-4">
      <button aria-label="Close" onClick={onClose} className="fade-in absolute inset-0 !min-h-0 cursor-default bg-sand-12/40 backdrop-blur-sm" />
      <div
        ref={dialog}
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-title"
        className="pop-in relative w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl sm:p-8"
      >
        <button
          onClick={onClose}
          aria-label="Close"
          className="absolute right-3 top-3 grid !min-h-0 h-10 w-10 !min-w-0 place-items-center rounded-full text-sand-11 transition hover:bg-sand-3"
        >
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>

        <h2 id="auth-title" className="text-2xl font-bold">
          {mode === "login" ? "Welcome back" : "Create your account"}
        </h2>
        <p className="mt-1 text-sand-11">
          {mode === "login" ? "Log in so your cart and language follow you." : "One account for you or the person you order for."}
        </p>

        <div className="mt-5 grid grid-cols-2 rounded-xl bg-sand-3 p-1" role="tablist">
          {(["login", "signup"] as Mode[]).map((m) => (
            <button
              key={m}
              role="tab"
              aria-selected={mode === m}
              onClick={() => setMode(m)}
              className={`!min-h-0 rounded-lg py-2 text-base font-semibold transition ${
                mode === m ? "bg-white text-sand-12 shadow-card" : "text-sand-11 hover:text-sand-12"
              }`}
            >
              {m === "login" ? "Log in" : "Sign up"}
            </button>
          ))}
        </div>

        <GoogleButton
          mode={mode}
          onCredential={async (credential) => {
            setError(null);
            setBusy(true);
            try {
              await onGoogle(credential);
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        />

        <form onSubmit={submit} className="mt-5 flex flex-col gap-4" noValidate>
          {mode === "signup" && (
            <label className="flex flex-col gap-1.5">
              <span className="text-base font-medium">Your name</span>
              <input ref={first} className={field} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" placeholder="e.g. Asha Sharma" />
            </label>
          )}
          <label className="flex flex-col gap-1.5">
            <span className="text-base font-medium">Mobile number</span>
            <div className="flex">
              <span className="grid place-items-center rounded-l-xl border border-r-0 border-sand-6 bg-sand-2 px-3 text-sand-11">+91</span>
              <input
                ref={mode === "login" ? first : undefined}
                className={`${field} rounded-l-none`}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                inputMode="numeric"
                autoComplete="tel-national"
                placeholder="98765 43210"
              />
            </div>
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-base font-medium">Password</span>
            <div className="relative">
              <input
                className={`${field} pr-20`}
                type={show ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                placeholder={mode === "signup" ? "At least 6 characters" : ""}
              />
              <button
                type="button"
                onClick={() => setShow((s) => !s)}
                className="absolute right-2 top-1/2 !min-h-0 -translate-y-1/2 rounded-lg px-2 py-1 text-base font-medium text-grass-11 hover:bg-grass-2"
              >
                {show ? "Hide" : "Show"}
              </button>
            </div>
          </label>

          {error && (
            <p role="alert" className="rounded-xl bg-red-2 px-4 py-2.5 text-base text-red-11">
              {error}
            </p>
          )}

          <button type="submit" disabled={busy} className="key-go mt-1 h-14 text-lg">
            {busy ? (
              <span className="h-5 w-5 animate-spin rounded-full border-[3px] border-white/40 border-t-white" />
            ) : mode === "login" ? (
              "Log in"
            ) : (
              "Create account"
            )}
          </button>
        </form>

        <p className="mt-5 text-center text-base text-sand-11">
          {mode === "login" ? "New here? " : "Already have an account? "}
          <button onClick={() => setMode(mode === "login" ? "signup" : "login")} className="!min-h-0 font-semibold text-grass-11 hover:underline">
            {mode === "login" ? "Create an account" : "Log in"}
          </button>
        </p>
      </div>
    </div>
  );
}

/* ------------------------------ Google sign-in ------------------------------ */

type GoogleId = {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void; ux_mode?: string }) => void;
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void;
};
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let gsiLoad: Promise<void> | null = null;
function loadGsi(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  gsiLoad ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client";
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => {
      gsiLoad = null;
      reject(new Error("Couldn't load Google sign-in."));
    };
    document.head.appendChild(s);
  });
  return gsiLoad;
}

export function GoogleButton({
  mode = "login",
  onCredential,
  divider = "or with your mobile number",
  text,
  className = "mt-5",
  label,
}: {
  mode?: Mode;
  onCredential: (credential: string) => void;
  divider?: string | null;
  text?: "continue_with" | "signin_with" | "signup_with";
  className?: string;
  label?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const cb = useRef(onCredential);
  cb.current = onCredential;
  const [clientId, setClientId] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    fetchGoogleClientId().then(setClientId);
  }, []);

  useEffect(() => {
    if (!clientId || !box.current) return;
    let live = true;
    loadGsi()
      .then(() => {
        if (!live || !box.current || !window.google) return;
        const id = window.google.accounts.id;
        id.initialize({ client_id: clientId, callback: (r) => cb.current(r.credential) });
        box.current.innerHTML = "";
        id.renderButton(box.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          shape: "pill",
          text: text ?? (mode === "login" ? "signin_with" : "signup_with"),
          width: Math.min(box.current.offsetWidth || 360, 400),
        });
        // Google draws nothing (a 0px iframe) when this site's address is not an authorized origin for the client ID
        setTimeout(() => {
          const f = box.current?.querySelector("iframe");
          if (live && f && f.offsetHeight === 0) {
            console.warn(
              `[Google sign-in] Google refused the button for ${window.location.origin}. Add it to the OAuth client's Authorized JavaScript origins in Google Cloud Console.`
            );
            setClientId(null);
          }
        }, 4000);
      })
      .catch(() => live && setClientId(null));
    return () => {
      live = false;
    };
  }, [clientId, mode, text]);

  // not configured on the server (or still checking): show nothing
  if (!clientId) return null;

  return (
    <div className={className}>
      {label && <p className="mb-2.5 text-sm font-medium text-sand-11">{label}</p>}
      <div ref={box} className="flex min-h-[44px] justify-center" />
      {divider && (
        <div className="mt-5 flex items-center gap-3 text-sm text-sand-10">
          <span className="h-px flex-1 bg-sand-5" />
          {divider}
          <span className="h-px flex-1 bg-sand-5" />
        </div>
      )}
    </div>
  );
}