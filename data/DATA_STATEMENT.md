# Data Handling and Data Provenance Statement

## 1. Project Use Case

This project implements an IT Change Risk Assessment System for a
simulated organisational IT change-management process.

The system evaluates proposed IT changes by extracting change
information, classifying risk, validating policy controls, and
generating approval recommendations.

## 2. Data Sources and Provenance

The project uses a synthetic dataset created specifically for this
academic assignment.

- Total golden test cases: 20.
- Cases are manually curated to represent realistic IT change
  management situations.
- Scenarios include routine changes, high-risk production changes,
  incomplete requests, ambiguous information, contradictory
  statements, and adversarial or prompt-injection inputs.
- Expected outputs are manually defined using the project's
  business rules and validated against the Pydantic schemas.
- The dataset is not presented as real organisational incident,
  change-management, or employee data.

## 3. Personal and Confidential Information

No real employee names, email addresses, account identifiers,
customer records, credentials, or confidential organisational
information are intentionally included in the synthetic dataset.

The test cases use fictional or generic system and business
descriptions. No production data was required for this prototype.

## 4. Data Processing

The evaluation framework passes the synthetic test inputs to
locally hosted language models through Ollama.

The models evaluated are:

- Qwen 2.5 3B
- DeepSeek-R1 1.5B
- OpenAI gpt-oss 20B

Model outputs are validated against Pydantic schemas. Evaluation
records include model responses, validation outcomes, task metrics,
latency, token counts, and error information.

## 5. Storage and Access

The dataset, prompt templates, model configuration, and evaluation
outputs are stored within the project directory.

The prototype uses local model inference through Ollama. No
external production database or organisational information system
is connected.

Evaluation logs should be treated as project artefacts and should
not be populated with real confidential or personal information.

## 6. Limitations

The synthetic dataset provides controlled test coverage but does
not establish performance on real organisational change requests.

The test cases and expected outputs are manually curated and may
not represent every organisation's change-management policies.

Before production use, the organisation would need to approve the
data sources, retention rules, access controls, privacy safeguards,
and applicable change-management policies.

## 7. Data Handling Conclusion

This academic prototype uses synthetic data and locally executed
model inference. It does not require real employee, customer, or
confidential organisational records. Its results should be
interpreted as experimental evidence from a simulated use case,
not as proof of production readiness.
