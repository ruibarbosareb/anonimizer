"""Detetores offline de identificadores, com validação e fusão de intervalos."""

from __future__ import annotations

import re
from dataclasses import dataclass

# NIF: pesos 9..2, controlo (11 - soma) mod 11 mod 10. NISS: pesos primos,
# controlo 9 - (soma mod 10). Cartão de cidadão: algoritmo do número de documento.

LABELS = {
    "pessoa": "[PESSOA]",
    "email": "[EMAIL]",
    "telefone": "[TELEFONE]",
    "nif": "[NIF]",
    "niss": "[NISS]",
    "cc": "[CC]",
    "utente": "[UTENTE]",
    "ip": "[IP]",
    "mac": "[MAC]",
    "morada": "[MORADA]",
    "local": "[LOCAL]",
    "codigo_postal": "[CODIGO_POSTAL]",
    "coordenadas": "[COORDENADAS]",
    "iban": "[IBAN]",
    "cartao": "[CARTAO]",
    "organizacao": "[ORGANIZACAO]",
}

LABEL_ORDER = [
    "[PESSOA]",
    "[EMAIL]",
    "[TELEFONE]",
    "[NIF]",
    "[NISS]",
    "[CC]",
    "[UTENTE]",
    "[IP]",
    "[MAC]",
    "[MORADA]",
    "[LOCAL]",
    "[CODIGO_POSTAL]",
    "[COORDENADAS]",
    "[IBAN]",
    "[CARTAO]",
    "[ORGANIZACAO]",
]

NOUNS = {
    "[PESSOA]": ("pessoa", "pessoas"),
    "[EMAIL]": ("email", "emails"),
    "[TELEFONE]": ("telefone", "telefones"),
    "[NIF]": ("NIF", "NIFs"),
    "[NISS]": ("NISS", "NISSs"),
    "[CC]": ("cartão de cidadão", "cartões de cidadão"),
    "[UTENTE]": ("utente", "utentes"),
    "[IP]": ("IP", "IPs"),
    "[MAC]": ("MAC", "MACs"),
    "[MORADA]": ("morada", "moradas"),
    "[LOCAL]": ("local", "locais"),
    "[CODIGO_POSTAL]": ("código postal", "códigos postais"),
    "[COORDENADAS]": ("coordenadas", "coordenadas"),
    "[IBAN]": ("IBAN", "IBANs"),
    "[CARTAO]": ("cartão", "cartões"),
    "[ORGANIZACAO]": ("organização", "organizações"),
}

DEFAULT_ENABLED = frozenset(LABELS) - {"organizacao"}

_PRIORITY = {
    "utente": 100,
    "nif": 90,
    "niss": 90,
    "cc": 90,
    "iban": 90,
    "email": 80,
    "cartao": 80,
    "telefone": 70,
    "ip": 70,
    "mac": 70,
    "coordenadas": 70,
    "codigo_postal": 60,
    "morada": 50,
    "pessoa": 10,
    "local": 10,
    "organizacao": 10,
}

