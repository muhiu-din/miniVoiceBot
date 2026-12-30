import type { ReactNode } from "react";
import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import "@fontsource-variable/noto-sans-arabic";
import "./globals.css";
import "../src/styles/voice.css";
import "./desk/desk.css";

export const metadata: Metadata = {
  title: "CSRvoiceBot · Customer support",
  description: "Talk with customer support, track deliveries and follow up on service requests.",
};
const themeScript = `try {const t=localStorage.getItem('mvb-theme');if(t==='dark'||t==='light') document.documentElement.dataset.theme=t}catch{}`;
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={GeistSans.variable + " " + GeistMono.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <ClerkProvider
          appearance={{
            variables: {
              colorPrimary: "#b83214",
              borderRadius: "0.5rem",
              fontFamily: "var(--font-geist-sans),sans-serif",
            },
            elements: { card: "auth-card", formButtonPrimary: "auth-action" },
          }}
        >
          {children}
        </ClerkProvider>
      </body>
    </html>
  );
}
