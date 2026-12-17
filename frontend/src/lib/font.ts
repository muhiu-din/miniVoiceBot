import { Bricolage_Grotesque, Noto_Nastaliq_Urdu } from "next/font/google";

// Self-hosted by Next at build time, so they keep working offline.
export const display = Bricolage_Grotesque({
    subsets: ["latin"],
    variable: "--font-display",
});

export const urdu = Noto_Nastaliq_Urdu({
    subsets: ["arabic"],
    variable: "--font-urdu",
});