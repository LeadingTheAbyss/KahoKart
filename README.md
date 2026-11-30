# KahoKart

Voice-first grocery ordering demo for elders in India (theme: Everyday access for all). Speak with **Wispr Flow** (primary) or the browser mic (backup, Chrome or Edge). The elder talks; the agent searches, compares and builds the cart; the elder taps **Place Order** themselves. The agent never pays. Product data is mock, ONDC sample or locally recorded Zepto fixtures (`backend/data/fixtures`); checkout never takes real payment.

## Requirements

- **Docker route:** Docker Desktop (Compose v2). Nothing else.
- **Local route:** Python 3.10+ (3.12 recommended), Node 18+ and npm. Optional: [uv](https://docs.astral.sh/uv/) for the voice.
- Chrome or Edge for the browser mic (Brave blocks Web Speech). Optional: Wispr Flow desktop app.

## Run it

### Option A: Docker Compose

```bash
cp .env.example .env        # optional: add GROQ_API_KEY
docker compose up --build
```

Open http://localhost:3000 for the landing page, log in or sign up (mobile number, or Google if configured), then tap
**Order now**, pick your language(s) and tap **Start**. No keys are needed to start; without a Groq key the
built-in rules parser handles the flow. The Hindi voice (Piper) is downloaded during the build.

### Option B: Local (no Docker)

```bash
# 1. backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp ../.env.example .env            # optional: add GROQ_API_KEY
cd ..

# 2. frontend
npm --prefix frontend install
npm --prefix frontend run build

# 3. optional: local Hindi voice (Piper) in its own Python 3.12 venv, ~60 MB
cd backend
uv venv .tts-venv --python 3.12 && uv pip install --python .tts-venv/bin/python piper-tts
mkdir -p data/voices && .tts-venv/bin/python -m piper.download_voices hi_IN-rohan-medium --data-dir data/voices
cd ..

# 4. start both (backend :8000, frontend :3000)
./run.sh
```

Open http://localhost:3000 (landing page; ordering is at `/order` and needs an account). Without step 3 the browser's own voice is used.

Tests: `make test`. Lint and type-check: `make lint`.

### Environment variables (see `.env.example`)

Local runs read `backend/.env`; Docker reads `./.env`. The real `.env` is gitignored, never commit keys.

| Variable | Purpose |
|---|---|
| `GROQ_API_KEY` | LLM fallback parser and pronunciation helper (optional; empty = rules only) |
| `GROQ_MODEL` | Groq model id, default `openai/gpt-oss-20b` |
| `GOOGLE_CLIENT_ID` | Google sign-in (optional, Web client ID; the frontend reads it from the backend) |
| `GEO_PROVIDER` | `nominatim` (OpenStreetMap reverse geocoding), `mock` or `off` |
| `GOOGLE_CLIENT_ID` | Optional OAuth 2.0 Web client ID for "Sign in with Google" (empty = button hidden). Add `http://localhost:3000` and `http://localhost` to its Authorized JavaScript origins in Google Cloud Console |
| `NEXT_PUBLIC_API` | Backend URL as seen by the browser, default `http://localhost:8000` |
| `PIPER_PYTHON`, `PIPER_VOICE` | Optional overrides for the local voice |
| `WISPR_API_KEY` | Not used (Wispr works via desktop dictation, below) |

## Accounts and orders

- **Login is required to order.** Sign up with a name, Indian mobile number and password, or with Google. Passwords are stored only as salted PBKDF2-SHA256 hashes; sessions are random bearer tokens that expire after 30 days.
- A logged-in person's cart, language and order history follow their account, not the browser.
- **Previous orders** (clock button, or on the start and checkout screens) lists the last 20 orders; **Order again** refills the cart with the same items and goes straight to checkout.
- Pressing the logo on the order screen goes home and **cancels the order in progress** (empties the cart, stops the voice).

## Using Wispr Flow

Install the Wispr Flow desktop app. The main screen keeps a large text box focused: hold your Wispr hotkey, speak, and your words land in the box; after ~1.4 s without change (or Enter) they are sent. The assistant ignores the box while speaking. The big mic button uses the browser's Web Speech API (`hi-IN` / `en-IN`) as backup.

Try: "mujhe 5 kilo atta chahiye" or "hamka ek litre tel chahi" -> address -> choose -> "Atta 2 pack kar do" -> review -> Place Order. See `docs/VIDEO_SCRIPT.md`.

## Quick-commerce providers (Blinkit, Zepto)

A provider layer sits under the voice flow: each platform offers price, ETA, stock, rating and review per item.
Say "Zepto se atta chahiye", "atta compare karo" or "dono" (or use the platform chips). Orders are grouped per
platform on the checkout screen. Offers are **mock data** because
neither platform has a public API. Findings and how to add a live adapter: [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

### Real storefront data (what is and is not possible)

Blinkit refuses automated requests (HTTP 403) and Zepto serves a bot challenge to automated browsers, so there is
no permitted automated extraction today; we do not work around either. What works: parse storefront pages **you save
from your own browser** into `backend/data/storefront_snapshots/` (prices, images, availability and delivery
estimates are cached locally and tagged "Storefront data"), with per-item mock fallback, plus an optional
robots-gated live reader (off by default). Details and exact findings: [docs/STOREFRONT.md](docs/STOREFRONT.md).

### Supervised fixtures (your own browser as a visual reference)

Record a small hand-picked set of what you can see on Blinkit/Zepto pages (you log in yourself; no automation, no
credentials) into local fixtures, then import them: cards are labelled "Observed <date>" and everything else stays
mock. Workflow, schema and what is/isn't verified: [docs/FIXTURES.md](docs/FIXTURES.md).

## Layout

- `backend/` FastAPI + SQLite. `app/auth.py` accounts (phone + password, Google), `app/orders.py` order history and reorder, `app/machine.py` state machine, `app/nlu.py` rules + Groq JSON parser, `app/templates.py` fixed reply templates, `app/adapter.py` `CommerceAdapter` (no tool can pay), `app/providers/` Blinkit/Zepto layer.
- `frontend/` Next.js + Tailwind. `app/page.tsx` landing page, `app/order/page.tsx` ordering screen, `components/landing/` login dialog and hero demo. Spoken replies are Devanagari; subtitles follow the chosen language.
- `deck/BoloMangao-pitch-deck.pdf` pitch deck.

Nothing stores audio, transcripts or subtitles; SQLite keeps only products, accounts (name, phone or Google email, password hash), carts, past orders, language and a consented address.

## Design system (open source)

Radix Colors (contrast-guaranteed palette), GOV.UK-style focus and large targets, Open Props shadows/easings, Fontsource self-hosted fonts (Inter, Noto Sans Devanagari), Phosphor icons, Sonner toasts. Tactile "key" buttons, step progress, 22px+ text on the ordering screen (the landing page reads at a normal web size).

## Voice (text to speech)

Hindi and Hinglish replies are spoken by a local, open-source Piper voice (`hi_IN-rohan-medium`, CPU only, no key).
Setup is step 3 of the local run above (Docker does it at build time). English replies use the browser's en-IN voice.

## Known limitations

- Replies are fixed templates filled with real data; the LLM only parses what was said and never writes prices or product names.
- Mock and ONDC sample offers are synthetic. Zepto items (names, prices, ratings, images) are recorded fixtures from a supervised browser session, committed under `backend/data/fixtures` and labelled with their observation date; only Zepto is shown while they exist.
- Barge-in and Piper voice quality depend on the microphone, speakers and browser; use Chrome or Edge (Brave blocks Web Speech).
