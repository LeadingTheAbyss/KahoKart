"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { cancelOrder, checkout, getHealth, getOrders, reorder, type CheckoutResult, type PastOrder, getSession, setLanguages, turn, type CartLine, type Lang, type OrderGroup, type TurnBody, type Ui } from "@/lib/api";
import { makeT } from "@/lib/labels";
import { accountDeviceId, useAuth } from "@/lib/auth";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { BargeIn, SpeechService, TtsService, sttLocale, ttsLocale } from "@/lib/speech";
import { toast } from "sonner";
import { Icon } from "@/components/icons";
import { Mark, ProductArt, ProviderLogo, Wave } from "@/components/art";

type Screen = "onboarding" | "main" | "cart" | "pay" | "checkout" | "orders";
type Status = "idle" | "thinking" | "speaking";
type Msg = { who: "bot" | "user"; text: string };

const WISPR_IDLE_MS = 1200; // Wispr types the whole phrase at once; submit once the box stops changing
const SILENCE_MS = 10000;

function deviceId(): string {
  const account = accountDeviceId(); // logged in: the cart and language follow the account
  if (account) return account;
  try {
    let id = localStorage.getItem("bolo-device");
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem("bolo-device", id);
    }
    return id;
  } catch {
    return "anon-" + Math.random().toString(36).slice(2);
  }
}

function LineThumb({ l, size, art }: { l: CartLine; size: string; art: string }) {
  const [bad, setBad] = useState(false);
  return (
    <span className={`grid ${size} shrink-0 place-items-center overflow-hidden rounded-xl bg-sand-3`}>
      {l.image && !bad ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={l.image} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-contain" onError={() => setBad(true)} />
      ) : (
        <ProductArt id={l.id} className={art} />
      )}
    </span>
  );
}

function micErrorText(code: string): string {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Mic blocked. Click the lock icon next to the address, allow Microphone, then reload.";
    case "network":
      return "This browser's speech service is unreachable (Brave blocks it). Use Chrome, or dictate with Wispr Flow into the text box.";
    case "audio-capture":
      return "No microphone found. Plug one in or pick it in your system sound settings.";
    case "unsupported":
      return "This browser has no voice input. Use Chrome, or dictate with Wispr Flow into the text box.";
    default:
      return `Mic problem (${code}). You can still dictate with Wispr Flow or type in the box.`;
  }
}

function Brand({ onHome }: { onHome: (e: React.MouseEvent) => void }) {
  return (
    <Link href="/" onClick={onHome} className="flex items-center gap-3 rounded-2xl" aria-label="KahoKart home">
      <Mark />
      <span className="display hidden text-2xl font-bold leading-none tracking-tight min-[520px]:inline">
        Kaho<span className="text-grass-11">Kart</span>
      </span>
    </Link>
  );
}

function stepOf(state: string): number {
  if (["open", "ask_qty", "done"].includes(state)) return 1;
  if (["ask_addr", "confirm_addr", "ask_save"].includes(state)) return 2;
  if (["ask_product", "ask_pack", "confirm_add", "confirm_change", "confirm_remove"].includes(state)) return 3;
  return 4;
}

/** Ordering needs an account: logged-out visitors are sent to the landing page's login popup. */
export default function Page() {
  const { user, ready } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (ready && !user) router.replace("/?login=order");
  }, [ready, user, router]);
  if (!ready || !user) {
    return (
      <div className="grid min-h-screen place-items-center bg-sand-2">
        <span className="h-8 w-8 animate-spin rounded-full border-[3px] border-sand-6 border-t-grass-10" aria-label="Loading" />
      </div>
    );
  }
  return <OrderApp key={user.deviceId} />;
}

