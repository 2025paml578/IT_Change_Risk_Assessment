# IT Change Risk Assessment System

## 1. Overview

An LLM-based decision-support prototype for assessing proposed IT changes through four tasks:

1. Change information extraction
2. Risk classification
3. Policy validation
4. Approval recommendation

The project uses versioned YAML prompts, Pydantic v2 schemas, custom business validators, a synthetic golden dataset and open-weight language models.

This prototype does not replace authorised human approval.

## 2. Technology

- Python 3.11
- Pydantic v2
- PyYAML and Jinja2
- Pandas and tiktoken
- Ollama
- Qwen 2.5 3B
- DeepSeek-R1 1.5B
- OpenAI gpt-oss 20B (local Ollama and hosted GroqCloud evaluation)

Hardware used for local evaluation: Apple Silicon MacBook Air, 16 GB unified memory.

Quantization: Q4_K_M for Qwen and DeepSeek; MXFP4 for gpt-oss.

## 3. Project Structure

- `data/`: synthetic golden dataset and data statement
- `registry/`: prompt registry and versioned YAML prompts
- `schemas/`: Pydantic input/output schemas
- `models/`: model and hardware configuration
- `eval/`: evaluator, metrics and evaluation results
- `tests/`: automated validation tests
- `build_golden_set.py`: golden dataset builder
- `validate_golden_set.py`: dataset validation
- `token_count.py`: prompt token counting
- `run_reproducible_eval.sh`: reproducible quick evaluation script

## 4. Setup

Install Python 3.11 and Ollama.

Create and activate a virtual environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Download the local models:

```bash
ollama pull qwen2.5:3b
ollama pull deepseek-r1:1.5b
ollama pull gpt-oss:20b
```

Ensure Ollama is running before local evaluation.

### GroqCloud setup for hosted gpt-oss evaluation

The hosted evaluation uses GroqCloud and requires an API key created by the evaluator at:

https://console.groq.com/keys

Set the key in the shell before running hosted evaluation.

macOS / Linux:

```bash
export GROQ_API_KEY="your_own_groq_api_key"
```

Windows PowerShell:

```powershell
$env:GROQ_API_KEY="your_own_groq_api_key"
```

Each evaluator must use their own API key. Never commit an API key, `.env` file containing a real key, or other credentials to the repository.

## 5. Reproduce the Quick Evaluation

From the project root, run:

```bash
bash run_reproducible_eval.sh
```

The script validates the golden dataset, counts prompt tokens, runs unit tests and evaluates Qwen on TC01, TC02 and TC03. This is a quick smoke test, not the full benchmark.

To select another locally hosted model:

```bash
MODEL=deepseek-r1:1.5b bash run_reproducible_eval.sh
MODEL=gpt-oss:20b bash run_reproducible_eval.sh
```

The gpt-oss model can be significantly slower on the available hardware.

## 6. Custom Evaluation

Example using local Qwen:

```bash
python eval/evaluate.py \
  --provider ollama \
  --model qwen2.5:3b \
  --risk-version 1.0.0 \
  --case-ids TC01 TC11 TC13 TC20
```

For the second risk prompt version using local DeepSeek:

```bash
python eval/evaluate.py \
  --provider ollama \
  --model deepseek-r1:1.5b \
  --risk-version 1.1.0 \
  --case-ids TC01 TC11
```

For hosted gpt-oss through GroqCloud:

```bash
python eval/evaluate.py \
  --provider groq \
  --model gpt-oss:20b \
  --risk-version 1.0.0 \
  --case-ids TC01 TC02 TC03
```

Omitting `--case-ids` evaluates all available golden cases for the selected model, subject to successful execution and provider limits.

## 7. Full Three-Model Evaluation

With Ollama running, the Qwen and DeepSeek models installed, and `GROQ_API_KEY` securely exported in the shell, run:

```bash
python eval/run_all_models.py
```

The runner is intended to execute the 20-case golden evaluation across the configured local Qwen 2.5 3B and DeepSeek-R1 1.5B models and hosted gpt-oss 20B through GroqCloud. Each case proceeds through the four stages only while upstream processing produces valid outputs.

**Important:** This is a long-running benchmark. GroqCloud request and token quotas can interrupt hosted evaluation. The runner does not automatically resume an interrupted run; rerunning it starts another evaluation. Check the generated per-model result files and summaries to determine actual case and stage coverage. Do not interpret missing stages or API-error records as model predictions.

The full runner may repeat the local evaluations as well as the hosted evaluation. If you only need a specific model or a small subset of cases, use the individual commands in Section 6.

## 8. Evaluation Outputs

Results are saved in `eval/results/` as:

- JSONL: detailed per-stage records
- CSV: tabular evaluation records
- JSON: aggregated metrics and summaries

The evaluation metrics include schema validity, repair attempts, task accuracy, latency, token usage and task-specific measures.

The pipeline stops downstream processing when a stage does not produce a valid output. Evaluation coverage can therefore differ between prompts and models. API errors and rate-limit failures must be distinguished from model-generated invalid outputs.

## 9. Experimental Findings

Twenty synthetic golden cases were created and validated. Nine include edge or adversarial scenarios.

The three model families were evaluated, although evaluation coverage was not identical. DeepSeek completed a 20-case extraction run; Qwen was tested on representative subsets; hosted gpt-oss evaluation progressed through 15 complete cases, with subsequent cases partially interrupted by GroqCloud daily token quota limits.

Among the models evaluated, GPT-oss 20B through GroqCloud demonstrated the most promising observed performance and is considered the preferred candidate for this prototype. Its results were encouraging particularly in structured risk classification and policy validation. Qwen 2.5 3B and DeepSeek-R1 1.5B provided useful baseline results but showed limitations in consistency across the end-to-end pipeline.

This preference is a conclusion based on the observed experimental results, not a definitive statistical ranking: model coverage was uneven and GroqCloud quota limits prevented a complete balanced comparison across all 20 cases. A controlled evaluation using identical cases and prompt versions would be required to confirm the ranking.

Schema validity does not guarantee business correctness. The prototype is not ready for autonomous production approval.

## 10. Data and AI Use

The project uses synthetic data. Inference can be performed locally through Ollama or, for hosted gpt-oss evaluation, through GroqCloud.

See `data/DATA_STATEMENT.md`.

AI-assisted development was used and is documented in `AI_USE_DECLARATION.md`.

## 11. Migration and Reflection

See `B5_MIGRATION_PLAN.md` for model migration, regression gates and rollback.

See `B6_REFLECTION.md` for experimental findings, limitations and production-readiness assessment.

## 12. Important Limitation

This is an academic decision-support prototype. High-risk IT changes must remain subject to human review and authorised organisational approval.
