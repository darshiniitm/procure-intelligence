from pathlib import Path

_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str) -> tuple[str, str]:
    """Return (prompt_text, prompt_version). Files start with `version: <id>` then `---`."""
    raw = (_DIR / f"{name}.md").read_text()
    header, _, body = raw.partition("\n---\n")
    if not header.startswith("version:"):
        raise ValueError(f"prompt {name} is missing a version header")
    return body.strip(), header.removeprefix("version:").strip()
