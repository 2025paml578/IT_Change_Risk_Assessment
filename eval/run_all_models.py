"""Run the full 20-case evaluation for two local models and hosted gpt-oss."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"
MODELS = [
    ("ollama", "qwen2.5:3b"),
    ("ollama", "deepseek-r1:1.5b"),
    ("groq", "gpt-oss:20b"),
]


def run(command):
    subprocess.run(command, cwd=ROOT, check=True)


def latest(provider, model):
    prefix = f"{provider}_{model.replace(':', '_')}_risk_1.0.0_"
    paths = sorted(RESULTS.glob(prefix + "*_summary.json"))
    if not paths:
        return None
    data = json.loads(paths[-1].read_text())
    return {"provider": provider, "model": model,
            "summary_file": str(paths[-1].relative_to(ROOT)),
            "metrics_by_prompt": data.get("metrics_by_prompt", {}),
            "overall_metrics": data.get("overall_metrics", {})}


def main():
    if not os.getenv("GROQ_API_KEY"):
        sys.exit("GROQ_API_KEY missing; export it before running")
    run([sys.executable, "validate_golden_set.py"])
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    completed = []
    for provider, model in MODELS:
        print(f"\n=== Full 20-case run: {provider} / {model} ===", flush=True)
        try:
            run([sys.executable, "eval/evaluate.py", "--provider", provider,
                 "--model", model, "--risk-version", "1.0.0"])
            completed.append((provider, model))
        except subprocess.CalledProcessError as exc:
            print(f"RUN FAILED: {model}: {exc}; saved checkpoints remain available", flush=True)
    comparison = [latest(provider, model) for provider, model in completed]
    RESULTS.mkdir(parents=True, exist_ok=True)
    dest = RESULTS / "three_model_comparison.json"
    dest.write_text(json.dumps(comparison, indent=2))
    print("\nComparison:", dest, flush=True)
    print("Completed:", len(completed), "of", len(MODELS), flush=True)
    if len(completed) != len(MODELS):
        sys.exit(1)


if __name__ == "__main__":
    main()
