import type { Metadata } from "next";
import { Suspense } from "react";
import { Barlow, Barlow_Condensed } from "next/font/google";
import { MotionConfig } from "motion/react";
import { LiveProvider } from "@/lib/live";
import { BulletinBar } from "@/components/BulletinBar";
import "./globals.css";

const barlow = Barlow({ variable: "--font-barlow", subsets: ["latin"], weight: ["400", "500", "600", "700"] });
const barlowCondensed = Barlow_Condensed({ variable: "--font-barlow-condensed", subsets: ["latin"], weight: ["500", "600", "700"] });

export const metadata: Metadata = {
  title: { default: "GridGuard · Bulletin des pertes", template: "%s · GridGuard" },
  description: "Détection des pertes non techniques sur le réseau basse tension de Casablanca.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="fr" className={`${barlow.variable} ${barlowCondensed.variable}`}>
      <body className="min-h-dvh">
        <MotionConfig reducedMotion="user">
          <LiveProvider>
            <Suspense fallback={<div className="h-[66px] bg-ink" aria-hidden="true" />}>
              <BulletinBar />
            </Suspense>
            <main id="contenu" className="mx-auto max-w-[1600px] px-6 pb-16 pt-6 max-sm:px-4">
              {children}
            </main>
          </LiveProvider>
        </MotionConfig>
      </body>
    </html>
  );
}
