
from pathlib import Path
import yaml
import tiktoken

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent
PROMPT_DIR = PROJECT_ROOT / "registry" / "prompts"

# Tokenizer
encoding = tiktoken.get_encoding("cl100k_base")

total_tokens = 0
prompt_count = 0
all_passed = True

print("\nPROMPT TOKEN COUNT REPORT")
print("=" * 70)

for path in sorted(PROMPT_DIR.glob("*.yaml")):

    with path.open("r", encoding="utf-8") as file:
        prompt = yaml.safe_load(file)

    # Count only the actual prompt template.
    # Metadata and YAML formatting are excluded.
    template = prompt["template"]

    token_count = len(encoding.encode(template))

    prompt_count += 1
    total_tokens += token_count

    status = "PASS" if token_count >= 500 else "FAIL"

    if token_count < 500:
        all_passed = False

    print(
        f"{prompt['id']} | "
        f"Version {prompt['version']} | "
        f"{token_count:,} tokens | {status}"
    )

print("=" * 70)
print(f"Total prompt files: {prompt_count}")
print(f"Combined template tokens: {total_tokens:,}")

if prompt_count < 4:
    print("FAIL: Minimum four prompt files required.")
    all_passed = False

if total_tokens < 4000:
    print("FAIL: Combined prompt tokens are below 4,000.")
    all_passed = False

if all_passed:
    print("\nPASS: Minimum prompt count, individual token count,")
    print("and combined token requirement satisfied.")
else:
    print("\nACTION REQUIRED: Prompt token requirements not met.")

print("\nNote: Counts use the cl100k_base tokenizer.")
print("The assignment's meaningful-content requirement still")
print("requires human review; token count alone does not prove it.")

