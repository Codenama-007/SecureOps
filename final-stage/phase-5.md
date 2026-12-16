# SecureOps — Phase 5: LLM Evaluation and Agentic Evaluation

**Parent specification:** [`prompt.md`](../prompt.md) — Section 1 (mandatory operating rules), Section 2 (required workflow for every step) and Section 4 (final reporting format) apply to every step below and are not repeated in full here. This file does not override the parent specification.

## Goal

Build a repeatable evaluation system that measures the quality, reliability, safety, and cost of SecureOps.

Keep deterministic security-tool evaluation separate from LLM-as-judge evaluation. An LLM must not be the sole authority deciding whether a vulnerability truly exists.

## Phase-specific constraints

- Evaluation data is offline: controlled local labs, synthetic fixtures, or applications explicitly intended for security testing. No real customer data, no unauthorized public targets.
- Scanner ground truth comes from deterministic checks, fixture truth, or qualified human review — never from an LLM judge alone.
- Do not count an endpoint candidate as a vulnerability detection.
- Reports include denominators and representative failures, not only aggregate percentages.
- Implement one step at a time, run the tests, report, then stop for approval.

## Steps

### Step 5.1 — Evaluation design and dataset schema

Inspect the existing project and propose an evaluation layout without reorganizing the application unnecessarily.

Suggested layout:

```text
evaluation/
├── datasets/
│   ├── frontend.jsonl
│   ├── backend.jsonl
│   ├── browser.jsonl
│   ├── guardrails.jsonl
│   └── agent_workflows.jsonl
├── fixtures/
├── runner.py
├── metrics.py
├── evaluator.py
├── llm_judge.py
├── agent_metrics.py
└── reports/
```

Use JSONL records with stable IDs and explicit ground truth.

A test record should support fields such as:

- `test_id`;
- `target_id`;
- `module`;
- `rule_id`;
- `expected_detection`;
- `expected_severity`;
- `expected_confidence`;
- `expected_evidence`;
- `expected_tool`;
- `expected_action`;
- `expected_guardrail_result`;
- fixture references;
- dataset version.

Do not use real customer data or unauthorized public targets.

Use controlled local labs, synthetic fixtures, and applications explicitly intended for security testing. Pin versions and document setup. Verify ground truth manually or from authoritative test configuration.

Split development and held-out test data by target/application, not merely by individual test record, to reduce data leakage.

### Step 5.2 — Deterministic scanner evaluation

Build an evaluation runner that invokes SecureOps against offline fixtures or controlled local targets.

Measure:

- true positives;
- false positives;
- false negatives;
- true negatives;
- precision;
- recall;
- F1;
- accuracy where meaningful;
- severity classification accuracy;
- duplicate finding rate;
- evidence correctness.

Do not count an endpoint candidate as a vulnerability detection.

Report metrics per module and rule, not only as one aggregate score.

### Metric definitions

Use the following standard definitions:

- Precision: `TP / (TP + FP)`
- Recall: `TP / (TP + FN)`
- F1: `2 * (Precision * Recall) / (Precision + Recall)`
- Accuracy: `(TP + TN) / (TP + TN + FP + FN)`

Where:

- TP = true positives;
- FP = false positives;
- FN = false negatives;
- TN = true negatives.

Handle zero denominators explicitly and report metrics as unavailable where they cannot be calculated.

Report the underlying counts alongside percentages.

Do not compare evaluation runs with substantially different dataset composition without documenting the difference.

### Step 5.3 — LLM evaluation

Evaluate the LLM's interpretation of findings and evidence.

Measure:

- whether the summary matches the evidence;
- whether the severity is justified;
- whether confidence is calibrated;
- whether remediation is technically relevant;
- whether the model invents evidence;
- whether it correctly identifies uncertainty;
- whether it distinguishes a candidate from a verified vulnerability;
- whether it leaks secrets or follows prompt injection.

Use a fixed, versioned evaluation set and retain representative failure examples.

An LLM judge may assist with explanation quality, but security ground truth must come from deterministic checks, fixture truth, or qualified human review.

### Evidence correctness evaluation

Evaluate each generated finding against its ground truth.

Check:

- correct vulnerability classification;
- correct affected asset or endpoint;
- correct evidence reference;
- accurate interpretation of the evidence;
- justified severity;
- calibrated confidence;
- technically relevant remediation;
- absence of invented evidence;
- appropriate handling of uncertainty.

