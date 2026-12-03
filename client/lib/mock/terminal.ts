import type { TerminalEvent } from "@/lib/types";

export const landingTerminalEvents: TerminalEvent[] = [
  {
    id: "land-1",
    kind: "command",
    text: "secureops investigate --target acme-staging.example",
  },
  { id: "land-2", kind: "info", text: "[demo] resolving workspace context..." },
  { id: "land-3", kind: "info", text: "[demo] target profile    acme-staging.example" },
  { id: "land-4", kind: "info", text: "[demo] agent plan        recon -> triage -> report" },
  {
    id: "land-5",
    kind: "warn",
    text: "[demo] agent runtime     not connected in this preview",
  },
  {
    id: "land-6",
    kind: "success",
    text: "[demo] illustration      4 findings ready for review",
  },
  {
    id: "land-7",
    kind: "info",
    text: "[demo] report draft      waiting for human review",
  },
];

export const authTerminalEvents: TerminalEvent[] = [
  { id: "auth-1", kind: "info", text: "[demo] session.state    unauthenticated" },
  { id: "auth-2", kind: "info", text: "[demo] auth.provider    not configured" },
  { id: "auth-3", kind: "info", text: "[demo] workspace.mode   local demo api" },
  { id: "auth-4", kind: "info", text: "[demo] credentials      validated, never stored" },
];

export const activityTerminalEvents: TerminalEvent[] = [
  {
    id: "act-1",
    time: "09:41:02",
    kind: "success",
    text: "[demo] workspace.ready      local session",
  },
  {
    id: "act-2",
    time: "09:41:03",
    kind: "info",
    text: "[demo] investigation.new    INV-1042",
  },
  {
    id: "act-3",
    time: "09:41:04",
    kind: "info",
    text: "[demo] context.loaded       acme-staging.example",
  },
  {
    id: "act-4",
    time: "09:41:05",
    kind: "warn",
    text: "[demo] agent.runtime        not connected",
  },
  {
    id: "act-5",
    time: "09:41:06",
    kind: "info",
    text: "[demo] stream.status        simulated",
  },
  {
    id: "act-6",
    time: "09:41:07",
    kind: "info",
    text: "[demo] user.action          awaiting input",
  },
];
