# B6 – Critical Reflection and Production Readiness

## 1. What Worked Well

The project successfully implements a structured IT Change Risk
Assessment workflow using four distinct prompt tasks:

1. Change information extraction.
2. Change risk classification.
3. Policy validation.
4. Approval recommendation generation.

A central prompt registry provides versioned prompt artefacts,
metadata, model variants and prompt rendering.

Pydantic v2 schemas provide explicit input and output contracts.
Custom validators enforce important business constraints, including
risk score consistency, policy control completeness and approval
restrictions.

The synthetic golden dataset contains 20 validated test cases,
including edge cases and adversarial inputs.

The evaluation framework records schema validity, repair attempts,
task-specific metrics, latency and token usage.

## 2. What Did Not Work as Expected

The experiments showed that valid JSON does not necessarily mean
a correct business decision.

Some model responses were structurally valid but contained
incorrect classifications, unsupported assumptions or incomplete
policy evidence.

The smaller models sometimes returned unexpected nested
structures, incorrect field types or values outside the required
schema constraints.

The deterministic normalisation and model-repair mechanisms
improved the ability to process some responses, but they did not
consistently correct semantic errors.

The policy-validation experiments highlighted an important risk:
a model may treat a statement in a change request as sufficient
evidence that a control has been completed, even when the request
does not provide adequate supporting information.

## 3. Model Comparison Findings

Three model families were tested locally through Ollama:

- Qwen 2.5 3B.
- DeepSeek-R1 1.5B.
- OpenAI gpt-oss 20B.

The available experiments are not a balanced full comparison.

DeepSeek-R1 completed a 20-case extraction evaluation, but
downstream stages were reached only for the case that passed
extraction.

Qwen was evaluated on representative subsets. Its three-case
run after the extractor prompt correction showed schema-valid
extraction outputs, but extraction task accuracy remained zero
under the implemented evaluation criteria.

gpt-oss produced a correct risk classification on the single
latest smoke-test case, but its policy output failed schema
validation. Its inference time was substantially higher on the
available 16 GB Apple Silicon machine.

These results demonstrate that model size alone does not
guarantee better task performance. Prompt compatibility,
structured-output reliability, business-rule adherence and
hardware constraints all influence suitability.

The available evidence is insufficient to declare one model
the overall winner.

## 4. Evaluation Limitations

The evaluation uses a manually curated synthetic dataset of
20 cases. It provides controlled test coverage but cannot
represent the full diversity of real organisational change
requests.

The pipeline stops when a stage produces no valid output.
Consequently, downstream evaluation counts differ between runs.

The model comparison is also uneven in case coverage and
prompt execution. The reported metrics must therefore be
interpreted within their actual sample sizes.

The extraction text similarity metric uses simple token overlap.
It is not a semantic similarity measure. The task-correct
thresholds and field comparisons are project-defined evaluation
rules rather than externally validated industry standards.

The current automated unit tests focus on policy validation.
Broader automated tests are needed for registry behaviour,
all schemas, evaluation metrics and model integration.

## 5. Production Readiness Assessment

The prototype is not ready for autonomous production use.

Before production deployment, the following improvements are
required:

- Evaluate all prompts independently against the same test cases.
- Expand the golden dataset with reviewed organisational examples.
- Improve evidence-grounded policy validation.
- Add broader automated tests and regression checks.
- Introduce human review and approval for consequential decisions.
- Add authentication, access control and audit-log protection.
- Monitor model and prompt versions, schema failures and drift.
- Establish data retention, privacy and security controls.
- Validate performance on representative production hardware.

The system should be treated as a decision-support prototype.
It must not independently approve high-risk IT changes.

## 6. Future Improvements

Future work should include:

1. Independent evaluation of every prompt using ground-truth
   intermediate inputs, so one stage's failure does not prevent
   measurement of another.
2. A larger and more diverse golden dataset.
3. More robust field-level extraction and semantic evaluation.
4. Stronger evidence requirements for policy-control decisions.
5. Balanced cross-model benchmarking using identical cases.
6. Human-in-the-loop review and an auditable approval workflow.
7. Monitoring for model drift, prompt changes and policy updates.

## 7. Overall Reflection

The project demonstrates how prompt engineering, versioned
registries, Pydantic validation and evaluation metrics can be
combined to build a structured LLM-based decision-support
prototype.

The most important finding is that schema validity and business
correctness are separate requirements. Reliable deployment
requires both, together with evidence grounding, human oversight,
repeatable evaluation and operational monitoring.
