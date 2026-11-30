export const API = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";

export type Lang = "hi" | "en" | "hinglish";
export type Reply = { display: string; speech: string } | null;

export type Card = {
  id: string; name: string; size: string; price: number; etaMin: number; emoji: string; tag: string;
  store: string; rating: number; reviews: number; review: string | null; image: string | null; observedAt: string | null;
};
export type Category = { id: string; label: string; art: string };
export type CartLine = {
  id: string; name: string; emoji: string; packs: number; size: string; unitPrice: number; lineTotal: number; etaMin: number;
  provider: string; providerId: string; source: string; tag: string;
  image: string | null; rating: number; reviews: number;
};
export type ProviderInfo = { id: string; name: string; mode: string };
export type OrderGroup = {
  providerId: string; provider: string; mode: string; lines: CartLine[]; total: number; etaMin: number; handoffUrl: string;
};
export type Ui = {
  state: string;
  lang: Lang;
  cards: Card[];
  categories: Category[];
  providers: ProviderInfo[];
  pref: string;
  cart: { lines: CartLine[]; total: number; etaMin: number };
  tiles: boolean;
  showYesNo: boolean;
  showPlaceOrder: boolean;
  address: string | null;
  listen: boolean;
};
export type TurnResult = { reply: Reply; ui: Ui };

export type TurnBody = {
  text?: string;
  confidence?: number | null;
  event?: "start" | "location" | "location_denied" | "tile" | "silence1" | "silence2" | "provider" | "pick" | "change_address";
  provider?: string;
  product_id?: string;
  accuracy?: number;
  lat?: number;
  lng?: number;
  category?: string;
};

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json" } });
  if (!r.ok) throw new Error(`${path} ${r.status}`);
  return r.json();
}

export const getSession = (device_id: string) =>
  j<{ languages: Lang[]; savedAddress: string | null; ui: Ui }>(`/api/session?device_id=${encodeURIComponent(device_id)}`);

export const setLanguages = (device_id: string, languages: Lang[]) =>
  j<{ ok: boolean }>("/api/language", { method: "POST", body: JSON.stringify({ device_id, languages }) });

export const turn = (device_id: string, body: TurnBody) =>
  j<TurnResult>("/api/turn", { method: "POST", body: JSON.stringify({ device_id, ...body }) });

export type CheckoutResult = { orderId: number; summary: Ui["cart"]; groups: OrderGroup[]; address: string | null; reply: Reply; ui: Ui };

export const checkout = (device_id: string) =>
  j<CheckoutResult>("/api/checkout", {
    method: "POST",
    body: JSON.stringify({ device_id }),
  });

/** Abandon the order in progress: empties the cart and resets the conversation. */
export const cancelOrder = (device_id: string) =>
  j<{ cancelled: boolean }>("/api/cancel", { method: "POST", body: JSON.stringify({ device_id }) });

export type PastOrder = { id: number; createdAt: number; total: number; groups: OrderGroup[] };

export const getOrders = (device_id: string) =>
  j<{ orders: PastOrder[] }>(`/api/orders?device_id=${encodeURIComponent(device_id)}`);

export const reorder = (device_id: string, order_id: number) =>
  j<CheckoutResult>(`/api/orders/${order_id}/reorder`, { method: "POST", body: JSON.stringify({ device_id }) });

export const getHealth = () => j<{ ok: boolean; llm: boolean }>("/api/health");
