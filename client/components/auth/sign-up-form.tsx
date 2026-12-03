"use client";

import { useState, type FormEvent } from "react";
import { AuthStatus } from "@/components/auth/auth-status";
import { PasswordField } from "@/components/auth/password-field";
import { PasswordStrength } from "@/components/auth/password-strength";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { postAuth, type AuthApiResult } from "@/lib/api";
import type { FieldErrors, SignUpValues } from "@/lib/types";
import { validateSignUp } from "@/lib/validation";

const initialValues: SignUpValues = {
  fullName: "",
  email: "",
  password: "",
  confirmPassword: "",
};

export function SignUpForm() {
  const [values, setValues] = useState<SignUpValues>(initialValues);
  const [errors, setErrors] = useState<FieldErrors<SignUpValues>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [result, setResult] = useState<AuthApiResult | null>(null);

  function update<K extends keyof SignUpValues>(
    field: K,
    value: SignUpValues[K],
  ) {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setResult(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const nextErrors = validateSignUp(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setIsSubmitting(true);
    setResult(null);

    const response = await postAuth("/register", {
      full_name: values.fullName.trim(),
      email: values.email.trim(),
      password: values.password,
      confirm_password: values.confirmPassword,
    });

    setIsSubmitting(false);
    setResult(response);

    const serverErrors: FieldErrors<SignUpValues> = {};
    if (response.fieldErrors.full_name) {
      serverErrors.fullName = response.fieldErrors.full_name;
    }
    if (response.fieldErrors.email) {
      serverErrors.email = response.fieldErrors.email;
    }
    if (response.fieldErrors.password) {
      serverErrors.password = response.fieldErrors.password;
    }
    if (response.fieldErrors.confirm_password) {
      serverErrors.confirmPassword = response.fieldErrors.confirm_password;
    }
    if (Object.keys(serverErrors).length > 0) {
      setErrors((current) => ({ ...current, ...serverErrors }));
    }
  }

  return (
    <div className="space-y-5">
      <p className="rounded-lg border border-accent/25 bg-accent/[0.06] px-3 py-2.5 text-xs leading-5 text-muted">
        <span className="font-medium text-accent">Demo API.</span> Registration
        details are sent to the local FastAPI demo for validation only; no
        account is created and no data is stored.
      </p>

      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        <TextField
          id="signup-name"
          name="name"
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Alex Morgan"
          value={values.fullName}
          onChange={(event) => update("fullName", event.target.value)}
          error={errors.fullName}
          disabled={isSubmitting}
        />

        <TextField
          id="signup-email"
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

        <div className="space-y-2">
          <PasswordField
            id="signup-password"
            name="password"
            label="Password"
            autoComplete="new-password"
            placeholder="At least 8 characters"
            value={values.password}
            onChange={(event) => update("password", event.target.value)}
            error={errors.password}
            disabled={isSubmitting}
          />
          <PasswordStrength password={values.password} />
        </div>

        <PasswordField
          id="signup-confirm-password"
          name="confirmPassword"
          label="Confirm password"
          autoComplete="new-password"
          placeholder="Repeat your password"
          value={values.confirmPassword}
          onChange={(event) => update("confirmPassword", event.target.value)}
          error={errors.confirmPassword}
          disabled={isSubmitting}
        />

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? (
            <>
              <span
                className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"
                aria-hidden="true"
              />
              Creating account…
            </>
          ) : (
            "Create account"
          )}
        </Button>
      </form>

      {result && <AuthStatus result={result} />}
    </div>
  );
}
