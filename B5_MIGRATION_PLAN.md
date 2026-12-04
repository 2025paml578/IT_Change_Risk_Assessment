# B5 – Model Migration and Deployment Plan

## 1. Objective

This plan describes how the IT Change Risk Assessment System can
migrate from one language model to another while preserving prompt
behaviour, structured output validity, policy compliance, and
decision quality.

The migration approach uses Qwen 2.5 3B as the initial reference
model and considers DeepSeek-R1 1.5B and OpenAI gpt-oss 20B as
alternative models served locally through Ollama.

## 2. Migration Strategy

Migration is performed per prompt rather than assuming that one
model is equally suitable for every task.

The four prompt tasks are:

1. Change information extraction.
2. Change risk classification.
3. Policy validation.
4. Approval recommendation generation.

Each prompt is maintained as a versioned registry artefact.
Model-specific prompt variants can be selected through the
registry's model configuration.

A model migration must not silently change the business rules or
Pydantic output contract.

## 3. Prompt Changes During Migration

When moving a prompt from model X to model Y:

- Review the target model's instruction-following and JSON behaviour.
- Adapt wording only where model compatibility requires it.
- Preserve the prompt's business rules and output schema.
- Record all changes in the prompt changelog.
- Increment the prompt semantic version when its content changes.
- Keep the previous prompt version available for rollback.
- Validate the prompt through the registry before evaluation.

Prompt changes must be evaluated separately from model changes
where possible, so that the source of performance differences
can be understood.

## 4. Regression Gates

A candidate model must pass the following checks before deployment:

| Gate | Acceptance condition |
|---|---|
| Registry compatibility | Prompt loads and renders successfully |
| Schema validity | Output validates against the relevant Pydantic schema |
| Business rules | No critical policy or approval validator violations |
| Golden-set evaluation | Candidate is tested against the same golden cases |
| Task quality | Task-specific metrics are compared with the baseline |
| Reliability | Errors, repair attempts and incomplete outputs are reviewed |
| Performance | Latency and token consumption are measured |

Schema validity alone is not sufficient for acceptance. A model
must also produce correct and evidence-grounded decisions.

Critical approval or policy violations must block deployment.

## 5. Shadow and Canary Deployment

A production implementation should first run the candidate model
in shadow mode.

In shadow mode:
- The existing model continues to produce the operational result.
- The candidate model receives the same request.
- Candidate outputs are logged but do not control approvals.
- Differences in risk classification, policy controls and
  approval recommendations are reviewed.

After successful shadow evaluation, a limited canary rollout can
be performed on a small proportion of eligible requests.

Human approval remains mandatory for high-risk changes during
the evaluation period.

## 6. Rollback Plan

Rollback is triggered if the candidate model causes any of the
following:

- Increased schema validation failures.
- Incorrect policy compliance decisions.
- Unsafe approval recommendations.
- Material deterioration in golden-set task metrics.
- Excessive latency or repeated inference failures.

Rollback procedure:

1. Stop routing new requests to the candidate model.
2. Restore the previous model selection in the configuration.
3. Restore the previous prompt version if prompt changes caused
   the regression.
4. Re-run schema and business-rule validation.
5. Review failed requests and retain the evaluation logs.
6. Document the incident and corrective action.

The previous model and prompt artefacts should remain available
until the new model has passed the agreed acceptance gates.

## 7. Current Experimental Evidence

The project evaluated Qwen 2.5 3B, DeepSeek-R1 1.5B and
gpt-oss 20B using Ollama on an Apple Silicon MacBook Air with
16 GB unified memory.

The available evaluation coverage is uneven:

- DeepSeek-R1 has a 20-case change-extraction run, but downstream
  stages were evaluated only for the case that passed the
  extraction stage.
- Qwen has representative runs on a small subset of cases.
- gpt-oss has a single-case smoke test and showed substantially
  higher inference latency on the available hardware.

The current results are not sufficient to establish a definitive
overall model winner or to justify an automatic production
migration.

A balanced evaluation using the same cases and equivalent prompt
versions is required before a final model-selection decision.

## 8. Recommended Production Approach

Use per-prompt model selection only after sufficient comparative
evidence is collected.

For the current prototype, retain the existing configurable
model registry and use human review for consequential decisions.
Do not allow an LLM output alone to approve a high-risk IT change.

All production deployments should include monitoring for schema
failures, policy violations, task quality, latency, token usage,
model version changes and prompt drift.
