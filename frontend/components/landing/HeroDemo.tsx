"use client";

import { useEffect, useRef, useState } from "react";
import { ProductArt } from "@/components/art";

type DemoLang = "hinglish" | "hi" | "en";
type Step =
  | { who: "user"; text: string }
  | { who: "bot"; text: string; cards?: boolean; order?: boolean };

const SCRIPTS: Record<DemoLang, Step[]> = {
  hinglish: [
    { who: "user", text: "Mujhe 5 kilo atta chahiye" },
    { who: "bot", text: "Ye do achhe option hain. Kaunsa chahiye?", cards: true },
    { who: "user", text: "Pehla wala, ek pack" },
    { who: "bot", text: "Add ho gaya. Aur kuch chahiye?" },
    { who: "user", text: "Bas itna hi" },
    { who: "bot", text: "Kul ₹210, 15 minute mein. Neeche button dabaiye.", order: true },
  ],
  hi: [
    { who: "user", text: "मुझे पाँच किलो आटा चाहिए" },
    { who: "bot", text: "ये दो अच्छे विकल्प हैं। कौन सा चाहिए?", cards: true },
    { who: "user", text: "पहला वाला, एक पैकेट" },
    { who: "bot", text: "जोड़ दिया। और कुछ चाहिए?" },
    { who: "user", text: "बस इतना ही" },
    { who: "bot", text: "कुल ₹210, 15 मिनट में। नीचे बटन दबाइए।", order: true },
  ],
  en: [
    { who: "user", text: "I need 5 kilos of atta" },
    { who: "bot", text: "Here are two good options. Which one?", cards: true },
    { who: "user", text: "The first one, one pack" },
    { who: "bot", text: "Added. Anything else?" },
    { who: "user", text: "That's all" },
    { who: "bot", text: "Total ₹210, in 15 minutes. Tap the button below.", order: true },
  ],
};

const CARDS = [
  { id: "atta-chakki", name: "Chakki Atta", size: "5 kg", price: 210, rating: 4.5 },
  { id: "atta-multi", name: "Multigrain Atta", size: "5 kg", price: 245, rating: 4.4 },
];

const LANGS: { id: DemoLang; label: string }[] = [
  { id: "hinglish", label: "Hinglish" },
  { id: "hi", label: "हिंदी" },
  { id: "en", label: "English" },
];

