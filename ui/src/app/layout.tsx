import type { Metadata, Viewport } from "next";
import { Archivo, Geist_Mono } from "next/font/google";
import { Nav } from "@/components/nav";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";

const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  axes: ["wdth"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "LeagueIQ",
    template: "%s · LeagueIQ",
  },
  description:
    "Reviews your League of Legends games, sets one drill at a time, and tracks the mistakes that keep repeating.",
};

export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: "#111a26",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`dark ${archivo.variable} ${geistMono.variable} antialiased`}
    >
      <body className="grid min-h-dvh grid-cols-[minmax(0,1fr)] grid-rows-[auto_1fr]">
        <TooltipProvider>
          <a
            href="#main"
            className="fixed top-2 left-2 z-50 -translate-y-16 rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground focus:translate-y-0"
          >
            Skip to content
          </a>
          <Nav />
          <main id="main" className="relative">
            {children}
          </main>
        </TooltipProvider>
      </body>
    </html>
  );
}
