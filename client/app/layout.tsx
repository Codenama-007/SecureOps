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

export const metadata: Metadata = {
  title: {
    default: "SecureOps — Application Security Investigation",
    template: "%s · SecureOps",
  },
  description:
    "SecureOps is a frontend preview of an AI-powered application security investigation workspace. All data is simulated.",
  applicationName: "SecureOps",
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