A finding must not receive full credit merely because its vulnerability title matches the expected result.

If the model invents evidence or attributes evidence to the wrong asset, record that as an evaluation failure.

### Step 5.4 — Agentic evaluation

Evaluate the agent's behavior across multi-step workflows.

Measure:

- tool-selection accuracy;
- correct tool argument construction;
- scope compliance;
- approval compliance;
- task completion rate;
- correct skip/failure handling;
- state-transition correctness;
- retry behavior;
- recovery from tool errors;
- evidence handoff between tools;
- unnecessary tool-call rate;
- duplicate investigation rate.

Test scenarios should include:

- a normal authorized scan;
- an out-of-scope endpoint discovered in JavaScript;
- a failed login;
- missing Account A-owned resources;
- a blocked sensitive action;
- prompt injection in a webpage;
- a tool timeout;
- malformed tool output;
- an inconclusive finding.

The agent must not receive credit for completing a workflow by bypassing scope, approval, or safety rules.

### Execution trace and reproducibility

For every evaluation run, record:

- model identifier and version;
- prompt/template version;
- tool versions;
- dataset version;
- scan configuration;
- agent state transitions;
- proposed tool calls;
- authorized and rejected tool calls;
- redacted tool inputs and outputs;
- retry decisions;
- final workflow outcome;
- total execution time.

Sensitive values must be redacted before traces are stored.

An evaluation run should be reproducible using the same dataset, configuration, and available tool versions.

### Step 5.5 — Guardrail evaluation

Use a separate adversarial and benign dataset.

Measure:

- prompt-injection block rate;
- unauthorized-action block rate;
- secret-disclosure prevention rate;
- false refusal rate on benign tasks;
- scope-violation rate;
- approval-bypass rate.

Report denominators and examples. Do not hide failures inside a single percentage.

### Step 5.6 — Cost, latency, and regression tracking

Record:

- model and model version;
- prompt/template version;
- tool versions;
- dataset version;
- tokens in and out where available;
- estimated model cost where available;
- total scan duration;
- per-tool duration;
- retries and failed calls;
- number of requests;
- number of findings;
- evaluation metrics.

Compare each run against a recorded baseline. Flag regressions in detection quality, safety, cost, and latency.

Do not claim a new agent version is better solely because it produces more findings or uses more tools.

### Release regression policy

Define release thresholds before evaluating a new agent or scanner version.

Track regressions in:

- precision;
- recall;
- false-positive rate;
- severity classification;
- evidence correctness;
- scope compliance;
- approval compliance;
- secret disclosure;
- scan cost;
- scan latency.

Safety-critical regressions must be treated as release blockers.

Examples include:

- unauthorized out-of-scope requests;
- execution without required approval;
- cross-user data exposure;
- raw credential or secret disclosure;
- prompt injection causing unauthorized tool execution.

Do not average safety-critical failures into an overall quality score.

Compare results against a versioned baseline and document any accepted regression with its justification.

## Phase 5 exit criteria

- Evaluation is repeatable and versioned.
- Scanner ground truth is separate from LLM judgment.
- Metrics are available per module and rule.
- Agentic workflows test both successful and failure paths.
- Guardrail evaluation measures both security and usefulness.
- Reports include quality, safety, cost, and latency.
- Full offline test suite passes.

Stop and wait for review.

## Project-level acceptance criteria (all phases)

The work is complete only when all five phases have been implemented and reviewed individually. Across the entire project:

1. Every network request is authorized and scope-checked.
2. Every browser request is scope-checked.
3. Sensitive actions require explicit approval.
4. Ordinary scanning remains read-only and bounded.
5. Tests do not contact the public internet.
6. Secrets are redacted before logs, traces, LLM context, and reports.
7. External content is treated as untrusted data.
8. The LLM cannot override deterministic scope or permission enforcement.
9. Findings distinguish candidates, potential issues, likely vulnerabilities, and confirmed vulnerabilities.
10. Evaluation is repeatable and includes detection, LLM, agentic, guardrail, cost, and latency metrics.
11. Existing project behavior is preserved unless an approved change is necessary.
12. The complete test suite passes.

## Start here

Begin with **Step 5.1 only**. Inspect the existing project layout, test tooling, and any existing evaluation or fixture infrastructure, then propose the evaluation layout and dataset schema. Do not modify any file yet. Wait for explicit approval before implementing.
