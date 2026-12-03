export type TerminalEventKind = "command" | "info" | "success" | "warn" | "error";

export type TerminalEvent = {
  id: string;
  kind: TerminalEventKind;
  text: string;
  time?: string;
};

export type TerminalStatus = "idle" | "active" | "success" | "warn" | "demo";

export type ChatMessage = {
  id: string;
  role: "user" | "system";
  content: string;
  time: string;
};

export type SignInValues = {
  email: string;
  password: string;
};

export type SignUpValues = {
  fullName: string;
  email: string;
  password: string;
  confirmPassword: string;
};

export type FieldErrors<T> = Partial<Record<keyof T, string>>;

export type PasswordStrengthLabel = "Very weak" | "Weak" | "Fair" | "Good" | "Strong";

export type PasswordStrength = {
  score: 0 | 1 | 2 | 3 | 4;
  label: PasswordStrengthLabel;
};
