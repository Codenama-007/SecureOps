import type { Metadata } from "next";
import Link from "next/link";
import { AuthShell } from "@/components/auth/auth-shell";
import { SignUpForm } from "@/components/auth/sign-up-form";
import { authTerminalEvents } from "@/lib/mock/terminal";

export const metadata: Metadata = {
  title: "Create account",
  description:
    "Create a SecureOps demo account. Registration details are validated by a local demo API; no account or data is stored.",
};

export default function SignUpPage() {
  return (
    <AuthShell
      title="Create your workspace"
      description="Set up a demo workspace. No account or data will be created."
      events={authTerminalEvents}
      footer={
        <>
          Already have an account?{" "}
          <Link
            href="/sign-in"
            className="font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            Sign in
          </Link>
        </>
      }
    >
      <SignUpForm />
    </AuthShell>
  );
}
