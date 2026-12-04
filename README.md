# IT Change Risk Assessment System

## 1. Overview

An LLM-based decision-support prototype for assessing proposed
IT changes through four tasks:

1. Change information extraction
2. Risk classification
3. Policy validation
4. Approval recommendation

The project uses versioned YAML prompts, Pydantic v2 schemas,
custom business validators, a synthetic golden dataset and
locally hosted open-weight language models.

This prototype does not replace authorised human approval.

## 2. Technology

- Python 3.11
- Pydantic v2
- PyYAML and Jinja2
- Pandas and tiktoken
- Ollama
- Qwen 2.5 3B
- DeepSeek-R1 1.5B
- OpenAI gpt-oss 20B

Hardware used: Apple Silicon MacBook Air, 16 GB unified memory.

Quantization: Q4_K_M for Qwen and DeepSeek; MXFP4 for gpt-oss.

## 3. Project Structure

- data/: synthetic golden dataset and data statement
- registry/: prompt registry and versioned YAML prompts
- schemas/: Pydantic input/output schemas
- models/: model and hardware configuration
- eval/: evaluator, metrics and evaluation results
- tests/: automated validation tests
- build_golden_set.py: golden dataset builder
- validate_golden_set.py: dataset validation
- token_count.py: prompt token counting
- run_reproducible_eval.sh: reproducible evaluation script

## 4. Setup

Install Python 3.11 and Ollama.

Create the virtual environment:

    python3.11 -m venv .venv
    source .venv/bin/activate

Install dependencies:

    python -m pip install -r requirements.txt

Download models:

    ollama pull qwen2.5:3b
    ollama pull deepseek-r1:1.5b
    ollama pull gpt-oss:20b

Ensure Ollama is running before evaluation.

## 5. Reproduce the Evaluation

From the project root, run:

    bash run_reproducible_eval.sh

The script validates the golden dataset, counts prompt tokens,
runs unit tests and evaluates Qwen on TC01, TC02 and TC03.

To select another model:

    MODEL=deepseek-r1:1.5b bash run_reproducible_eval.sh

    MODEL=gpt-oss:20b bash run_reproducible_eval.sh

The gpt-oss model can be significantly slower on the available
hardware.

## 6. Custom Evaluation

Example:

    python eval/evaluate.py \
      --model qwen2.5:3b \
      --risk-version 1.0.0 \
      --case-ids TC01 TC11 TC13 TC20

For the second risk prompt version:

    python eval/evaluate.py \
      --model deepseek-r1:1.5b \
      --risk-version 1.1.0 \
      --case-ids TC01 TC11

Omitting --case-ids evaluates all available golden cases.
Runtime depends on model performance and pipeline failures.

## 7. Evaluation Outputs

Results are saved in eval/results/ as:

- JSONL: detailed per-stage records
- CSV: tabular evaluation records
- JSON: aggregated metrics

Metrics include schema validity, repair attempts, task accuracy,
latency, token usage and task-specific measures.

The pipeline stops downstream processing when a stage does not
produce a valid output. Evaluation coverage can therefore differ
between prompts and models.

## 8. Experimental Findings

Twenty synthetic golden cases were created and validated.
Nine include edge or adversarial scenarios.

All three model families were tested, but the evaluation coverage
is uneven. DeepSeek completed a 20-case extraction run; Qwen was
tested on representative subsets; gpt-oss received a single-case
smoke test.

The available results do not establish a definitive overall
model winner. A balanced evaluation on identical cases is needed.

Schema validity does not guarantee business correctness.
The prototype is not ready for autonomous production approval.

## 9. Data and AI Use

The project uses synthetic data and local Ollama inference.
See data/DATA_STATEMENT.md.

AI-assisted development was used and is documented in
AI_USE_DECLARATION.md.

## 10. Migration and Reflection

See B5_MIGRATION_PLAN.md for model migration, regression gates
and rollback.

See B6_REFLECTION.md for experimental findings, limitations
and production-readiness assessment.

## 11. Important Limitation

This is an academic decision-support prototype. High-risk IT
changes must remain subject to human review and authorised
organisational approval.
