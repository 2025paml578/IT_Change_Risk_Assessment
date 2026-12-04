#!/bin/bash
set -e

MODEL="${MODEL:-qwen2.5:3b}"
RISK_VERSION="${RISK_VERSION:-1.0.0}"

echo "STEP 1: Golden dataset validation"
python validate_golden_set.py

echo "STEP 2: Prompt token count"
python token_count.py

echo "STEP 3: Unit tests"
python -m unittest discover -s tests -v

echo "STEP 4: Model evaluation"
ollama list | grep -Fq "$MODEL" || {
    echo "Model not installed: $MODEL"
    exit 1
}

python eval/evaluate.py \
  --model "$MODEL" \
  --risk-version "$RISK_VERSION" \
  --case-ids TC01 TC02 TC03

echo "Evaluation completed. Check eval/results/"
