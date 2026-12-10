"""Nomes e locais com o modelo pequeno de português, carregado uma vez."""

from __future__ import annotations

_nlp = None
_failed = False

_KIND = {"PER": "pessoa", "LOC": "local", "GPE": "local", "ORG": "organizacao"}


def model_missing() -> bool:
    return _failed


def find_entities(text: str, enabled: frozenset | set, blocked: list[tuple[int, int]]) -> list:
    from anonimizer.detect import Hit, LABELS, _PRIORITY

    nlp = _model()
    if nlp is None or not text.strip():
        return []
    if len(text) > nlp.max_length:
        nlp.max_length = len(text) + 100
    found = []
    for ent in nlp(text).ents:
        kind = _KIND.get(ent.label_)
        if kind is None or kind not in enabled:
            continue
        value = ent.text.strip()
        if len(value) < 2 or value.isdigit():
            continue
        if any(ent.start_char < end and ent.end_char > start for start, end in blocked):
            continue
        found.append(Hit(ent.start_char, ent.end_char, LABELS[kind], _PRIORITY[kind]))
    return found


def _model():
    global _nlp, _failed
    if _failed:
        return None
    if _nlp is not None:
        return _nlp
    try:
        import spacy

        _nlp = spacy.load("pt_core_news_sm")
        for pipe in ("parser", "lemmatizer", "attribute_ruler"):
            if pipe in _nlp.pipe_names:
                _nlp.disable_pipe(pipe)
    except Exception:
        _failed = True
        _nlp = None
    return _nlp
