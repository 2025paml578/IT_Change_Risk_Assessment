
from pathlib import Path
from typing import Optional

import yaml
from jinja2 import Environment, StrictUndefined


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROMPT_DIR = PROJECT_ROOT / "registry" / "prompts"

jinja_env = Environment(
    undefined=StrictUndefined,
    autoescape=False
)


class PromptRegistry:

    def __init__(self, prompt_dir: Path = PROMPT_DIR):
        self.prompt_dir = Path(prompt_dir)

    def _load_file(self, path: Path) -> dict:
        with path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file)

        if not isinstance(data, dict):
            raise ValueError(f"Invalid YAML prompt: {path.name}")

        required = [
            "id",
            "version",
            "owner",
            "description",
            "task_type",
            "input_schema",
            "output_schema",
            "template",
            "model_variants",
            "default_params",
            "changelog",
            "created_at",
        ]

        missing = [key for key in required if key not in data]

        if missing:
            raise ValueError(
                f"{path.name} missing metadata: {missing}"
            )

        return data

    def list_prompts(self) -> list:
        return sorted(self.prompt_dir.glob("*.yaml"))

    def get(
        self,
        prompt_id: str,
        version: Optional[str] = None,
        model: Optional[str] = None,
    ) -> dict:

        matches = []

        for path in self.list_prompts():
            prompt = self._load_file(path)

            if prompt["id"] == prompt_id:
                matches.append(prompt)

        if not matches:
            raise KeyError(f"Prompt not found: {prompt_id}")

        if version is not None:
            matches = [
                p for p in matches
                if p["version"] == version
            ]

        if not matches:
            raise KeyError(
                f"Version {version} not found for {prompt_id}"
            )

        matches.sort(
            key=lambda p: tuple(
                int(part) for part in p["version"].split(".")
            )
        )

        selected = matches[-1]

        if model is not None:
            if model not in selected["model_variants"]:
                raise ValueError(
                    f"Model {model} is not configured for "
                    f"{prompt_id} version {selected['version']}"
                )

        return selected

    def render(
        self,
        prompt_id: str,
        variables: dict,
        version: Optional[str] = None,
        model: Optional[str] = None,
    ) -> str:

        prompt = self.get(
            prompt_id=prompt_id,
            version=version,
            model=model,
        )

        template = jinja_env.from_string(
            prompt["template"]
        )

        return template.render(**variables)
