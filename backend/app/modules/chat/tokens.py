"""Counts tokens the way the course does: an estimate that needs no model and no internet."""

import re
from collections.abc import Iterable

PER_MESSAGE = 4
PER_REQUEST = 3
_WORD_OR_MARK = re.compile(r"\w+|[^\w\s]")


def count_tokens(text: str) -> int:
    """A quarter of the length of every word, rounded up, and one for every punctuation mark."""
    return sum(-(-len(part) // 4) for part in _WORD_OR_MARK.findall(text))


def count_request_tokens(contents: Iterable[str]) -> int:
    """One request to the model, from the texts of all its messages."""
    return PER_REQUEST + sum(PER_MESSAGE + count_tokens(content) for content in contents)
