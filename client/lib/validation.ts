import type {
  FieldErrors,
  PasswordStrength,
  PasswordStrengthLabel,
  SignInValues,
  SignUpValues,
} from "@/lib/types";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PASSWORD_MIN_LENGTH = 8;
const PASSWORD_MAX_LENGTH = 128;

export function validateEmail(value: string): string | undefined {
  const email = value.trim();

  if (!email) return "Email is required.";
  if (email.length > 254) return "Email must be 254 characters or fewer.";
  if (!EMAIL_PATTERN.test(email)) return "Enter a valid email address.";

  return undefined;
}

export function validateSignIn(values: SignInValues): FieldErrors<SignInValues> {
  const errors: FieldErrors<SignInValues> = {};
  const emailError = validateEmail(values.email);

  if (emailError) errors.email = emailError;
  if (!values.password) errors.password = "Password is required.";
  else if (values.password.length > PASSWORD_MAX_LENGTH) {
    errors.password = `Password must be ${PASSWORD_MAX_LENGTH} characters or fewer.`;
  }

  return errors;
}

export function validateSignUp(values: SignUpValues): FieldErrors<SignUpValues> {
  const errors: FieldErrors<SignUpValues> = {};
  const name = values.fullName.trim();
  const emailError = validateEmail(values.email);

  if (!name) errors.fullName = "Full name is required.";
  else if (name.length < 2) errors.fullName = "Enter at least 2 characters.";
  else if (name.length > 80) errors.fullName = "Full name must be 80 characters or fewer.";

  if (emailError) errors.email = emailError;

  if (!values.password) errors.password = "Password is required.";
  else if (values.password.length < PASSWORD_MIN_LENGTH) {
    errors.password = `Use at least ${PASSWORD_MIN_LENGTH} characters.`;
  } else if (values.password.length > PASSWORD_MAX_LENGTH) {
    errors.password = `Password must be ${PASSWORD_MAX_LENGTH} characters or fewer.`;
  }

  if (!values.confirmPassword) errors.confirmPassword = "Confirm your password.";
  else if (values.confirmPassword !== values.password) {
    errors.confirmPassword = "Passwords do not match.";
  }

  return errors;
}

export function getPasswordStrength(password: string): PasswordStrength {
  const rawScore = [
    password.length >= PASSWORD_MIN_LENGTH,
    password.length >= 12,
    /[a-z]/.test(password) && /[A-Z]/.test(password),
    /\d/.test(password),
    /[^A-Za-z0-9]/.test(password),
  ].filter(Boolean).length;

  const score = Math.min(4, rawScore) as PasswordStrength["score"];
  const labels: PasswordStrengthLabel[] = ["Very weak", "Weak", "Fair", "Good", "Strong"];

  return { score, label: labels[score] };
}