export function HeroDemo() {
  const [lang, setLang] = useState<DemoLang>("hinglish");
  const [shown, setShown] = useState(0);
  const [typing, setTyping] = useState(false);
  const [playing, setPlaying] = useState(true);
  const scroller = useRef<HTMLDivElement>(null);
  const script = SCRIPTS[lang];

  // reduced motion: show the whole conversation at once
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setPlaying(false);
      setShown(SCRIPTS.hinglish.length);
    }
  }, []);

  useEffect(() => {
    if (!playing) return;
    if (shown >= script.length) {
      const t = setTimeout(() => setShown(0), 3800);
      return () => clearTimeout(t);
    }
    const next = script[shown];
    const think = next.who === "bot" ? 900 : 0;
    setTyping(next.who === "bot");
    const t = setTimeout(() => {
      setTyping(false);
      setShown((n) => n + 1);
    }, think + (shown === 0 ? 700 : 1300));
    return () => clearTimeout(t);
  }, [shown, playing, script]);

  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [shown, typing]);

  function pickLang(l: DemoLang) {
    setLang(l);
    setShown(0);
    setPlaying(true);
  }

  return (
    <div className="relative mx-auto w-full max-w-[22rem]">
      <div className="absolute -inset-6 -z-10 rounded-[3rem] bg-grass-5/40 blur-3xl" aria-hidden />
      <div className="rounded-[2.6rem] border border-sand-6 bg-sand-12 p-2.5 shadow-2xl">
        <div className="overflow-hidden rounded-[2.1rem] bg-sand-2">
          {/* phone header */}
          <div className="flex items-center justify-between border-b border-sand-4 bg-white px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-xl bg-grass-10 text-base font-bold text-white">क</span>
              <div className="leading-tight">
                <div className="text-sm font-semibold">KahoKart</div>
                <div className="text-xs text-grass-11">● {typing ? "thinking…" : "listening"}</div>
              </div>
            </div>
            <span className="rounded-full bg-sand-3 px-2.5 py-1 text-xs font-medium text-sand-11">15 min</span>
          </div>

          {/* conversation */}
          <div ref={scroller} className="flex h-[25rem] flex-col gap-2.5 overflow-y-auto px-3.5 py-4" aria-live="polite">
            {script.slice(0, shown).map((m, i) =>
              m.who === "user" ? (
                <div key={`${lang}-${i}`} className="pop-in max-w-[80%] self-end rounded-2xl rounded-br-md bg-grass-10 px-3.5 py-2 text-sm text-white">
                  {m.text}
                </div>
              ) : (
                <div key={`${lang}-${i}`} className="pop-in flex max-w-[90%] flex-col gap-2 self-start">
                  <div className="rounded-2xl rounded-bl-md border border-sand-4 bg-white px-3.5 py-2 text-sm shadow-sm">{m.text}</div>
                  {m.cards && (
                    <div className="grid grid-cols-2 gap-2">
                      {CARDS.map((c, k) => (
                        <div key={c.id} className={`rounded-xl border bg-white p-2 shadow-sm ${k === 0 && shown > i + 1 ? "border-grass-9 ring-1 ring-grass-9" : "border-sand-4"}`}>
                          <div className="grid h-14 place-items-center rounded-lg bg-sand-2">
                            <ProductArt id={c.id} className="h-11 w-11" />
                          </div>
                          <div className="mt-1.5 text-sm font-bold">₹{c.price}</div>
                          <div className="text-xs font-medium leading-tight">{c.name}</div>
                          <div className="text-xs text-sand-11">
                            {c.size} · <span className="text-amber-11">★ {c.rating}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  {m.order && (
                    <div className="rounded-xl bg-grass-10 px-3 py-2.5 text-center text-sm font-semibold text-white shadow-[0_6px_16px_-6px_var(--grass-10)]">
                      ✓ Place order · ₹210
                    </div>
                  )}
                </div>
              )
            )}
            {typing && (
              <div className="self-start rounded-2xl rounded-bl-md border border-sand-4 bg-white px-3.5 py-2.5 text-sand-9">
                <span className="typing" aria-label="typing">
                  <i />
                  <i />
                  <i />
                </span>
              </div>
            )}
          </div>

          {/* mic bar */}
          <div className="flex items-center gap-2 border-t border-sand-4 bg-white px-3.5 py-3">
            <span className="relative grid h-10 w-10 shrink-0 place-items-center rounded-full bg-sand-12 text-white">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <rect x="9" y="3" width="6" height="11" rx="3" />
                <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
              </svg>
              {playing && <span className="absolute inset-0 animate-ping rounded-full bg-grass-9/30" />}
            </span>
            <span className="flex-1 truncate rounded-full bg-sand-2 px-3 py-2 text-xs text-sand-10">Bas boliye…</span>
          </div>
        </div>
      </div>

      {/* controls */}
      <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
        <div className="flex rounded-full border border-sand-5 bg-white p-1 shadow-card" role="group" aria-label="Demo language">
          {LANGS.map((l) => (
            <button
              key={l.id}
              onClick={() => pickLang(l.id)}
              aria-pressed={lang === l.id}
              className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition ${lang === l.id ? "bg-grass-10 text-white" : "text-sand-11 hover:text-sand-12"}`}
            >
              {l.label}
            </button>
          ))}
        </div>
        <button
          onClick={() => {
            if (shown >= script.length) setShown(0);
            setPlaying((p) => !p);
          }}
          aria-label={playing ? "Pause demo" : "Play demo"}
          className="grid h-10 w-10 place-items-center rounded-full border border-sand-5 bg-white text-sand-12 shadow-card transition hover:border-sand-8"
        >
          {playing ? (
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></svg>
          ) : (
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor"><path d="M7 5l12 7-12 7z" /></svg>
          )}
        </button>
      </div>
    </div>
  );
}
