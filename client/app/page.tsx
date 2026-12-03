import { Capabilities } from "@/components/landing/capabilities";
import { Cta } from "@/components/landing/cta";
import { Hero } from "@/components/landing/hero";
import { SiteFooter } from "@/components/landing/site-footer";
import { SiteHeader } from "@/components/landing/site-header";
import { Workflow } from "@/components/landing/workflow";

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-landing">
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
