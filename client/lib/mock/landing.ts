export type CapabilityIcon =
  | "search"
  | "history"
  | "report"
  | "shield"
  | "layers"
  | "check";

export type Capability = {
  icon: CapabilityIcon;
  title: string;
  description: string;
};

export const capabilities: Capability[] = [
  {
    icon: "history",
    title: "Unified investigation timeline",
    description:
      "Keep recon, evidence, and decisions in one chronological trail instead of scattered notes.",
  },
  {
    icon: "search",
    title: "Evidence-first triage",
    description:
      "Prioritise what matters with context around each finding, not just a severity label.",
  },
  {
    icon: "report",
    title: "Structured reporting",
    description:
      "Turn investigation output into a clear report that reviewers can follow end to end.",
  },
  {
    icon: "shield",
    title: "Human-in-the-loop review",
    description:
      "Keep a person in control of scope, conclusions, and anything that leaves the workspace.",
  },
  {
    icon: "layers",
    title: "Workspace context",
    description:
      "Group targets, notes, and investigation history around the application you are assessing.",
  },
  {
    icon: "check",
    title: "Audit-ready output",
    description:
      "Preserve the reasoning and evidence behind each conclusion for later review.",
  },
];

export type WorkflowStep = {
  step: string;
  title: string;
  description: string;
};

export const workflowSteps: WorkflowStep[] = [
  {
    step: "01 / Scope",
    title: "Start with context",
    description:
      "Describe the application, the scope, and the question you need to answer.",
  },
  {
    step: "02 / Investigate",
    title: "Follow the evidence",
    description:
      "Review a single timeline of activity, notes, and findings as the investigation develops.",
  },
  {
    step: "03 / Report",
    title: "Ship a clear report",
    description:
      "Turn the investigation into a structured report that is ready for human review.",
  },
];

export const navLinks = [
  { label: "Platform", href: "#platform" },
  { label: "How it works", href: "#how-it-works" },
];
