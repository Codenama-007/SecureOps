import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

function getMetadataBase(): URL {
  const raw =
    process.env.NEXT_PUBLIC_SITE_URL ||
    process.env.VERCEL_PROJECT_PRODUCTION_URL ||
    process.env.VERCEL_URL;
  if (raw) {
    const normalized = raw.startsWith("http") ? raw : `https://${raw}`;
    return new URL(normalized);
  }
  return new URL("http://localhost:3000");
}

export const metadata: Metadata = {
  metadataBase: getMetadataBase(),
  title: {
    default: "SecureOps — AI Website Vulnerability Scanning Platform",
    template: "%s · SecureOps",
  },
  description:
    "AI-powered website vulnerability scanning for web developers and startups. Run frontend, backend, and browser automation security checks with OWASP-oriented findings and copyable remediation prompts.",
  applicationName: "SecureOps",
  openGraph: {
    type: "website",
    siteName: "SecureOps",
    title: "SecureOps — AI Website Vulnerability Scanning Platform",
    description:
      "AI-powered website vulnerability scanning for web developers and startups. Frontend, backend, and browser automation checks with copyable remediation prompts.",
  },
  twitter: {
    card: "summary_large_image",
    title: "SecureOps — AI Website Vulnerability Scanning Platform",
    description:
      "AI-powered website vulnerability scanning for web developers and startups. Frontend, backend, and browser automation checks with copyable remediation prompts.",
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-landing text-landing-ink">
        {children}
      </body>
    </html>
  );
}
