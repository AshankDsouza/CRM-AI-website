import re


def clean_output(text: str, max_chars: int = 2000) -> str:
    """Tidy a model's plain-text answer: drop stray markdown, unescape $, put "Next step:" on its own line."""
    text = re.sub(r"\*\*|__|`", "", text)
    text = text.replace("\\$", "$")  # some models escape dollar signs
    text = re.sub(r"\s*\b(Next step:)", r"\n\1", text, count=1, flags=re.IGNORECASE)
    lines = [re.sub(r"^\s*(?:#+|[-*•])\s*", "", line).rstrip() for line in text.strip().splitlines()]
    text = "\n".join(line for line in lines if line)
    return text if len(text) <= max_chars else text[: max_chars - 1].rstrip() + "…"
