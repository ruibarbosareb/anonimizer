"""Nomes e locais. Português e inglês pelo modelo; outras línguas latinas por nomes próprios."""

from __future__ import annotations

import re

_MODELS = ("pt_core_news_sm", "en_core_web_sm")
_nlps = None
_failed = False

_KIND = {"PER": "pessoa", "PERSON": "pessoa", "LOC": "local", "GPE": "local", "ORG": "organizacao"}
_CAP = r"(?:[A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ]+|[A-ZÀ-ÖØ-Ý]{3,})(?:[-'][A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ]+)?"
_PARTICLE = r"(?:d[aeo]s?|del|della|di|van|von|der|den|la|le|el)"
_TITLE = r"(?:Mr|Mrs|Ms|Dr|Prof|Sr|Sra|Dona|Don|Herr|Frau|Mme|Sig)\.?"
_NAMES = re.compile(
    rf"\b(?:{_TITLE}\s+{_CAP}(?:\s+(?:{_PARTICLE}\s+)?{_CAP}){{0,2}}"
    rf"|{_CAP}(?:\s+(?:{_PARTICLE}\s+)?{_CAP}){{1,3}})\b"
)
_NAME_SKIP = frozenset(
    """
    rua avenida travessa praça praca largo estrada street avenue road lane drive
    boulevard way court place calle paseo plaza carrer rue chemin impasse via
    piazza viale corso strasse straße weg platz allee st rd ave blvd
    nome name fecha date total amount email phone telefone morada address
    cliente client documento document número numero pdf csv nif iban excel
    janeiro fevereiro março marco abril maio junho julho agosto setembro
    outubro novembro dezembro january february march april may june july august
    september october november december lundi mardi mercredi jeudi vendredi
    samedi dimanche montag dienstag mittwoch donnerstag freitag samstag sonntag
    monday tuesday wednesday thursday friday saturday sunday
    segunda terça terca quarta quinta sexta sábado sabado domingo
    """.split()
)


def model_missing() -> bool:
    return _failed


def find_entities(text: str, enabled: frozenset | set, blocked: list[tuple[int, int]]) -> list:
    from anonimizer.detect import Hit, LABELS, _PRIORITY

    if not text.strip():
        return []
    found: list[Hit] = []
    occupied = list(blocked)
    for nlp in _models():
        if len(text) > nlp.max_length:
            nlp.max_length = len(text) + 100
        for ent in nlp(text).ents:
            kind = _KIND.get(ent.label_)
            if kind is None or kind not in enabled:
                continue
            value = ent.text.strip()
            if len(value) < 2 or value.isdigit():
                continue
            span = (ent.start_char, ent.end_char)
            if _overlaps(span, occupied):
                continue
            found.append(Hit(span[0], span[1], LABELS[kind], _PRIORITY[kind]))
            occupied.append(span)
    if "pessoa" in enabled:
        for match in _NAMES.finditer(text):
            span = (match.start(), match.end())
            if _overlaps(span, occupied):
                continue
            tokens = re.findall(r"[^\W\d_]+", match.group(0), flags=re.UNICODE)
            if not tokens or any(token.lower() in _NAME_SKIP for token in tokens):
                continue
            found.append(Hit(span[0], span[1], LABELS["pessoa"], _PRIORITY["pessoa"]))
            occupied.append(span)
    return found


def _models():
    global _nlps, _failed
    if _nlps is not None:
        return _nlps
    loaded = []
    try:
        import spacy
    except Exception:
        _nlps = []
        _failed = True
        return _nlps
    for name in _MODELS:
        try:
            nlp = spacy.load(name)
        except Exception:
            continue
        for pipe in ("parser", "lemmatizer", "attribute_ruler"):
            if pipe in nlp.pipe_names:
                nlp.disable_pipe(pipe)
        loaded.append(nlp)
    _nlps = loaded
    _failed = not loaded
    return _nlps


def _overlaps(span: tuple[int, int], occupied: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(start < other_end and end > other_start for other_start, other_end in occupied)
