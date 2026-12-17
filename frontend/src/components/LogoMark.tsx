export default function LogoMark({ className = "" }: { className?: string }) {
    return (
        <span
            className={`grid h-9 w-9 place-items-center rounded-xl bg-white text-zinc-950 shadow-[0_0_24px_-6px_rgba(255,255,255,.6)] ${className}`}
        >
            <svg viewBox="0 0 20 20" className="h-5 w-5" fill="currentColor" aria-hidden>
                <rect x="2" y="7" width="2.4" height="6" rx="1.2" />
                <rect x="6.4" y="3.5" width="2.4" height="13" rx="1.2" />
                <rect x="10.8" y="5.5" width="2.4" height="9" rx="1.2" />
                <rect x="15.2" y="8" width="2.4" height="4" rx="1.2" />
            </svg>
        </span>
    );
}