function OrderApp() {
  const router = useRouter();
  const [screen, setScreen] = useState<Screen>("onboarding");
  const [selected, setSelected] = useState<Lang[]>([]);
  const [lang, setLang] = useState<Lang>("hinglish");
  const [ui, setUi] = useState<Ui | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [demo, setDemo] = useState(false);
  const [badImg, setBadImg] = useState<Record<string, boolean>>({});
  const [llmOff, setLlmOff] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [paused, setPaused] = useState(false);
  const [netError, setNetError] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [method, setMethod] = useState("upi");
  const [pastOrders, setPastOrders] = useState<PastOrder[] | null>(null);
  const [reordering, setReordering] = useState<number | null>(null);
  const started = useRef(false); // the language was picked and the conversation began
  const [receipt, setReceipt] = useState<{ cart: Ui["cart"]; groups: OrderGroup[]; address: string | null } | null>(null);

  const tts = useRef<TtsService>();
  const stt = useRef<SpeechService>();
  const barge = useRef<BargeIn>();
  const dev = useRef("");
  const boxRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const idleTimer = useRef<ReturnType<typeof setTimeout>>();
  const silenceTimer = useRef<ReturnType<typeof setTimeout>>();
  const silenceStage = useRef(0);
  const micMode = useRef(false);
  const startMicRef = useRef<((auto?: boolean) => void) | null>(null);
  const pausedRef = useRef(false);
  const left = useRef(false); // the order screen was left: never speak, listen or nudge again
  const lastBody = useRef<TurnBody | null>(null);
  const live = useRef({ lang, ui, status, screen });
  live.current = { lang, ui, status, screen };

  const { t, say } = makeT(lang);
  const push = (m: Msg) => setMsgs((cur) => [...cur.slice(-11), m]); // in memory only, never stored

  useEffect(() => {
    tts.current = new TtsService();
    stt.current = new SpeechService();
    barge.current = new BargeIn();
    dev.current = deviceId();
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.getVoices();
    getHealth()
      .then((h) => setLlmOff(!h.llm))
      .catch(() => setDemo(true));
    getSession(dev.current)
      .then((s) => {
        if (s.languages.length) setSelected(s.languages);
      })
      .catch(() => setDemo(true));
  }, []);

  // leaving the order screen (logo, back button, any link): stop every timer, the voice and the mic
  useEffect(() => {
    const idle = idleTimer;
    const silence = silenceTimer;
    return () => {
      left.current = true;
      clearTimeout(silence.current);
      clearTimeout(idle.current);
      barge.current?.unwatch();
      stt.current?.stop();
      tts.current?.stop();
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [msgs, status]);

  const clearSilence = () => silenceTimer.current && clearTimeout(silenceTimer.current);

  // ---- silence: 10s -> "Main yahin hoon"; 10s more -> Yes/No buttons ----
  const startSilence = useCallback(() => {
    clearSilence();
    if (left.current || pausedRef.current || silenceStage.current >= 2) return;
    silenceTimer.current = setTimeout(() => {
      silenceStage.current += 1;
      void sendTurn({ event: silenceStage.current === 1 ? "silence1" : "silence2" });
    }, SILENCE_MS);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const afterSpeak = useCallback(() => {
    setStatus("idle");
    const u = live.current.ui;
    if (left.current || !u || !u.listen || pausedRef.current) return;
    boxRef.current?.focus();
    if (micMode.current && stt.current?.available) startMic(true); // listen automatically after the AI has spoken
    startSilence();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startSilence]);

  const speak = useCallback(async (speech: string) => {
    if (left.current) return;
    stt.current?.stop(); // never listen while speaking
    setMicActive(false);
    setStatus("speaking");
    // barge-in: if the person starts talking, stop the assistant and listen right away
    if (micMode.current) {
      barge.current?.watch(() => {
        tts.current?.stop();
        if (micMode.current && !pausedRef.current) startMicRef.current?.(true);
      });
    }
    await tts.current?.speak(speech, ttsLocale(live.current.lang), live.current.lang);
    barge.current?.unwatch();
  }, []);

  async function sendTurn(body: TurnBody, shown?: string) {
    clearSilence();
    if (left.current) return;
    lastBody.current = body;
    if (shown) push({ who: "user", text: shown });
    setStatus("thinking");
    try {
      const res = await turn(dev.current, body);
      setNetError(false);
      setUi(res.ui);
      live.current.ui = res.ui;
      if (res.reply) {
        push({ who: "bot", text: res.reply.display });
        await speak(res.reply.speech);
      }
      afterSpeak();
    } catch {
      setNetError(true);
      setDemo(true);
      const msg = makeT(live.current.lang);
      push({ who: "bot", text: msg.t("cartSafe") });
      await speak(msg.say("cartSafe"));
      setStatus("idle");
    }
  }

  function submit(raw: string, confidence: number | null = null) {
    const v = raw.trim();
    if (!v) return;
    pausedRef.current = false;
    setPaused(false);
    silenceStage.current = 0;
    setText("");
    void sendTurn({ text: v, confidence }, v);
  }

  // ---- Wispr Flow path: dictation lands in the focused box ----
  function onBoxChange(v: string) {
    if (live.current.status === "speaking") {
      setText(""); // never listen while the assistant is talking
      return;
    }
    clearSilence();
    pausedRef.current = false;
    setPaused(false);
    silenceStage.current = 0;
    setText(v);
    if (idleTimer.current) clearTimeout(idleTimer.current);
    idleTimer.current = setTimeout(() => submit(v), WISPR_IDLE_MS);
  }

  // ---- Browser mic (Web Speech) fallback ----
  function startMic(auto = false) {
    const s = stt.current;
    if (!s || left.current) return;
    if (auto && s.active) return; // already listening (e.g. started by barge-in)
    if (!s.available) {
      setDemo(true);
      return;
    }
    tts.current?.stop();
    setMicActive(true);
    s.start(sttLocale(live.current.lang), {
      onResult: (txt, conf) => {
        setMicActive(false);
        submit(txt, conf);
      },
      onEnd: () => {
        setMicActive(false);
        if (!auto) toast("Sunai nahi diya. Mic dabake phir boliye.", { id: "mic" }); // auto-listen stays quiet; the silence timers prompt instead
      },
      onError: (code) => {
        setMicActive(false);
        toast.error(micErrorText(code), { id: "mic", duration: 9000 });
        if (code === "not-allowed" || code === "service-not-allowed" || code === "unsupported" || code === "network") {
          micMode.current = false;
          setDemo(true); // browser voice unavailable: Wispr Flow dictation and typing still work
        }
      },
    });
  }

  startMicRef.current = startMic;

  function onMicButton() {
    if (stt.current?.active) {
      stt.current.stop();
      setMicActive(false);
      return;
    }
    pausedRef.current = false;
    setPaused(false);
    micMode.current = true;
    clearSilence();
    startMic();
  }

  function onStop() {
    pausedRef.current = true;
    setPaused(true);
    micMode.current = false;
    barge.current?.unwatch();
    stt.current?.stop();
    tts.current?.stop();
    clearSilence();
    setMicActive(false);
    setStatus("idle");
  }

  // ---- onboarding ----
  function toggleLang(l: Lang) {
    setSelected((cur) => (cur.includes(l) ? cur.filter((x) => x !== l) : [...cur, l]));
  }

  async function begin() {
    if (!selected.length) return;
    tts.current?.unlock();
    void barge.current?.open(); // enables speaking over the assistant (needs the same mic permission)
    micMode.current = true; // auto-listen after each spoken prompt (turned off if the mic is denied or Stop is pressed)
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        // Never let a pending permission prompt block the app: Wispr Flow does not need the browser mic.
        const ask = navigator.mediaDevices.getUserMedia({ audio: true }).then((st) => {
          st.getTracks().forEach((tr) => tr.stop());
        });
        await Promise.race([ask, new Promise<void>((res) => setTimeout(res, 2500))]);
      }
    } catch {
      micMode.current = false;
      setDemo(true); // mic denied: typing + big buttons still work
    }
    setLang(selected[0]);
    live.current.lang = selected[0];
    try {
      await setLanguages(dev.current, selected);
    } catch {
      setDemo(true);
    }
    pausedRef.current = false;
    silenceStage.current = 0;
    setMsgs([]);
    started.current = true;
    setScreen("main");
    void sendTurn({ event: "start" });
  }

  function changeLanguage() {
    onStop();
    pausedRef.current = false;
    setPaused(false);
    setScreen("onboarding");
  }

  // ---- actions ----
  function getLocation() {
    if (!navigator.geolocation) return void sendTurn({ event: "location_denied" });
    navigator.geolocation.getCurrentPosition(
      (p) => void sendTurn({ event: "location", lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy }),
      () => void sendTurn({ event: "location_denied" }),
      { timeout: 8000, enableHighAccuracy: true }
    );
  }

  function openPayment() {
    stt.current?.stop();
    tts.current?.stop();
    clearSilence();
    setScreen("pay");
    window.scrollTo({ top: 0 });
  }

  async function placeOrder() {
    if (placing) return;
    setPlacing(true);
    stt.current?.stop();
    clearSilence();
    try {
      await new Promise((res) => setTimeout(res, 1100)); // demo "processing" moment
      await showReceipt(await checkout(dev.current));
    } catch {
      toast.error("Order place nahi ho paya. Dobara dabaiye. / Could not place the order, please try again.");
    } finally {
      setPlacing(false);
    }
  }

  async function showReceipt(r: CheckoutResult) {
    setUi(r.ui);
    live.current.ui = r.ui;
    setReceipt({ cart: r.summary, groups: r.groups, address: r.address });
    setScreen("checkout");
    window.scrollTo({ top: 0 });
    if (r.reply) {
      push({ who: "bot", text: r.reply.display });
      await speak(r.reply.speech);
    }
    setStatus("idle");
  }

  async function openOrders() {
    stt.current?.stop();
    tts.current?.stop();
    clearSilence();
    setScreen("orders");
    window.scrollTo({ top: 0 });
    try {
      setPastOrders((await getOrders(dev.current)).orders);
    } catch {
      setPastOrders([]);
      toast.error("Order list nahi aa payi. / Could not load your orders.");
    }
  }

  async function orderAgain(id: number) {
    if (reordering !== null) return;
    setReordering(id);
    try {
      await showReceipt(await reorder(dev.current, id));
    } catch {
      toast.error("Dobara order nahi ho paya. / Could not place this order again.");
    } finally {
      setReordering(null);
    }
  }

  // pressing the logo leaves for the home page: the order in progress is cancelled (cart emptied)
  async function goHome(e: React.MouseEvent) {
    e.preventDefault();
    left.current = true; // silence everything now, not only once the page has changed
    pausedRef.current = true;
    barge.current?.unwatch();
    stt.current?.stop();
    tts.current?.stop();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    clearSilence();
    clearTimeout(idleTimer.current);
    try {
      const r = await Promise.race([
        cancelOrder(dev.current),
        new Promise<{ cancelled: boolean }>((_, rej) => setTimeout(() => rej(new Error("timeout")), 3000)),
      ]);
      if (r.cancelled) toast("Order cancel ho gaya. / Your order was cancelled.");
    } catch {
      /* server unreachable: still go home */
    }
    router.push("/");
  }

  function newOrder() {
    setReceipt(null);
    setMsgs([]);
    if (!started.current) return setScreen("onboarding"); // reordered straight from the start screen
    setScreen("main");
    void sendTurn({ event: "start" });
  }

  const state = ui?.state ?? "open";
  const indicator = paused ? "paused" : status === "idle" ? "listening" : status;
  const cartCount = ui?.cart.lines.reduce((n, l) => n + l.packs, 0) ?? 0;
  const cartTotal = ui?.cart.total ?? 0;

  // ================= onboarding =================
  if (screen === "onboarding") {
    return (
      <main className="mx-auto flex min-h-screen max-w-xl flex-col justify-center gap-7 px-5 py-10">
        <div className="rise flex flex-col gap-4">
          <Brand onHome={goHome} />
          <h1 className="mt-4 text-3xl font-bold leading-[1.15]">{t("chooseLang")}</h1>
          <p className="text-lg text-sand-11">{t("chooseHint")}</p>
        </div>
        <div className="grid gap-3">
          {(["hi", "en", "hinglish"] as Lang[]).map((l, i) => {
            const idx = selected.indexOf(l);
            const on = idx >= 0;
            const label = l === "hi" ? t("hindi") : l === "en" ? t("english") : t("hinglish");
            const sub = l === "hi" ? "Hindi · Awadhi · Bhojpuri" : l === "en" ? "Indian English" : "Hindi + English mixed";
            return (
              <button
                key={l}
                aria-pressed={on}
                onClick={() => toggleLang(l)}
                style={{ animationDelay: `${i * 70}ms` }}
                className={`rise flex items-center gap-4 rounded-2xl border bg-white p-4 text-left shadow-card transition duration-150 active:scale-[0.99] ${
                  on ? "border-grass-9 ring-2 ring-grass-9" : "border-sand-5 hover:border-sand-8"
                }`}
              >
                <span
                  className={`grid h-11 w-11 shrink-0 place-items-center rounded-full text-lg font-bold transition ${
                    on ? "bg-grass-10 text-white" : "border-2 border-sand-6 bg-white"
                  }`}
                >
                  {on ? idx + 1 : ""}
                </span>
                <span className="flex-1">
                  <span className="display block text-2xl font-semibold">{label}</span>
                  <span className="block text-base text-sand-11">{sub}</span>
                </span>
                {on && <Icon name="check" className="h-7 w-7 text-grass-11" />}
              </button>
            );
          })}
        </div>
        <button disabled={!selected.length} onClick={begin} className="key-go h-16 text-2xl">
          {t("start")} <Icon name="arrow" className="h-6 w-6" />
        </button>
        <button onClick={() => void openOrders()} className="key-paper h-14 text-lg">
          <Icon name="history" className="h-6 w-6" /> {t("orders")}
        </button>
      </main>
    );
  }

  // ================= cart =================
  if (screen === "cart") {
    return (
      <main className="mx-auto flex max-w-xl flex-col gap-5 px-4 py-6">
        <h1 className="text-3xl font-bold">{t("cartTitle")}</h1>
        {ui && ui.cart.lines.length ? (
          <div className="surface divide-y divide-sand-4 p-2">
            {ui.cart.lines.map((l) => (
              <div key={l.id} className="flex items-center gap-4 p-3">
                <LineThumb l={l} size="h-16 w-16" art="h-12 w-12" />
                <div className="flex-1">
                  <div className="font-bold leading-tight">{l.name}</div>
                  <div className="text-base text-sand-11">
                    {l.size} × {l.packs} · {l.provider}
                  </div>
                  {l.rating > 0 && <div className="text-base font-medium text-amber-11">★ {l.rating.toFixed(1)}</div>}
                </div>
                <div className="text-xl font-bold">₹{l.lineTotal}</div>
              </div>
            ))}
            <div className="flex items-center justify-between bg-sand-1 p-4">
              <span className="text-sand-11">
                {t("total")} · {ui.cart.etaMin} {t("min")}
              </span>
              <span className="display text-3xl font-bold">₹{ui.cart.total}</span>
            </div>
          </div>
        ) : (
          <div className="surface p-8 text-center text-sand-11">{t("cartEmpty")}</div>
        )}
        <button onClick={() => setScreen("main")} className="key-paper h-14">
          ← {t("back")}
        </button>
      </main>
    );
  }

  // ================= demo payment gateway =================
  if (screen === "pay" && ui) {
    const methods = [
      { id: "upi", label: "UPI", sub: "Google Pay · PhonePe · Paytm", mark: "₹" },
      { id: "card", label: "Card", sub: "Credit / Debit card", mark: "▭" },
      { id: "nb", label: "Netbanking", sub: "All major banks", mark: "⌂" },
      { id: "cod", label: "Cash on delivery", sub: "Pay when it arrives", mark: "◎" },
    ];
    return (
      <main className="mx-auto flex max-w-xl flex-col gap-5 px-4 py-6">
        <div className="flex items-center justify-between gap-2">
          <button onClick={() => setScreen("main")} className="key-paper h-12 px-4">
            ← {t("back")}
          </button>
          <span className="tag bg-grass-3 text-grass-11">Secure payment</span>
        </div>
        <div className="surface overflow-hidden">
          <div className="border-b border-sand-4 bg-grass-2 p-5">
            <div className="text-base text-sand-11">KahoKart · Your order</div>
            <div className="display text-5xl font-bold">₹{ui.cart.total}</div>
            <div className="text-base text-sand-11">
              {ui.cart.lines.length} items · {t("delivery")} {ui.cart.etaMin} {t("min")}
            </div>
          </div>
          <div className="flex flex-col gap-2 p-3">
            {methods.map((m) => (
              <button
                key={m.id}
                onClick={() => setMethod(m.id)}
                aria-pressed={method === m.id}
                className={`flex items-center gap-4 rounded-xl border p-3 text-left transition ${
                  method === m.id ? "border-grass-9 bg-grass-2 ring-1 ring-grass-9" : "border-sand-5 bg-white hover:border-sand-8"
                }`}
              >
                <span className="grid h-12 w-12 place-items-center rounded-xl bg-sand-3 text-xl font-bold text-sand-12">{m.mark}</span>
                <span className="flex-1">
                  <span className="block font-semibold leading-tight">{m.label}</span>
                  <span className="block text-base text-sand-11">{m.sub}</span>
                </span>
                <span
                  className={`grid h-7 w-7 place-items-center rounded-full ${
                    method === m.id ? "bg-grass-10 text-white" : "border-2 border-sand-7 bg-white"
                  }`}
                >
                  {method === m.id && <Icon name="check" className="h-4 w-4" />}
                </span>
              </button>
            ))}
          </div>
        </div>
        {Array.from(new Set(ui.cart.lines.map((l) => l.providerId))).map((pid) => {
          const ls = ui.cart.lines.filter((l) => l.providerId === pid);
          return (
            <div key={pid} className="surface p-3">
              <div className="mb-1 flex items-center justify-between">
                <ProviderLogo id={pid} className="h-8" />
                <span className="text-base text-sand-11">
                  ₹{ls.reduce((n, l) => n + l.lineTotal, 0)} · {Math.max(...ls.map((l) => l.etaMin))} {t("min")}
                </span>
              </div>
              {ls.map((l) => (
                <div key={l.id} className="flex justify-between text-base text-sand-11">
                  <span>
                    {l.name} × {l.packs}
                  </span>
                  <span>₹{l.lineTotal}</span>
                </div>
              ))}
            </div>
          );
        })}
        <p className="text-center text-base text-sand-11">
          No UPI PIN, card or bank details are stored.
        </p>
        <button onClick={placeOrder} disabled={placing} className="key-go h-[72px] text-2xl">
          {placing ? (
            <>
              <span className="h-6 w-6 animate-spin rounded-full border-4 border-white/40 border-t-white" /> Processing…
            </>
          ) : (
            <>Pay ₹{ui.cart.total}</>
          )}
        </button>
      </main>
    );
  }

  // ================= previous orders =================
  if (screen === "orders") {
    const locale = lang === "hi" ? "hi-IN" : "en-IN"; // Hinglish reads Latin script
    return (
      <main className="mx-auto flex max-w-xl flex-col gap-5 px-4 py-6">
        <h1 className="text-3xl font-bold">{t("orders")}</h1>
        {pastOrders === null ? (
          <div className="grid place-items-center py-12">
            <span className="h-8 w-8 animate-spin rounded-full border-[3px] border-sand-6 border-t-grass-10" aria-label="Loading" />
          </div>
        ) : pastOrders.length === 0 ? (
          <div className="surface p-8 text-center text-sand-11">{t("ordersEmpty")}</div>
        ) : (
          pastOrders.map((o) => {
            const lines = o.groups.flatMap((g) => g.lines);
            const count = lines.reduce((n, l) => n + l.packs, 0);
            return (
              <div key={o.id} className="surface flex flex-col gap-3 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="font-bold">
                      {new Date(o.createdAt * 1000).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" })}
                    </div>
                    <div className="text-base text-sand-11">
                      {new Date(o.createdAt * 1000).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" })} · {count} {t("itemsWord")}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {o.groups.map((g) => (
                      <ProviderLogo key={g.providerId} id={g.providerId} className="h-7" />
                    ))}
                  </div>
                </div>
                <div className="flex flex-col gap-2">
                  {lines.map((l) => (
                    <div key={l.id} className="flex items-center gap-3">
                      <LineThumb l={l} size="h-12 w-12" art="h-9 w-9" />
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-semibold leading-tight">{l.name}</div>
                        <div className="text-base text-sand-11">
                          {l.size} × {l.packs}
                        </div>
                      </div>
                      <div className="font-bold">₹{l.lineTotal}</div>
                    </div>
                  ))}
                </div>
                <button onClick={() => void orderAgain(o.id)} disabled={reordering !== null} className="key-go h-14 text-lg">
                  {reordering === o.id ? (
                    <span className="h-6 w-6 animate-spin rounded-full border-4 border-white/40 border-t-white" />
                  ) : (
                    <>
                      <Icon name="again" className="h-6 w-6" /> {t("orderAgain")} · ₹{o.total}
                    </>
                  )}
                </button>
              </div>
            );
          })
        )}
        <button onClick={() => setScreen(started.current ? "main" : "onboarding")} className="key-paper h-14">
          ← {t("back")}
        </button>
      </main>
    );
  }

  // ================= checkout =================
  if (screen === "checkout" && receipt) {
    return (
      <main className="mx-auto flex max-w-xl flex-col gap-6 px-4 py-8">
        <div className="rise flex flex-col items-center gap-4 text-center">
          <span className="grid h-24 w-24 place-items-center rounded-full bg-grass-10 text-white shadow-[0_0_0_10px_var(--grass-3)]">
            <svg viewBox="0 0 24 24" className="h-14 w-14" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
              <path className="draw" d="M5 13l4 4L19 7" />
            </svg>
          </span>
          <h1 className="mt-2 text-3xl font-bold">{t("checkoutTitle")}</h1>
        </div>
        {receipt.groups.map((g) => (
          <div key={g.providerId} className="surface p-2">
            <div className="flex items-center justify-between px-3 pt-2">
              <h3><ProviderLogo id={g.providerId} className="h-9" /></h3>
            </div>
            {g.lines.map((l) => (
              <div key={l.id} className="flex items-center gap-4 p-3">
                <LineThumb l={l} size="h-14 w-14" art="h-10 w-10" />
                <div className="flex-1">
                  <div className="font-bold leading-tight">{l.name}</div>
                  <div className="text-base text-sand-11">
                    {l.size} × {l.packs}
                  </div>
                  {l.rating > 0 && <div className="text-base font-medium text-amber-11">★ {l.rating.toFixed(1)}</div>}
                </div>
                <div className="text-xl font-bold">₹{l.lineTotal}</div>
              </div>
            ))}
            <div className="mx-3 border-t border-sand-4" />
            <div className="flex items-center justify-between p-3">
              <span className="text-sand-11">
                {t("delivery")} {g.etaMin} {t("min")}
              </span>
              <span className="display text-2xl font-bold">₹{g.total}</span>
            </div>
          </div>
        ))}
        <div className="flex items-center justify-between px-1">
          <span className="text-sand-11">{t("total")}</span>
          <span className="display text-3xl font-bold">₹{receipt.cart.total}</span>
        </div>
        {receipt.address && <div className="px-1 text-base text-sand-11">📍 {receipt.address}</div>}
        <button onClick={newOrder} className="key-ink h-16 text-2xl">
          {t("newOrder")}
        </button>
        <button onClick={() => void openOrders()} className="key-paper h-14 text-lg">
          <Icon name="history" className="h-6 w-6" /> {t("orders")}
        </button>
      </main>
    );
  }

  // ================= main =================
  const step = stepOf(state);
  const last = msgs.length ? msgs[msgs.length - 1] : null;
  const current = last && last.who === "bot" ? last : null;
  const history = msgs.slice(0, current ? -1 : undefined).slice(-3);
  const showAddrBtn = state === "ask_addr" || state === "confirm_addr" || state === "ask_landmark";
  const active = indicator === "listening" || indicator === "speaking";

  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col gap-5 px-4 pb-48 pt-4">
      <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <Brand onHome={goHome} />
        <button
          onClick={() => void sendTurn({ event: "change_address" })}
          className="order-3 flex w-full min-w-0 flex-col items-start text-left sm:order-none sm:w-auto sm:flex-1"
          aria-label={t("selectLocation")}
        >
          <span className="flex items-center gap-1 text-lg font-bold leading-tight text-sand-12">
            <Icon name="bolt" className="h-5 w-5 text-amber-9" /> {t("deliveryIn")}
          </span>
          <span className="flex w-full min-w-0 items-center gap-1 text-base text-sand-11">
            <Icon name="pin" className="h-4 w-4 shrink-0" />
            <span className="truncate">{ui?.address ?? t("selectLocation")}</span>
          </span>
        </button>
        <div className="flex gap-2">
          <button onClick={() => void openOrders()} className="key-paper h-12 px-3" aria-label={t("orders")} title={t("orders")}>
            <Icon name="history" className="h-6 w-6" />
          </button>
          <button onClick={changeLanguage} className="key-paper h-12 px-3" aria-label={t("language")}>
            <Icon name="globe" className="h-6 w-6" />
          </button>
          <button onClick={() => setScreen("cart")} className="key-paper h-12 px-3" aria-label={t("cart")}>
            <Icon name="cart" className="h-6 w-6" />
            <span className="font-bold">₹{cartTotal}</span>
            {cartCount > 0 && (
              <span className="grid h-7 min-w-7 place-items-center rounded-full bg-grass-10 px-1.5 text-base font-bold text-white">
                {cartCount}
              </span>
            )}
          </button>
        </div>
      </header>

      {/* progress: where am I in the order */}
      <nav aria-label="Progress" className="flex flex-col gap-2">
        <div className="flex gap-1.5" aria-hidden>
          {[1, 2, 3, 4].map((n) => (
            <span key={n} className={`h-1.5 flex-1 rounded-full transition-colors duration-300 ${n <= step ? "bg-grass-9" : "bg-sand-5"}`} />
          ))}
        </div>
        <div className="text-base font-medium text-sand-11">
          {t("stepWord")} {step}/4 · {t(`step${step}`)}
        </div>
      </nav>

      <div className="flex items-center gap-2 text-base text-sand-11">
        Options from <ProviderLogo id="zepto" className="h-7" />
      </div>

      {(demo || llmOff) && (
        <div role="status" className="rounded-2xl border border-amber-6 bg-amber-2 p-3 text-base text-amber-12">
          {demo && (
            <div>
              <b>{t("demo")}</b> · {t("demoWhy")}
            </div>
          )}
          {llmOff && <div className="text-sand-11">Groq key not set · built-in rules parser in use.</div>}
        </div>
      )}

      {/* the sentence the assistant is saying right now */}
      <section aria-live="polite" className="flex min-h-[13rem] flex-col justify-end gap-3">
        {history.map((m, i) => (
          <p key={i} className={`rise text-base ${m.who === "user" ? "self-end rounded-2xl rounded-br-md bg-grass-3 px-4 py-1.5 text-grass-12" : "text-sand-10"}`}>
            {m.who === "user" ? `“${m.text}”` : m.text}
          </p>
        ))}
        {status === "thinking" ? (
          <div className="flex items-center gap-3 text-sand-11">
            <Wave active className="text-grass-10" /> …
          </div>
        ) : current ? (
          <h2 key={msgs.length} className="rise text-[1.75rem] font-bold leading-[1.2]">
            {current.text}
          </h2>
        ) : (
          <h2 className="text-[1.75rem] font-bold leading-[1.2] text-sand-8">…</h2>
        )}
        <div ref={endRef} />
      </section>

      {/* status */}
      <div className="flex flex-wrap items-center gap-3">
        <span
          aria-live="polite"
          className={`tag ${
            indicator === "listening"
              ? "bg-grass-3 text-grass-11"
              : indicator === "thinking"
              ? "bg-amber-3 text-amber-11"
              : indicator === "speaking"
              ? "bg-orange-3 text-orange-11"
              : "bg-sand-3 text-sand-11"
          }`}
        >
          <Wave active={active} className="!h-5" /> {t(indicator)}
        </span>
        {micActive && (
          <span className="tag pulse bg-red-9 text-white">
            <Icon name="mic" className="h-5 w-5" /> {t("micActive")}
          </span>
        )}
      </div>

      {/* many options: compact grid, five per row; tap one to choose it (the voice names the first two) */}
      {ui?.state === "ask_product" && ui.cards.length > 2 && (
        <div className="grid grid-cols-5 gap-2">
          {ui.cards.map((c) => (
            <button
              key={c.id}
              onClick={() => void sendTurn({ event: "pick", product_id: c.id })}
              className="rise surface flex flex-col gap-1 p-1.5 text-left transition hover:border-grass-8 active:scale-95"
            >
              <span className="grid aspect-square w-full place-items-center overflow-hidden rounded-lg bg-sand-3">
                {c.image && !badImg[c.id] ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={c.image} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-contain"
                    onError={() => setBadImg((b) => ({ ...b, [c.id]: true }))} />
                ) : (
                  <ProductArt id={c.id} className="h-10 w-10" />
                )}
              </span>
              <span className="text-sm font-bold leading-none">₹{c.price}</span>
              <span className="line-clamp-2 text-[0.7rem] font-semibold leading-tight">{c.name}</span>
              <span className="text-[0.7rem] leading-none text-sand-11">{c.size}</span>
              {c.rating > 0 && <span className="text-[0.7rem] font-semibold leading-none text-amber-11">★ {c.rating.toFixed(1)}</span>}
            </button>
          ))}
        </div>
      )}

      {/* product cards */}
      {(ui?.state === "ask_product" && ui.cards.length > 2 ? [] : ui?.cards ?? []).map((c) => (
        <article key={c.id} className="rise surface flex items-center gap-4 p-3">
          <span className="grid h-20 w-20 shrink-0 place-items-center overflow-hidden rounded-xl bg-sand-3">
            {c.image && !badImg[c.id] ? (
              // storefront image (only when real storefront data was imported); falls back to our illustration
              // eslint-disable-next-line @next/next/no-img-element
              <img src={c.image} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-full w-full object-contain"
                onError={() => setBadImg((b) => ({ ...b, [c.id]: true }))} />
            ) : (
              <ProductArt id={c.id} className="h-16 w-16" />
            )}
          </span>
          <div className="min-w-0 flex-1">
            <h3 className="display text-xl font-semibold leading-tight">{c.name}</h3>
            <div className="text-base text-sand-11">
              {c.size}
            </div>
            {c.rating > 0 && (
              <div className="text-base font-medium text-amber-11">
                ★ {c.rating.toFixed(1)} <span className="font-normal text-sand-11">({c.reviews.toLocaleString("en-IN")})</span>
              </div>
            )}
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <span className="text-2xl font-bold">₹{c.price}</span>
              <span className="tag bg-grass-3 text-grass-11">
                {c.etaMin} {t("min")}
              </span>
            </div>
            {c.review && <p className="mt-1 text-base text-sand-12">{c.review}</p>}
          </div>
        </article>
      ))}

      {(ui?.showYesNo || demo) && (
        <div className="grid grid-cols-2 gap-3">
          <button onClick={() => submit(say("yes") === "Yes" ? "yes" : "haan")} className="key-go h-16 text-2xl">
            <Icon name="check" className="h-7 w-7" /> {t("yes")}
          </button>
          <button onClick={() => submit(say("no") === "No" ? "no" : "nahi")} className="key-stop h-16 text-2xl">
            <Icon name="x" className="h-7 w-7" /> {t("no")}
          </button>
        </div>
      )}

      {showAddrBtn && (
        <button onClick={getLocation} className="key-paper h-16 text-xl">
          <Icon name="pin" className="h-6 w-6" /> {t("location")}
        </button>
      )}

      {netError && lastBody.current && (
        <button
          onClick={() => {
            setNetError(false);
            void sendTurn(lastBody.current!);
          }}
          className="key-paper h-16 !border-amber-7 !bg-amber-2 text-xl"
        >
          ↻ {t("retry")}
        </button>
      )}

      {/* Wispr Flow: the primary way to speak */}
      <section className="surface flex flex-col gap-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-3 font-semibold">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-grass-3 text-grass-11">
              <Icon name="mic" className="h-5 w-5" />
            </span>
            {t("wisprTitle")}
          </span>
          <span className="tag shrink-0 bg-sand-3 text-sand-11">Wispr Flow</span>
        </div>
        <div className="flex flex-col gap-2">
          <p className="text-base text-sand-11">{t("wisprHint")}</p>
          <div className="flex items-end gap-2">
            <textarea
              ref={boxRef}
              autoFocus
              value={text}
              rows={2}
              aria-label={t("wisprTitle")}
              placeholder={t("typeHere")}
              onChange={(e) => onBoxChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (idleTimer.current) clearTimeout(idleTimer.current);
                  submit(text);
                }
              }}
              className="min-h-[4.5rem] flex-1 resize-none rounded-xl border border-sand-6 bg-sand-2 p-3 text-xl placeholder:text-sand-9 focus:border-grass-9 focus:bg-white focus:outline-none focus:ring-4 focus:ring-grass-4"
            />
            <button
              onClick={() => {
                if (idleTimer.current) clearTimeout(idleTimer.current);
                submit(text);
              }}
              aria-label="Send"
              className="key-go h-14 w-14 !px-0"
            >
              <Icon name="send" className="h-6 w-6" />
            </button>
          </div>
        </div>
      </section>

      {/* sticky bottom: Place Order and mic controls */}
      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-sand-4 bg-white/90 px-4 pb-4 pt-3 shadow-bar backdrop-blur-md">
        <div className="mx-auto flex max-w-xl flex-col gap-2.5">
          {ui?.showPlaceOrder && (
            <button onClick={openPayment} className="key-go h-[68px] whitespace-nowrap text-xl">
              <Icon name="check" className="h-7 w-7" /> {t("place")}
            </button>
          )}
          <div className="flex items-center gap-3">
            <button
              onClick={onMicButton}
              aria-label={t("micBtn")}
              className={`${micActive ? "key-rec pulse" : "key-ink"} h-16 min-w-0 flex-1 gap-1.5 whitespace-nowrap !px-3 text-lg`}
            >
              <Icon name="mic" className="h-6 w-6 shrink-0" /> {t("micBtn")}
            </button>
            <button onClick={onStop} className="key-paper h-16 shrink-0 gap-1.5 whitespace-nowrap !px-5 text-lg" aria-label={t("stop")}>
              <Icon name="stop" className="h-6 w-6" /> {t("stop")}
            </button>
          </div>
        </div>
      </div>
    </main>
  );
}
