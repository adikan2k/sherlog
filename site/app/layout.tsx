import type { Metadata } from "next";
import { Archivo, Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Footer } from "@/components/Footer";
import { Nav } from "@/components/Nav";
import { Ready } from "@/components/Ready";
import { BOOT_SCRIPT } from "@/lib/motion";
import { cn } from "@/lib/utils";

// Direction D (GAMEPLAN section 11): Archivo, condensed through its width axis, for the
// giant number and headings; Inter for body; JetBrains Mono for labels, the log and data.
const display = Archivo({
  variable: "--font-display",
  subsets: ["latin"],
  axes: ["wdth"],
});

const body = Inter({
  variable: "--font-body",
  subsets: ["latin"],
});

const mono = JetBrains_Mono({
  variable: "--font-mono-face",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  // The live address, so link previews get a full URL for app/opengraph-image.png (D-085).
  metadataBase: new URL("https://sherlog-xi.vercel.app"),
  title: "Sherlog: an on-call business analyst agent",
  description:
    "When a business number moves, Sherlog works out whether the number is wrong or the business changed, tests the cause with read-only SQL, and names the team that owns it.",
};

// The `dark` class switches on the dark variants inside shadcn/ui components.
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={cn("dark h-full antialiased", display.variable, body.variable, mono.variable)}
      suppressHydrationWarning
    >
      <head>
        {/* Runs before paint; adds classes React did not render, hence suppressHydrationWarning. */}
        <script dangerouslySetInnerHTML={{ __html: BOOT_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">
        <Ready />
        <Nav />
        <div className="flex-1">{children}</div>
        <Footer />
      </body>
    </html>
  );
}
