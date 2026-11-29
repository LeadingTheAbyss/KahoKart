import type { Metadata, Viewport } from "next";
import { Toaster } from "sonner";
// Self-hosted fonts via Fontsource: no Google request at build or run time, Devanagari included.
import "@fontsource-variable/fraunces/full.css";
import "@fontsource-variable/inter/index.css";
import "@fontsource/noto-sans-devanagari/400.css";
import "@fontsource/noto-sans-devanagari/600.css";
import "@fontsource/noto-sans-devanagari/700.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "BoloMangao",
  description: "Bolo aur mangao - voice-first grocery ordering for elders",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#f9f9f8" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="hi">
      <body>
        {children}
        <Toaster position="top-center" closeButton toastOptions={{ style: { fontSize: "20px" } }} />
      </body>
    </html>
  );
}
