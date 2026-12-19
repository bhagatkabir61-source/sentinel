# Module 10 — AI Triage

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M4 | 09 | 11 | FR-50 … FR-54 |

**Folder:** `services/triage/`

## 1. Purpose
Use an LLM to turn an incident's alerts, services, dependency context and recent trends into a short, useful **suggestion**: summary, severity, probable cause, responsible team and next investigation steps. Make it **safe**: structured output, validation, grounding checks, timeouts, cost limits, and a rule-based fallback so incidents never depend on the AI being available.

## 2. What you'll learn
- Prompt and **context design**: what information the model needs, and what it must not get.
- **Structured output** (JSON schema / tool use) and validating it with Pydantic.
- **Grounding checks**: rejecting claims that refer to things not in the incident.
- Why LLM "self-reported confidence" is unreliable, and what to check instead.
- Timeouts, retries, rate limits, cost tracking for external APIs.
- Building a deterministic fallback.

## 3. Scope
**In**
- `triage` worker consuming `incident.opened` / significant `incident.updated` outbox messages.
- Context builder: incident, alerts (rule, value, threshold, times), services + dependency neighbors, owning teams, recent per-minute trends from ClickHouse.
- LLM call with structured output schema; Pydantic validation.
- Grounding validator + rule-based fallback.
- Store result in `incidents.ai_triage` with metadata (model, prompt version, latency, tokens, `source: llm|fallback`), plus a timeline entry.
- Config switch to disable the LLM entirely (forces fallback).

**Out**
- Automatic remediation (out of scope). Auto-applying AI severity (a human decides).

## 4. Design

**Output schema (sketch)**
```json
{
  "summary": "Lab results are delayed at North Campus...",
  "suggested_severity": "high",
  "probable_cause": {
    "service": "lab-result-processor",
    "explanation": "Processing time rose 10x before EHR errors began...",
    "evidence_alert_ids": ["..."]
  },
  "suggested_team": "Lab Systems Team",
  "next_steps": ["Check lab-result-processor queue consumers", "..."],
  "uncertainties": ["No infra metrics available for the LIS host"]
}
```

**Validation pipeline**
```
LLM response → schema valid? → evidence_alert_ids ⊆ incident alerts?
             → probable_cause.service ∈ incident services (or their dependencies)?
             → suggested_team ∈ tenant teams?
   all pass → store (source=llm)
   any fail / timeout / API error → fallback (source=fallback, reason recorded)
```

**Fallback:** template summary from root-candidate alert + affected services; severity = max alert severity; team = owner of root-candidate service; next steps = per-rule static runbook hints.

**When to triage:** on incident open, and when an incident gains a new root candidate or its severity rises — not on every alert (cost and noise control). Debounce: wait ~30–60 s after opening so the cascade's first alerts are included.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| AI is advisory, stored separately | Hypothesis, not fact (PDF). Humans stay in control. | Overwrite incident severity/owner with AI output. |
| Grounding checks instead of model "confidence" | Verifiable against our own data. | Asking the model for a 0–1 confidence score. |
| Always have a fallback | Incident flow must work with the LLM down (NFR-09). | Blocking until the LLM answers. |
| Only operational metadata in prompts | No PHI exists, and we keep it that way. | Sending raw payloads blindly. |
| Version prompts (`prompt_version`) | Compare outputs as prompts change. | Editing prompt strings in place. |

**Open (resolve at pre-dev)**
- Exact Claude model and structured-output mechanism (decide with current API docs at pre-dev).
- Max tokens / timeout / monthly budget guard.
- Evaluation: a small "golden set" of scenario incidents with expected cause, scored after each prompt change.

## 6. Deliverables
- `triage` service, context builder, prompt (versioned file), validator, fallback, evaluation script.

## 7. Acceptance criteria
- [ ] LIS cascade incident gets a triage whose probable cause is `lab-result-processor` and cites the real alert IDs.
- [ ] A response referencing a non-existent alert/service is rejected → fallback used, reason recorded.
- [ ] With the LLM disabled or unreachable, every incident still gets a fallback triage within the timeout.
- [ ] Triage is not re-run on every new symptom alert (verified by counting LLM calls in a scenario).
- [ ] Tokens, latency and cost per call are logged.
- [ ] Prompt contains no fields outside the allowed context list (test).

## 8. Break-it exercises
- Remove dependency context from the prompt — does the probable cause get worse on the cascade scenario?
- Feed a deliberately misleading alert ordering — does grounding catch a wrong claim?
- Set the timeout to 1 ms — confirm the fallback path and that nothing blocks.

## 9. Contract for later modules
- `incidents.ai_triage` (labelled `llm` or `fallback`) is included in notifications (11).
