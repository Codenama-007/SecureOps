import type { Metadata } from "next";
import { Capabilities } from "@/components/landing/capabilities";
import { Cta } from "@/components/landing/cta";
import { Hero } from "@/components/landing/hero";
import { SiteFooter } from "@/components/landing/site-footer";
import { SiteHeader } from "@/components/landing/site-header";
import { Workflow } from "@/components/landing/workflow";

export const metadata: Metadata = {
  alternates: {
    canonical: "/",
  },
};

const softwareApplicationJsonLd = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: "SecureOps",
  applicationCategory: "SecurityApplication",
  operatingSystem: "Web",
  description:
    "AI-powered website vulnerability scanning platform for web developers and startups, providing frontend, backend, and browser automation security checks with copyable remediation prompts.",
};

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-landing">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(softwareApplicationJsonLd),
        }}
      />
      <SiteHeader />
      <main id="main" className="flex-1">
        <Hero />
        <Capabilities />
        <Workflow />
        <Cta />
      </main>
      <SiteFooter />
    </div>
  );
}
