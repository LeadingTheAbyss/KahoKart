"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Mark } from "@/components/art";
import { AuthModal, GoogleButton } from "@/components/landing/AuthModal";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { HeroDemo } from "@/components/landing/HeroDemo";
import { useAuth, type User } from "@/lib/auth";

type OpenAuth = (mode: "login" | "signup") => void;

/* ---------------------------------- helpers ---------------------------------- */

function useReveal() {
  useEffect(() => {
    const els = document.querySelectorAll<HTMLElement>(".reveal");
    if (!("IntersectionObserver" in window)) {
      els.forEach((e) => e.classList.add("shown"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("shown");
            io.unobserve(en.target);
          }
        }),
      { threshold: 0.12 }
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, []);
}

function Svg({ d, className = "h-6 w-6" }: { d: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={d} />
    </svg>
  );
}

const I = {
  arrow: "M5 12h14M13 6l6 6-6 6",
  mic: "M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3",
  text: "M4 7V5h16v2M9 19h6M12 5v14",
  lang: "M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 3-3 7-7 9M13 21l4-9 4 9M14.5 17.5h5",
  taps: "M9 11V6a2 2 0 1 1 4 0v5M13 11V9a2 2 0 1 1 4 0v4a7 7 0 0 1-7 7h-.5A5.5 5.5 0 0 1 4 14.5V13a2 2 0 1 1 4 0",
  lock: "M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3",
  scale: "M12 4v16M5 8h14M7 8l-3 6a3 3 0 0 0 6 0zM17 8l-3 6a3 3 0 0 0 6 0zM8 20h8",
  shield: "M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z",
  hand: "M7 11V5a1.5 1.5 0 0 1 3 0v5M10 10V4a1.5 1.5 0 0 1 3 0v6M13 10V5a1.5 1.5 0 0 1 3 0v7M16 12v-1a1.5 1.5 0 0 1 3 0v3a7 7 0 0 1-7 7h-1a6 6 0 0 1-5-2.7L3.5 15a1.5 1.5 0 0 1 2.4-1.8L7 14.5",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
  pin: "M12 21s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12zM12 7a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z",
  cart: "M3 4h2l2.4 11h11L21 7H6.2M9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM18 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
  check: "M5 12.5l4.5 4.5L19 7",
  plus: "M12 5v14M5 12h14",
  menu: "M4 7h16M4 12h16M4 17h16",
  x: "M6 6l12 12M18 6L6 18",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  logout: "M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l-5-5 5-5M5 12h11",
  bolt: "M13 2L4 14h7l-1 8 9-12h-7z",
};

/* ----------------------------------- nav ------------------------------------ */

const LINKS = [
  { href: "#problem", label: "Problem" },
  { href: "#solution", label: "Solution" },
  { href: "#how", label: "How it works" },
  { href: "#faq", label: "FAQ" },
];

function UserMenu({ name, phone, email, onLogout }: { name: string; phone: string | null; email?: string | null; onLogout: () => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  const initials = name
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        className="flex items-center gap-2 rounded-full border border-sand-5 bg-white py-1 pl-1 pr-3 shadow-card transition hover:border-sand-8"
      >
        <span className="grid h-8 w-8 place-items-center rounded-full bg-grass-3 text-sm font-bold text-grass-11">{initials}</span>
        <span className="hidden max-w-[8rem] truncate text-sm font-medium sm:inline">{name.split(" ")[0]}</span>
      </button>
      {open && (
        <div role="menu" className="pop-in absolute right-0 mt-2 w-60 overflow-hidden rounded-2xl border border-sand-5 bg-white shadow-xl">
          <div className="border-b border-sand-4 px-4 py-3">
            <div className="truncate font-semibold">{name}</div>
            <div className="truncate text-sm text-sand-11">{phone ? `+91 ${phone.replace(/(\d{5})(\d{5})/, "$1 $2")}` : email}</div>
          </div>
          <Link role="menuitem" href="/order" className="flex items-center gap-2 px-4 py-3 text-sm hover:bg-sand-2">
            <Svg d={I.cart} className="h-4 w-4" /> Start an order
          </Link>
          <button role="menuitem" onClick={onLogout} className="flex w-full items-center gap-2 px-4 py-3 text-left text-sm text-red-11 hover:bg-red-2">
            <Svg d={I.logout} className="h-4 w-4" /> Log out
          </button>
        </div>
      )}
    </div>
  );
}

function Nav({ onLogin, user, ready, logout }: { onLogin: OpenAuth; user: User | null; ready: boolean; logout: () => void }) {
  const [scrolled, setScrolled] = useState(false);
  const [menu, setMenu] = useState(false);
  const [active, setActive] = useState("");

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 8);
      let cur = "";
      for (const l of LINKS) {
        const el = document.querySelector(l.href);
        if (el && el.getBoundingClientRect().top < 140) cur = l.href;
      }
      setActive(cur);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={`fixed inset-x-0 top-0 z-40 transition-all duration-300 ${
        scrolled || menu ? "border-b border-sand-4 bg-white/85 shadow-[0_8px_24px_-16px_rgba(0,0,0,0.15)] backdrop-blur-lg" : "bg-transparent"
      }`}
    >
      <nav className="mx-auto flex h-[72px] max-w-6xl items-center gap-6 px-4 sm:px-6">
        <a href="#top" className="flex items-center gap-2.5" aria-label="KahoKart home">
          <Mark className="h-9 w-9 !text-lg" />
          <span className="text-xl font-bold tracking-tight">
            Kaho<span className="text-grass-11">Kart</span>
          </span>
        </a>

        <ul className="ml-4 hidden items-center gap-1 md:flex">
          {LINKS.map((l) => (
            <li key={l.href}>
              <a
                href={l.href}
                className={`rounded-full px-3.5 py-2 text-sm font-medium transition ${
                  active === l.href ? "bg-sand-3 text-sand-12" : "text-sand-11 hover:text-sand-12"
                }`}
              >
                {l.label}
              </a>
            </li>
          ))}
        </ul>

        <div className="ml-auto flex items-center gap-2 sm:gap-3">
          <Link
            href="/order"
            className="hidden items-center gap-2 rounded-full bg-grass-10 px-5 py-2.5 text-sm font-semibold text-white shadow-[0_6px_16px_-6px_var(--grass-10)] transition hover:bg-grass-11 active:scale-[0.98] sm:inline-flex"
          >
            <Svg d={I.bolt} className="h-4 w-4" /> Order now
          </Link>
          {!ready ? (
            <span className="h-10 w-20" />
          ) : user ? (
            <UserMenu name={user.name} phone={user.phone} email={user.email} onLogout={logout} />
          ) : (
            <button
              onClick={() => onLogin("login")}
              className="flex items-center gap-2 rounded-full border border-sand-6 bg-white px-4 py-2.5 text-sm font-semibold text-sand-12 shadow-card transition hover:border-sand-8"
            >
              <Svg d={I.user} className="h-4 w-4" /> Log in
            </button>
          )}
          <button
            onClick={() => setMenu((m) => !m)}
            aria-label="Menu"
            aria-expanded={menu}
            className="grid h-10 w-10 place-items-center rounded-full text-sand-12 hover:bg-sand-3 md:hidden"
          >
            <Svg d={menu ? I.x : I.menu} className="h-5 w-5" />
          </button>
        </div>
      </nav>

      {menu && (
        <div className="border-t border-sand-4 px-4 pb-5 pt-2 md:hidden">
          <ul className="flex flex-col">
            {LINKS.map((l) => (
              <li key={l.href}>
                <a href={l.href} onClick={() => setMenu(false)} className="block rounded-xl px-3 py-3 font-medium text-sand-12 hover:bg-sand-3">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
          <Link href="/order" className="mt-3 flex items-center justify-center gap-2 rounded-2xl bg-grass-10 py-3.5 font-semibold text-white">
            <Svg d={I.bolt} className="h-4 w-4" /> Order now
          </Link>
          {ready && !user && (
            <button
              onClick={() => {
                setMenu(false);
                onLogin("signup");
              }}
              className="mt-2 w-full rounded-2xl border border-sand-6 py-3.5 font-semibold"
            >
              Create an account
            </button>
          )}
        </div>
      )}
    </header>
  );
}

/* ---------------------------------- hero ------------------------------------ */

function Hero({ onLogin, user, onGoogle }: { onLogin: OpenAuth; user: User | null; onGoogle: (credential: string) => Promise<void> }) {
  return (
    <section id="top" className="hero-glow relative overflow-hidden pb-20 pt-32 sm:pt-36">
      <div className="mx-auto grid max-w-6xl items-center gap-14 px-4 sm:px-6 lg:grid-cols-[1.1fr_1fr]">
        <div className="pop-in">
          <span className="inline-flex items-center gap-2 rounded-full border border-grass-6 bg-white/70 px-3.5 py-1.5 text-sm font-medium text-grass-11">
            <span className="h-2 w-2 rounded-full bg-grass-9" /> Voice-first groceries for elders in India
          </span>
          <h1 className="mt-6 text-[2.6rem] font-bold leading-[1.05] tracking-tight sm:text-6xl">
            Groceries, just by <span className="text-grass-11">saying it.</span>
          </h1>
          <p className="mt-3 text-2xl font-semibold text-sand-11">बस कहो, कार्ट तैयार।</p>
          <p className="mt-5 max-w-xl text-lg leading-relaxed text-sand-11">
            KahoKart lets your parents order atta, dal and everyday essentials by simply talking in Hindi, Hinglish or English. The
            assistant searches, compares prices and builds the cart. They tap one big button to place the order.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/order"
              className="inline-flex items-center gap-2 rounded-2xl bg-grass-10 px-7 py-4 text-lg font-semibold text-white shadow-[0_10px_24px_-10px_var(--grass-10)] transition hover:bg-grass-11 active:scale-[0.98]"
            >
              Start ordering <Svg d={I.arrow} className="h-5 w-5" />
            </Link>
            {!user && (
              <button
                onClick={() => onLogin("signup")}
                className="rounded-2xl border border-sand-6 bg-white px-7 py-4 text-lg font-semibold text-sand-12 shadow-card transition hover:border-sand-8"
              >
                Create free account
              </button>
            )}
          </div>
          {!user && (
            <GoogleButton
              className="mt-6 max-w-[400px]"
              text="continue_with"
              divider={null}
              label="Have a Gmail account? Sign in with one tap, no password needed."
              onCredential={(c) => onGoogle(c).catch((e: Error) => toast.error(e.message))}
            />
          )}
          <ul className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sand-11">
            {["No typing needed", "Never pays on its own", "No audio stored"].map((t) => (
              <li key={t} className="flex items-center gap-2">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-grass-3 text-grass-11">
                  <Svg d={I.check} className="h-3.5 w-3.5" />
                </span>
                {t}
              </li>
            ))}
          </ul>
        </div>
        <div className="pop-in [animation-delay:120ms]">
          <HeroDemo />
        </div>
      </div>
    </section>
  );
}

/* --------------------------------- problem ---------------------------------- */

const PAINS = [
  {
    icon: I.text,
    title: "Tiny text, tiny buttons",
    problem: "Small fonts and crowded screens are hard to read and easy to mis-tap, especially with weaker eyesight or shaky hands.",
    fix: "Large 22px text, big buttons and one question at a time. Nothing to hunt for on the screen.",
  },
  {
    icon: I.lang,
    title: "English-first menus",
    problem: "Search boxes and product names assume you can read and spell in English. Many elders think and speak in Hindi or a local dialect.",
    fix: "Speak naturally in Hindi, Hinglish or English. Awadhi and Bhojpuri phrasing is understood too.",
  },
  {
    icon: I.taps,
    title: "Too many steps",
    problem: "Search, filter, scroll, compare sizes, add to cart, open the cart, enter an address… one mistake and you start over.",
    fix: "Say what you need. The assistant asks short follow-ups and builds the cart for you.",
  },
  {
    icon: I.lock,
    title: "Fear of paying wrong",
    problem: "Hidden charges, surprise pop-ups and payment screens make many elders afraid of being cheated, so they give up.",
    fix: "The assistant can never pay. The person reviews the cart and taps Place Order themselves.",
  },
];

const OLD_STEPS = [
  "Unlock the phone and find the app",
  "Dismiss the offers pop-up",
  "Tap the search box",
  "Type “atta” in English",
  "Scroll through dozens of results",
  "Open a product to check the size",
  "Go back and compare another one",
  "Pick the pack size",
  "Tap Add to cart",
  "Open the cart",
  "Type or confirm the address",
  "Choose a payment method",
];
const NEW_STEPS = ["Say “mujhe 5 kilo atta chahiye”", "Say “pehla wala” to pick an option", "Tap the big Place Order button"];

function Problem() {
  const [open, setOpen] = useState<number | null>(null);
  const [mode, setMode] = useState<"old" | "new">("old");
  const steps = mode === "old" ? OLD_STEPS : NEW_STEPS;

  return (
    <section id="problem" className="py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="reveal mx-auto max-w-2xl text-center">
          <p className="font-semibold uppercase tracking-wider text-red-11">The problem</p>
          <h2 className="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">Grocery apps weren&apos;t built for our parents.</h2>
          <p className="mt-4 text-lg text-sand-11">
            Quick-commerce made ordering fast for the young. For many elders it is still confusing, tiring and a little scary, so they
            wait for someone else to do it.
          </p>
        </div>

        <p className="reveal mt-12 text-center text-sm font-medium text-sand-10">Tap a card to see how KahoKart fixes it</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PAINS.map((p, i) => {
            const on = open === i;
            return (
              <div key={p.title} className="reveal flex" style={{ transitionDelay: `${i * 60}ms` }}>
              <button
                onClick={() => setOpen(on ? null : i)}
                aria-expanded={on}
                className={`group flex w-full flex-col rounded-3xl border p-6 text-left transition-colors duration-300 ${
                  on ? "border-grass-7 bg-grass-2" : "border-sand-5 bg-white shadow-card hover:border-sand-8"
                }`}
              >
                <span
                  className={`grid h-12 w-12 place-items-center rounded-2xl transition-colors ${on ? "bg-grass-10 text-white" : "bg-red-3 text-red-11"}`}
                >
                  <Svg d={on ? I.check : p.icon} />
                </span>
                <h3 className="mt-5 text-lg font-bold">{p.title}</h3>
                <p className={`mt-2 leading-relaxed ${on ? "text-grass-12" : "text-sand-11"}`}>{on ? p.fix : p.problem}</p>
                <span className={`mt-auto inline-flex items-center gap-1.5 pt-5 text-sm font-semibold ${on ? "text-grass-11" : "text-sand-10 group-hover:text-sand-12"}`}>
                  {on ? "← Back to the problem" : "See the fix →"}
                </span>
              </button>
              </div>
            );
          })}
        </div>

        {/* steps comparison */}
        <div className="reveal mt-16 overflow-hidden rounded-3xl border border-sand-5 bg-white shadow-card">
          <div className="grid lg:grid-cols-[1fr_1.2fr]">
            <div className="flex flex-col justify-center gap-6 border-b border-sand-4 bg-sand-1 p-8 lg:border-b-0 lg:border-r sm:p-10">
              <h3 className="text-2xl font-bold tracking-tight sm:text-3xl">Count the steps to order one bag of atta.</h3>
              <div className="flex w-fit rounded-full bg-sand-3 p-1" role="tablist">
                <button
                  role="tab"
                  aria-selected={mode === "old"}
                  onClick={() => setMode("old")}
                  className={`rounded-full px-4 py-2 text-sm font-semibold transition ${mode === "old" ? "bg-white text-red-11 shadow-card" : "text-sand-11"}`}
                >
                  A typical app
                </button>
                <button
                  role="tab"
                  aria-selected={mode === "new"}
                  onClick={() => setMode("new")}
                  className={`rounded-full px-4 py-2 text-sm font-semibold transition ${mode === "new" ? "bg-white text-grass-11 shadow-card" : "text-sand-11"}`}
                >
                  KahoKart
                </button>
              </div>
              <div className="flex items-end gap-3">
                <span key={mode} className={`pop-in text-7xl font-bold tabular-nums tracking-tight ${mode === "old" ? "text-red-11" : "text-grass-11"}`}>
                  {steps.length}
                </span>
                <span className="pb-3 text-lg text-sand-11">{mode === "old" ? "steps, most of them reading and typing" : "steps, two of them just talking"}</span>
              </div>
            </div>
            <ol key={mode} className="grid content-start gap-2 p-6 sm:grid-cols-2 sm:p-8">
              {steps.map((s, i) => (
                <li
                  key={s}
                  style={{ animationDelay: `${i * 45}ms` }}
                  className={`pop-in flex items-start gap-3 rounded-xl p-3 ${mode === "old" ? "bg-sand-2" : "bg-grass-2 sm:col-span-2"}`}
                >
                  <span
                    className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-sm font-bold ${
                      mode === "old" ? "bg-white text-sand-11" : "bg-grass-10 text-white"
                    }`}
                  >
                    {i + 1}
                  </span>
                  <span className={mode === "old" ? "text-sand-11" : "text-lg font-medium text-grass-12"}>{s}</span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </section>
  );
}

/* --------------------------------- solution --------------------------------- */

const FEATURES = [
  { icon: I.mic, title: "Just talk", body: "Use the big mic button or Wispr Flow dictation. Typing works too, if preferred." },
  { icon: I.lang, title: "Your language", body: "Replies in Hindi, Hinglish or English, with subtitles in the language you choose." },
  { icon: I.scale, title: "Compares for you", body: "Shows price, size, delivery time and rating side by side, and reads the best options aloud." },
  { icon: I.hand, title: "You stay in control", body: "Nothing is ordered until the person taps Place Order. The assistant can never pay." },
  { icon: I.eye, title: "Easy to see", body: "Large text, high contrast and big targets, designed for older eyes and hands." },
  { icon: I.shield, title: "Private by design", body: "No audio, transcripts or subtitles are stored. Only the cart and a consented address." },
];

function Solution() {
  return (
    <section id="solution" className="bg-white py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="reveal mx-auto max-w-2xl text-center">
          <p className="font-semibold uppercase tracking-wider text-grass-11">The solution</p>
          <h2 className="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">A shopping helper you can simply talk to.</h2>
          <p className="mt-4 text-lg text-sand-11">
            KahoKart turns a normal conversation into a ready-to-order cart, without menus, search boxes or small print.
          </p>
        </div>
        <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, i) => (
            <div
              key={f.title}
              style={{ transitionDelay: `${(i % 3) * 70}ms` }}
              className="reveal group rounded-3xl border border-sand-5 bg-sand-1 p-7 transition hover:-translate-y-1 hover:border-grass-7 hover:bg-white hover:shadow-xl"
            >
              <span className="grid h-12 w-12 place-items-center rounded-2xl bg-grass-3 text-grass-11 transition group-hover:bg-grass-10 group-hover:text-white">
                <Svg d={f.icon} />
              </span>
              <h3 className="mt-5 text-xl font-bold">{f.title}</h3>
              <p className="mt-2 leading-relaxed text-sand-11">{f.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ------------------------------- how it works -------------------------------- */

const HOW = [
  {
    icon: I.mic,
    title: "Say what you need",
    body: "“Mujhe 5 kilo atta chahiye.” Quantity, product and even “dono” or “compare karo” are understood.",
    panel: { user: "Mujhe 5 kilo atta chahiye", bot: "Theek hai, 5 kilo atta. Aapka address kya hai?" },
  },
  {
    icon: I.pin,
    title: "Confirm the address",
    body: "Say it, or tap “My location”. It can be saved, only if you agree.",
    panel: { user: "Sector 18, Noida", bot: "Aapka address hai: Sector 18, Noida. Sahi hai?" },
  },
  {
    icon: I.scale,
    title: "Pick an option",
    body: "The assistant reads out the best options with price and delivery time. Say which one, or tap it.",
    panel: { user: "Pehla wala, ek pack", bot: "Chakki Atta, 5 kilo, ₹210, 15 minute mein. Add kar doon?" },
  },
  {
    icon: I.cart,
    title: "Tap Place Order",
    body: "Review the cart in big text. The order is placed only when you tap the button yourself.",
    panel: { user: "Haan, bas itna hi", bot: "Kul ₹210. Neeche ‘Order Place Karein’ button dabaiye." },
  },
];

function HowItWorks() {
  const [step, setStep] = useState(0);
  const [picked, setPicked] = useState(false); // the person chose a step: stop auto-advancing
  const [inView, setInView] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const auto = inView && !picked;

  useEffect(() => {
    if (!auto) return;
    const t = setInterval(() => setStep((s) => (s + 1) % HOW.length), 4500);
    return () => clearInterval(t);
  }, [auto]);

  // only auto-advance while the section is on screen (and never with reduced motion)
  useEffect(() => {
    const el = box.current;
    if (!el || !("IntersectionObserver" in window)) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const io = new IntersectionObserver(([e]) => setInView(e.isIntersecting), { threshold: 0.3 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  const setAuto = (v: boolean) => setPicked(!v);

  const s = HOW[step];
  return (
    <section id="how" className="py-24">
      <div ref={box} className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="reveal mx-auto max-w-2xl text-center">
          <p className="font-semibold uppercase tracking-wider text-grass-11">How it works</p>
          <h2 className="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">Four steps. All of them easy.</h2>
        </div>

        <div className="reveal mt-14 grid items-center gap-10 lg:grid-cols-2">
          <ol className="flex flex-col gap-3">
            {HOW.map((h, i) => {
              const on = i === step;
              return (
                <li key={h.title}>
                  <button
                    onClick={() => {
                      setStep(i);
                      setAuto(false);
                    }}
                    aria-current={on ? "step" : undefined}
                    className={`relative w-full overflow-hidden rounded-2xl border p-5 text-left transition ${
                      on ? "border-grass-7 bg-white shadow-xl" : "border-transparent hover:bg-white/60"
                    }`}
                  >
                    <div className="flex gap-4">
                      <span
                        className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl text-lg font-bold transition ${
                          on ? "bg-grass-10 text-white" : "bg-sand-3 text-sand-11"
                        }`}
                      >
                        {i + 1}
                      </span>
                      <div>
                        <h3 className={`text-lg font-bold ${on ? "text-sand-12" : "text-sand-11"}`}>{h.title}</h3>
                        <p className={`overflow-hidden text-sand-11 transition-all duration-300 ${on ? "mt-1 max-h-40 opacity-100" : "max-h-0 opacity-0"}`}>{h.body}</p>
                      </div>
                    </div>
                    {on && auto && <span key={step} className="absolute bottom-0 left-0 h-1 animate-[grow_4.5s_linear] bg-grass-9" />}
                  </button>
                </li>
              );
            })}
          </ol>

          <div className="relative rounded-[2rem] border border-sand-5 bg-gradient-to-br from-grass-2 to-white p-6 shadow-card sm:p-10">
            <div className="flex items-center gap-3">
              <span className="grid h-12 w-12 place-items-center rounded-2xl bg-grass-10 text-white">
                <Svg d={s.icon} />
              </span>
              <div>
                <div className="text-sm font-medium text-sand-10">
                  Step {step + 1} of {HOW.length}
                </div>
                <div className="text-xl font-bold">{s.title}</div>
              </div>
            </div>
            <div key={step} className="mt-8 flex flex-col gap-3">
              <div className="pop-in max-w-[85%] self-end rounded-2xl rounded-br-md bg-grass-10 px-4 py-3 text-white">“{s.panel.user}”</div>
              <div className="pop-in max-w-[90%] self-start rounded-2xl rounded-bl-md border border-sand-4 bg-white px-4 py-3 shadow-sm [animation-delay:250ms]">
                {s.panel.bot}
              </div>
            </div>
            <div className="mt-8 flex gap-1.5">
              {HOW.map((_, i) => (
                <span key={i} className={`h-1.5 flex-1 rounded-full transition-colors duration-300 ${i <= step ? "bg-grass-9" : "bg-sand-5"}`} />
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ----------------------------------- FAQ ------------------------------------ */

const FAQS = [
  {
    q: "Does KahoKart take payment or my UPI PIN?",
    a: "No. The assistant can never pay. No UPI PIN, card or bank details are asked for or stored. Each order is handed off to the store's own app or site, where you pay.",
  },
  {
    q: "Which languages can I speak in?",
    a: "Hindi, Hinglish and English. Common Awadhi and Bhojpuri phrasing is understood too. You can pick more than one language; the first one is used for replies.",
  },
  {
    q: "Do I need an account?",
    a: "No, you can start ordering right away. With a free account your cart and language follow you, even on another phone or computer.",
  },
  {
    q: "Is my voice recorded?",
    a: "No audio, transcripts or subtitles are stored. Only the cart, your language choice and an address you agreed to save.",
  },
  {
    q: "What do I need to use it?",
    a: "Chrome or Edge with a microphone, or the Wispr Flow desktop app for dictation. You can also type into the box if you prefer.",
  },
];

function Faq() {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <section id="faq" className="bg-white py-24">
      <div className="mx-auto grid max-w-6xl gap-12 px-4 sm:px-6 lg:grid-cols-[1fr_1.6fr]">
        <div className="reveal">
          <p className="font-semibold uppercase tracking-wider text-grass-11">FAQ</p>
          <h2 className="mt-3 text-4xl font-bold tracking-tight">Questions families ask.</h2>
          <p className="mt-4 text-lg text-sand-11">Setting this up for a parent or grandparent? Here is what people usually want to know first.</p>
        </div>
        <div className="reveal flex flex-col gap-3">
          {FAQS.map((f, i) => {
            const on = open === i;
            return (
              <div key={f.q} className={`rounded-2xl border transition ${on ? "border-grass-7 bg-grass-2" : "border-sand-5 bg-sand-1"}`}>
                <button
                  onClick={() => setOpen(on ? null : i)}
                  aria-expanded={on}
                  className="flex w-full items-center justify-between gap-4 px-6 py-5 text-left text-lg font-semibold"
                >
                  {f.q}
                  <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full bg-white transition-transform duration-300 ${on ? "rotate-45 text-grass-11" : ""}`}>
                    <Svg d={I.plus} className="h-4 w-4" />
                  </span>
                </button>
                <div className={`grid transition-all duration-300 ${on ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"}`}>
                  <p className="overflow-hidden px-6 text-sand-11">
                    <span className="block pb-5">{f.a}</span>
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

/* ----------------------------------- CTA ------------------------------------ */

function Cta({ onLogin, user }: { onLogin: OpenAuth; user: User | null }) {
  return (
    <section className="px-4 py-24 sm:px-6">
      <div className="reveal relative mx-auto max-w-6xl overflow-hidden rounded-[2.5rem] bg-grass-11 px-6 py-16 text-center text-white sm:px-12">
        <div className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-white/10" aria-hidden />
        <div className="absolute -bottom-32 -left-20 h-80 w-80 rounded-full bg-white/5" aria-hidden />
        <h2 className="relative text-4xl font-bold tracking-tight sm:text-5xl">Ready to try it?</h2>
        <p className="relative mx-auto mt-4 max-w-xl text-lg text-white/85">
          Pick a language, press the mic and say what you need. It takes less than a minute.
        </p>
        <div className="relative mt-8 flex flex-wrap justify-center gap-3">
          <Link href="/order" className="inline-flex items-center gap-2 rounded-2xl bg-white px-7 py-4 text-lg font-semibold text-grass-12 transition hover:bg-grass-2 active:scale-[0.98]">
            Order now <Svg d={I.arrow} className="h-5 w-5" />
          </Link>
          {!user && (
            <button onClick={() => onLogin("signup")} className="rounded-2xl border border-white/40 px-7 py-4 text-lg font-semibold text-white transition hover:bg-white/10">
              Create free account
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="border-t border-sand-4 py-10">
      <div className="mx-auto flex max-w-6xl items-center justify-center gap-2.5 px-4 text-sm text-sand-10 sm:px-6">
        <Mark className="h-8 w-8 !text-base" />
        <span className="font-semibold text-sand-12">KahoKart</span>
        <span>· Everyday access for all</span>
      </div>
    </footer>
  );
}

/* ----------------------------------- page ----------------------------------- */

export default function Landing() {
  const { user, ready, login, signup, googleLogin, logout } = useAuth();
  const router = useRouter();
  const [auth, setAuth] = useState<{ open: boolean; mode: "login" | "signup" }>({ open: false, mode: "login" });
  // set when someone tried to order while logged out: once they log in, take them straight to /order
  const [toOrder, setToOrder] = useState(false);
  const openAuth = useCallback((mode: "login" | "signup") => setAuth({ open: true, mode }), []);
  const close = useCallback(() => setAuth((a) => ({ ...a, open: false })), []);
  const onGoogle = useCallback(
    async (credential: string) => {
      const u = await googleLogin(credential);
      toast.success(`Welcome, ${u.name}!`);
      close();
    },
    [googleLogin, close]
  );
  useReveal();

  // ordering needs an account: any "/order" link opens the login popup instead while logged out
  useEffect(() => {
    if (!ready || user) return;
    const onClick = (e: MouseEvent) => {
      const a = (e.target as HTMLElement).closest?.("a[href='/order']");
      if (!a) return;
      e.preventDefault();
      setToOrder(true);
      openAuth("login");
      toast("Please log in to start ordering.");
    };
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, [ready, user, openAuth]);

  // sent here by the order page because nobody was logged in
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("login") === "order") {
      setToOrder(true);
      openAuth("login");
      window.history.replaceState(null, "", "/");
    }
  }, [openAuth]);

  useEffect(() => {
    if (user && toOrder) {
      setToOrder(false);
      router.push("/order");
    }
  }, [user, toOrder, router]);

  return (
    <div className="landing min-h-screen bg-sand-2 text-sand-12">
      <a href="#problem" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2">
        Skip to content
      </a>
      <Nav onLogin={openAuth} user={user} ready={ready} logout={logout} />
      <main>
        <Hero onLogin={openAuth} user={user} onGoogle={onGoogle} />
        <Problem />
        <Solution />
        <HowItWorks />
        <Faq />
        <Cta onLogin={openAuth} user={user} />
      </main>
      <Footer />
      <AuthModal open={auth.open} initialMode={auth.mode} onClose={close} login={login} signup={signup} onGoogle={onGoogle} />
    </div>
  );
}
