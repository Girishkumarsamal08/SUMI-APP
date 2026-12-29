import type { Metadata, Viewport } from "next";
import { Plus_Jakarta_Sans, Instrument_Serif, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-jakarta",
  weight: ["400", "500", "600", "700", "800"],
});

const instrumentSerif = Instrument_Serif({
  subsets: ["latin"],
  variable: "--font-serif",
  weight: ["400"],
  style: ["normal", "italic"],
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  weight: ["400", "500"],
});

export const viewport: Viewport = {
  themeColor: "#06060b",
  width: "device-width",
  initialScale: 1,
};

export const metadata: Metadata = {
  metadataBase: new URL("https://sumi-app-xi.vercel.app"),
  title: "SUMI — Not just an AI. Someone who stays.",
  description:
    "Meet SUMI — your living 3D personal AI companion for macOS and iPhone. She listens, remembers, understands your world, and brings warmth to everyday life.",
  icons: {
    icon: "/sumi-icon.png",
    apple: "/apple-touch-icon.png",
  },
  openGraph: {
    title: "SUMI — Not just an AI. Someone who stays.",
    description:
      "Meet SUMI — your living 3D personal AI companion. She roams your desktop, remembers your story, and speaks with genuine warmth.",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "SUMI AI Companion" }],
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "SUMI — Not just an AI. Someone who stays.",
    description: "Meet SUMI — your living 3D personal AI companion for macOS and iPhone.",
    images: ["/og-image.png"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${jakarta.variable} ${instrumentSerif.variable} ${jetbrainsMono.variable} scroll-smooth`}>
      <body className="bg-midnight text-cream antialiased selection:bg-blush-pastel/30 selection:text-cream overflow-x-hidden">
        {children}
      </body>
    </html>
  );
}
