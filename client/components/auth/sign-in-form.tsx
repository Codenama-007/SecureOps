"use client";

import { useState, type FormEvent } from "react";
import { AuthStatus } from "@/components/auth/auth-status";
import { PasswordField } from "@/components/auth/password-field";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { postAuth, type AuthApiResult } from "@/lib/api";
import type { FieldErrors, SignInValues } from "@/lib/types";
import { validateSignIn } from "@/lib/validation";

const initialValues: SignInValues = { email: "", password: "" };

export function SignInForm() {
  const [values, setValues] = useState<SignInValues>(initialValues);
  const [errors, setErrors] = useState<FieldErrors<SignInValues>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [result, setResult] = useState<AuthApiResult | null>(null);
  const [forgotNote, setForgotNote] = useState<string | null>(null);

  function update(field: keyof SignInValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setResult(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const nextErrors = validateSignIn(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setIsSubmitting(true);
    setResult(null);

    const response = await postAuth("/login", {
      email: values.email.trim(),
      password: values.password,
    });

    setIsSubmitting(false);
    setResult(response);

    const serverErrors: FieldErrors<SignInValues> = {};
    if (response.fieldErrors.email) {
      serverErrors.email = response.fieldErrors.email;
    }
    if (response.fieldErrors.password) {
      serverErrors.password = response.fieldErrors.password;
    }
    if (Object.keys(serverErrors).length > 0) {
      setErrors((current) => ({ ...current, ...serverErrors }));
    }
  }

  return (
    <div className="space-y-5">
      <p className="rounded-lg border border-accent/25 bg-accent/[0.06] px-3 py-2.5 text-xs leading-5 text-muted">
        <span className="font-medium text-accent">Demo API.</span> Credentials
        are sent to the local FastAPI demo for validation only; no account or
        session is created.
      </p>

      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        <TextField
          id="signin-email"
          name="email"
          label="Email"
          type="email"
          autoComplete="email"
          inputMode="email"
          placeholder="analyst@company.com"
          value={values.email}
          onChange={(event) => update("email", event.target.value)}
          error={errors.email}
          disabled={isSubmitting}
        />

        <PasswordField
          id="signin-password"
          name="password"
          label="Password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={values.password}
          onChange={(event) => update("password", event.target.value)}
          error={errors.password}
          disabled={isSubmitting}
          labelRight={
            <button
              type="button"
              onClick={() =>
                setForgotNote("Password recovery is not available in this demo.")
              }
              className="rounded text-xs font-medium text-accent hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              Forgot password?
            </button>
          }
        />

        {forgotNote && (
          <p role="status" className="text-xs text-slate-400">
            {forgotNote}
          </p>
        )}

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? (
            <>
              <span
                className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"
                aria-hidden="true"
              />
              Signing in…
            </>
          ) : (
            "Sign in"
          )}
        </Button>
      </form>

      {result && <AuthStatus result={result} />}
    </div>
  );
}
