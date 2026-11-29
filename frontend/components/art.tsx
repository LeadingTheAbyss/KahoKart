// Small flat illustrations drawn with the palette tokens (instead of emoji).
export function Sack({ className = "h-14 w-14", tone = "orange" }: { className?: string; tone?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden>
      <path
        d="M21 10c0-2.5 2.6-4 5-2.7L32 10l6-2.7c2.4-1.3 5 .2 5 2.7l-1.6 8c6 3.6 9.6 10.6 9.6 19 0 9-5 15.7-13 15.7H26c-8 0-13-6.7-13-15.7 0-8.4 3.6-15.4 9.6-19L21 10z"
        fill={`var(--${tone}-4)`}
        stroke={`var(--${tone}-11)`}
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      <path d="M24 17h16" stroke={`var(--${tone}-11)`} strokeWidth="2.5" strokeLinecap="round" />
      <rect x="21" y="29" width="22" height="14" rx="3" fill="var(--sand-1)" stroke={`var(--${tone}-11)`} strokeWidth="2" />
      <path d="M26 34h12M26 38h8" stroke={`var(--${tone}-9)`} strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Bottle({ className = "h-14 w-14" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden>
      <rect x="26" y="4" width="12" height="6" rx="2" fill="var(--amber-11)" />
      <path
        d="M27 10h10v7l5 6.5V54a5 5 0 0 1-5 5H27a5 5 0 0 1-5-5V23.5L27 17v-7z"
        fill="var(--amber-5)"
        stroke="var(--amber-11)"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      <rect x="24" y="30" width="16" height="16" rx="3" fill="var(--sand-1)" stroke="var(--amber-11)" strokeWidth="2" />
      <circle cx="32" cy="38" r="4" fill="var(--amber-9)" />
    </svg>
  );
}

export function ProductArt({ id, className }: { id: string; className?: string }) {
  if (id.includes("oil")) return <Bottle className={className} />;
  const tone = id.includes("rice") ? "amber" : id.includes("dal") ? "grass" : id.includes("sugar") ? "sand" : "orange";
  return <Sack className={className} tone={tone} />;
}

export function Wave({ active, className = "text-grass-11" }: { active: boolean; className?: string }) {
  return (
    <span className={`wave flex h-6 items-center gap-1 ${active ? "" : "calm"} ${className}`} aria-hidden>
      {[0, 1, 2, 3, 4].map((i) => (
        <i key={i} style={{ animationDelay: `${i * 110}ms` }} />
      ))}
    </span>
  );
}

export function Mark({ className = "h-11 w-11" }: { className?: string }) {
  return (
    <span
      className={`grid place-items-center rounded-xl border-2 border-sand-12 bg-orange-9 font-display text-2xl font-bold text-sand-12 shadow-[0_3px_0_0_var(--sand-12)] ${className}`}
      aria-hidden
    >
      बो
    </span>
  );
}

// Hand-drawn approximations of the Blinkit and Zepto wordmarks (colours only; not the official artwork).
export function ProviderLogo({ id, className = "h-7" }: { id: string; className?: string }) {
  const k = id.toLowerCase();
  if (k.includes("blink")) {
    return (
      <svg viewBox="0 0 96 32" className={className} role="img" aria-label="Blinkit">
        <rect width="96" height="32" rx="7" fill="#F8CB46" />
        <text x="48" y="22.5" textAnchor="middle" fontFamily="Inter Variable, Arial, sans-serif" fontWeight="800" fontSize="19" letterSpacing="-0.5">
          <tspan fill="#1c1c1c">blink</tspan>
          <tspan fill="#0C831F">it</tspan>
        </text>
      </svg>
    );
  }
  if (k.includes("zepto")) {
    return (
      <svg viewBox="0 0 96 32" className={className} role="img" aria-label="Zepto">
        <rect width="96" height="32" rx="7" fill="#3C0A6B" />
        <text x="46" y="22.5" textAnchor="middle" fontFamily="Inter Variable, Arial, sans-serif" fontWeight="800" fontSize="19" letterSpacing="-0.5" fill="#fff">
          zepto
        </text>
        <circle cx="84" cy="10" r="3" fill="#FF3269" />
      </svg>
    );
  }
  if (k.includes("ondc")) {
    return (
      <svg viewBox="0 0 96 32" className={className} role="img" aria-label="ONDC">
        <rect width="96" height="32" rx="7" fill="#fff" stroke="#c9ced6" />
        <text x="46" y="23" textAnchor="middle" fontFamily="Inter Variable, Arial, sans-serif" fontWeight="800" fontSize="19" fill="#1B4F9C">
          ONDC
        </text>
        <circle cx="86" cy="9" r="3" fill="#F28C28" />
      </svg>
    );
  }
  return <span className="text-base font-semibold">{id}</span>;
}
