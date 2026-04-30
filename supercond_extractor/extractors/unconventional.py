import re

UNCONVENTIONAL_RE = re.compile(r"\b(antiferromagnet|mott\s+insulator)\b", re.I)


def extract_unconventional(text: str) -> bool:
    return bool(UNCONVENTIONAL_RE.search(text))
