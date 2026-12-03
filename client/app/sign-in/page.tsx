import type { Metadata } from "next";
import Link from "next/link";
import { AuthShell } from "@/components/auth/auth-shell";
import { SignInForm } from "@/components/auth/sign-in-form";
import { authTerminalEvents } from "@/lib/mock/terminal";

export const metadata: Metadata = {
  title: "Sign in",
  description:
    "Sign in to the SecureOps preview. Credentials are validated by a local demo API; no session is created.",
};

export default function SignInPage() {
  return (
    <AuthShell
      title="Welcome back"
      description="Access the SecureOps investigation workspace demo."
      events={authTerminalEvents}
      footer={
        <>
          New to SecureOps?{" "}
          <Link
            href="/sign-up"
            className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            Create an account
          </Link>
        </>
      }
    >
      <SignInForm />
    </AuthShell>
  );
}