_EMAIL = re.compile(
    r"(?i)(?<![\w.+-])[a-z0-9._%+\-]+@(?:[a-z0-9\-]+\.)+[a-z]{2,}\b"
)
_PHONE = re.compile(
    r"(?<!\d)(?:"
    r"\+351[\s.\-]?(?:9[1236](?:[\s.\-]?\d){7}|2(?:[\s.\-]?\d){8})"
    r"|(?:9[1236](?:[\s.\-]?\d){7}|2(?:[\s.\-]?\d){8})"
    r"|\+\d{1,3}(?:[\s.\-]?\d){7,14}"
    r")(?!\d)"
)
_DIGITS_9 = re.compile(r"(?<!\d)(\d(?:[\s.]?\d){8})(?!\d)")
_DIGITS_11 = re.compile(r"(?<!\d)(\d(?:[\s.]?\d){10})(?!\d)")
_CC = re.compile(r"(?i)(?<![A-Z0-9])(\d{8})\s?(\d)\s?([A-Z]{2})(\d)(?![A-Z0-9])")
_IBAN_START = re.compile(r"(?i)(?<![A-Z0-9])([A-Z]{2})\s?(\d{2})")
_CARD = re.compile(r"(?<!\d)(\d(?:[ -]?\d){12,18})(?!\d)")
_IPV4 = re.compile(
    r"(?<!\d)(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)(?!\d)"
)
_IPV6 = re.compile(r"(?<![:\w])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![:\w])")
_MAC = re.compile(r"(?i)\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
_CP = re.compile(
    r"(?<!\d)\d{4}-\d{3}(?!\d)"
    r"|(?i:\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b)"
    r"|(?i:\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\s?\d[ABCEGHJ-NPRSTV-Z]\d\b)"
    r"|\b\d{4}\s?[A-Z]{2}\b"
    r"|\b\d{5}-\d{4}\b"
)
_STREET = (
    r"Rua|Avenida|Av\.|Travessa|Praça|Praca|Largo|Estrada"
    r"|Street|St\.|Avenue|Ave\.|Road|Rd\.|Lane|Drive|Boulevard|Blvd\.|Way|Court|Place"
    r"|Calle|Paseo|Plaza|Carrer|Rue|Chemin|Impasse"
    r"|Via|Piazza|Viale|Corso|Straße|Strasse|Str\.|Weg|Platz|Allee"
)
_MORADA_PREFIX = re.compile(
    rf"(?i:\b(?:\d{{1,5}}[A-Za-z]?\s+)?(?:{_STREET})\s+\S[^\n,;]{{1,78}})"
)
_MORADA_SUFFIX = re.compile(
    r"\b(?:[A-Z0-9][\w'.-]*\s+){1,3}"
    r"(?:Street|Avenue|Road|Lane|Drive|Boulevard|Rue|Calle|Piazza|Platz|Straße|Strasse)\b"
)
_COORD = re.compile(
    r"(?<!\d)([+-]?(?:90(?:\.0+)?|[0-8]?\d\.\d{4,}))\s*[,;]\s*"
    r"([+-]?(?:180(?:\.0+)?|(?:1[0-7]\d|[1-9]?\d)\.\d{4,}))(?!\d)"
)
_UTENTE = re.compile(
    r"(?i)(?:\bsns\b|utente).{0,40}?(?<!\d)(\d{9})(?!\d)"
    r"|(?<!\d)(\d{9})(?!\d).{0,40}?(?:\bsns\b|utente)"
)
_NISS_WEIGHTS = (29, 23, 19, 17, 13, 11, 7, 5, 3, 2)
_CC_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass(frozen=True)
class Hit:
    start: int
    end: int
    label: str
    priority: int


def nif_valido(number: str) -> bool:
    digits = _only_digits(number)
    if len(digits) != 9 or digits[0] == "0":
        return False
    total = sum((9 - i) * int(n) for i, n in enumerate(digits[:-1]))
    check = (11 - total) % 11 % 10
    return check == int(digits[-1])


def niss_valido(number: str) -> bool:
    digits = _only_digits(number)
    if len(digits) != 11 or digits[0] not in "12":
        return False
    total = sum(int(d) * w for d, w in zip(digits[:10], _NISS_WEIGHTS))
    return int(digits[10]) == 9 - (total % 10)


def cc_valido(number: str) -> bool:
    compact = re.sub(r"\s+", "", number).upper()
    if not re.fullmatch(r"\d{9}[A-Z]{2}\d", compact):
        return False
    return _cc_check(compact[:-1]) == compact[-1]


# Comprimentos oficiais do IBAN por país. O resto valida-se com o módulo 97.
_IBAN_LENGTH = {
    "AL": 28, "AD": 24, "AT": 20, "AZ": 28, "BH": 22, "BE": 16, "BA": 20, "BR": 29,
    "BG": 22, "CR": 22, "HR": 21, "CY": 28, "CZ": 24, "DK": 18, "DO": 28, "EE": 20,
    "FO": 18, "FI": 18, "FR": 27, "GE": 22, "DE": 22, "GI": 23, "GR": 27, "GL": 18,
    "GT": 28, "HU": 28, "IS": 26, "IE": 22, "IL": 23, "IT": 27, "JO": 30, "KZ": 20,
    "XK": 20, "KW": 30, "LV": 21, "LB": 28, "LI": 21, "LT": 20, "LU": 20, "MK": 19,
    "MT": 31, "MR": 27, "MU": 30, "MC": 27, "MD": 24, "ME": 22, "NL": 18, "NO": 15,
    "PK": 24, "PS": 29, "PL": 28, "PT": 25, "QA": 29, "RO": 24, "LC": 32, "SM": 27,
    "ST": 25, "SA": 24, "RS": 22, "SC": 31, "SK": 24, "SI": 19, "ES": 24, "SE": 24,
    "CH": 21, "TN": 24, "TR": 26, "AE": 23, "GB": 22, "VG": 24,
}


def iban_valido(number: str) -> bool:
    compact = re.sub(r"\s+", "", number).upper()
    expected = _IBAN_LENGTH.get(compact[:2])
    if expected is None or len(compact) != expected:
        return False
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", compact):
        return False
    rearranged = compact[4:] + compact[:4]
    digits = "".join(str(ord(char) - 55) if char.isalpha() else char for char in rearranged)
    return int(digits) % 97 == 1


def luhn_valido(number: str) -> bool:
    digits = _only_digits(number)
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    double = False
    for char in reversed(digits):
        value = int(char)
        if double:
            value *= 2
            if value > 9:
                value -= 9
        total += value
        double = not double
    return total % 10 == 0


def detect(text: str, enabled: frozenset | set | None = None) -> list[Hit]:
    """Devolve intervalos não sobrepostos. O mais longo ganha; no empate, o identificador."""
    if not text:
        return []
    kinds = DEFAULT_ENABLED if enabled is None else frozenset(enabled)
    found: list[Hit] = []
    if "email" in kinds:
        found.extend(_spans(text, _EMAIL, "email"))
    if "telefone" in kinds:
        found.extend(_phones(text))
    if "nif" in kinds:
        found.extend(_checked(text, _DIGITS_9, "nif", nif_valido))
    if "niss" in kinds:
        found.extend(_checked(text, _DIGITS_11, "niss", niss_valido))
    if "cc" in kinds:
        found.extend(_cc_spans(text))
    if "utente" in kinds:
        found.extend(_utente_spans(text))
    if "iban" in kinds:
        found.extend(_iban_spans(text))
    if "cartao" in kinds:
        found.extend(_checked(text, _CARD, "cartao", luhn_valido))
    if "ip" in kinds:
        found.extend(_spans(text, _IPV4, "ip"))
        found.extend(_ipv6_spans(text))
    if "mac" in kinds:
        found.extend(_spans(text, _MAC, "mac"))
    if "codigo_postal" in kinds:
        found.extend(_spans(text, _CP, "codigo_postal"))
    if "morada" in kinds:
        found.extend(_morada_spans(text))
    if "coordenadas" in kinds:
        found.extend(_coord_spans(text))
    chosen = _resolve(found)
    if kinds & {"pessoa", "local", "organizacao"}:
        from anonimizer.ner import find_entities

        blocked = [(hit.start, hit.end) for hit in chosen]
        chosen.extend(find_entities(text, kinds, blocked))
        chosen = _resolve(chosen)
    chosen.sort(key=lambda hit: hit.start)
    return chosen


def apply(text: str, hits: list[Hit]) -> str:
    for hit in sorted(hits, key=lambda item: item.start, reverse=True):
        text = text[: hit.start] + hit.label + text[hit.end :]
    return text


def anonymize(text: str, enabled: frozenset | set | None = None) -> str:
    return apply(text, detect(text, enabled))


def count_hits(hits: list[Hit]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for hit in hits:
        counts[hit.label] = counts.get(hit.label, 0) + 1
    return counts


def phrase(counts: dict[str, int]) -> str:
    if not counts:
        return "Nada a anonimizar"
    parts = []
    for label in LABEL_ORDER:
        total = counts.get(label, 0)
        if not total:
            continue
        singular, plural = NOUNS[label]
        parts.append(f"{total} {singular if total == 1 else plural}")
    return ", ".join(parts)


def _only_digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _hit(start: int, end: int, kind: str) -> Hit:
    return Hit(start, end, LABELS[kind], _PRIORITY[kind])


def _spans(text: str, pattern: re.Pattern, kind: str) -> list[Hit]:
    return [_hit(match.start(), match.end(), kind) for match in pattern.finditer(text)]


def _checked(text: str, pattern: re.Pattern, kind: str, valid) -> list[Hit]:
    hits = []
    for match in pattern.finditer(text):
        if valid(match.group(0)):
            hits.append(_hit(match.start(), match.end(), kind))
    return hits


def _morada_spans(text: str) -> list[Hit]:
    hits = []
    for pattern in (_MORADA_PREFIX, _MORADA_SUFFIX):
        for match in pattern.finditer(text):
            end = match.end()
            while end > match.start() and text[end - 1] in ".,;:":
                end -= 1
            if end > match.start():
                hits.append(_hit(match.start(), end, "morada"))
    return hits


def _phones(text: str) -> list[Hit]:
    return [_hit(match.start(), match.end(), "telefone") for match in _PHONE.finditer(text)]


def _cc_spans(text: str) -> list[Hit]:
    hits = []
    for match in _CC.finditer(text):
        compact = "".join(match.groups()).upper()
        if cc_valido(compact):
            hits.append(_hit(match.start(), match.end(), "cc"))
    return hits


def _utente_spans(text: str) -> list[Hit]:
    hits = []
    for match in _UTENTE.finditer(text):
        number = match.group(1) or match.group(2)
        start = match.start(1) if match.group(1) else match.start(2)
        hits.append(Hit(start, start + len(number), LABELS["utente"], _PRIORITY["utente"]))
    return hits


def _iban_spans(text: str) -> list[Hit]:
    hits = []
    for match in _IBAN_START.finditer(text):
        expected = _IBAN_LENGTH.get(match.group(1).upper())
        if expected is None:
            continue
        index = match.end()
        remaining = expected - 4
        while remaining and index < len(text):
            char = text[index]
            if char.isalnum():
                remaining -= 1
                index += 1
            elif char == " " and index + 1 < len(text) and text[index + 1].isalnum():
                index += 1
            else:
                break
        if remaining:
            continue
        if iban_valido(text[match.start() : index]):
            hits.append(_hit(match.start(), index, "iban"))
    return hits


def _ipv6_spans(text: str) -> list[Hit]:
    import ipaddress

    hits = []
    for match in _IPV6.finditer(text):
        try:
            ipaddress.IPv6Address(match.group(0))
        except ipaddress.AddressValueError:
            continue
        hits.append(_hit(match.start(), match.end(), "ip"))
    return hits


def _coord_spans(text: str) -> list[Hit]:
    hits = []
    for match in _COORD.finditer(text):
        lat = float(match.group(1))
        lon = float(match.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            hits.append(_hit(match.start(), match.end(), "coordenadas"))
    return hits


def _cc_check(body: str) -> str:
    def cutoff(value: int) -> int:
        return value - 9 if value > 9 else value

    total = sum(
        cutoff(_CC_ALPHABET.index(char) * 2) if index % 2 == 0 else _CC_ALPHABET.index(char)
        for index, char in enumerate(body[::-1])
    )
    return str((10 - total) % 10)


def _resolve(hits: list[Hit]) -> list[Hit]:
    ranked = sorted(hits, key=lambda hit: (hit.end - hit.start, hit.priority), reverse=True)
    chosen: list[Hit] = []
    occupied: list[tuple[int, int]] = []
    for hit in ranked:
        if any(hit.start < end and hit.end > start for start, end in occupied):
            continue
        chosen.append(hit)
        occupied.append((hit.start, hit.end))
    return chosen
