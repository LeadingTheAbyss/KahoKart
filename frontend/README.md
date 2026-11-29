# BoloMangao frontend

Next.js 14 (App Router) + Tailwind. One screen: language pick, voice conversation, options grid, cart, receipt.

```bash
npm install
npm run dev      # http://localhost:3000, expects the backend on NEXT_PUBLIC_API (default http://localhost:8000)
npm run build && npm run start
npm run lint
npx tsc --noEmit
```

- `app/page.tsx` main screen
- `lib/speech.ts` speech recognition, text to speech (Piper via the backend, browser fallback) and barge-in
- `lib/api.ts` typed backend client, `lib/labels.ts` UI strings
- `components/` icons and provider logos
