import { KeyRound, ShieldCheck, Waypoints } from "lucide-react";
import { API_URL, HAS_API_KEY } from "../services/api.js";

const TABS = [
  ["checks", "Checks", Waypoints],
  ["security", "Security", ShieldCheck],
];

const Navbar = ({ tab, onTab }) => (
  <header className="sticky top-0 z-10 border-b bg-page/95 backdrop-blur-sm">
    <div className="mx-auto flex h-14 max-w-[1440px] items-center gap-8 px-6 md:px-8">
      <div className="flex items-center gap-2">
        {/* Mark: two lenses joined by a bridge */}
        <svg width="22" height="14" viewBox="0 0 22 14" aria-hidden="true" className="text-fg">
          <circle cx="5.5" cy="7" r="4.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <circle cx="16.5" cy="7" r="4.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M9.75 6.25c.75-.75 1.75-.75 2.5 0" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
        <span className="text-[15px] font-medium text-fg">Fraud Detection Smart Glasses</span>
      </div>

      <nav className="flex h-full items-stretch gap-1" aria-label="Pages">
        {TABS.map(([id, label, Icon]) => (
          <a
            key={id}
            href={`#${id}`}
            onClick={() => onTab(id)}
            aria-current={tab === id ? "page" : undefined}
            className={`relative flex items-center gap-2 px-3 text-[13px] transition-colors duration-150 ease-out ${
              tab === id ? "text-fg" : "text-fg3 hover:text-fg2"
            }`}
          >
            <Icon size={16} strokeWidth={1.5} />
            {label}
            {tab === id && <span className="absolute inset-x-3 bottom-0 h-0.5 rounded-full bg-accent" />}
          </a>
        ))}
      </nav>

      <div className="ml-auto hidden items-center gap-4 font-mono text-xs text-fg3 md:flex">
        <span>{API_URL.replace(/^https?:\/\//, "")}</span>
        <span className="inline-flex items-center gap-1.5" title="X-API-Key from VITE_API_KEY">
          <KeyRound size={14} strokeWidth={1.5} />
          {HAS_API_KEY ? "API key set" : "No API key"}
        </span>
      </div>
    </div>
  </header>
);

export default Navbar;
