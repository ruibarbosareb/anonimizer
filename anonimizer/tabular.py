"""Excel e CSV: substitui só o trecho pessoal dentro da célula."""

from __future__ import annotations

import csv
from pathlib import Path

from anonimizer.detect import Hit, apply, detect


def process_xlsx(path: Path, outputs: dict[str, Path], enabled: set) -> tuple[list[Hit], bool]:
    from openpyxl import load_workbook

    book = load_workbook(path)
    try:
        cached = load_workbook(path, data_only=True)
    except Exception:
        cached = None
    hits: list[Hit] = []
    lines = []
    try:
        for sheet, cached_sheet in _sheets(book, cached):
            lines.append(f"# {sheet.title}")
            for row, cached_row in _rows(sheet, cached_sheet):
                rendered = []
                for cell, cached_cell in zip(row, cached_row):
                    display = _display(cell.value, None if cached_cell is None else cached_cell.value)
                    new_value, cell_hits = _anonymize_value(display, enabled)
                    if cell_hits:
                        cell.value = new_value
                        hits.extend(cell_hits)
                    rendered.append("" if new_value is None else str(new_value if cell_hits else display))
                if any(rendered):
                    lines.append("\t".join(rendered))
        book.save(outputs[".xlsx"])
    finally:
        book.close()
        if cached is not None:
            cached.close()
    outputs[".txt"].write_text("\n".join(lines), encoding="utf-8")
    return hits, False


def process_csv(path: Path, outputs: dict[str, Path], enabled: set) -> tuple[list[Hit], bool]:
    raw = path.read_bytes()
    text = _decode(raw)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(text.splitlines(), dialect))
    hits: list[Hit] = []
    rewritten = []
    for row in rows:
        new_row = []
        for value in row:
            new_value, cell_hits = _anonymize_value(value, enabled)
            hits.extend(cell_hits)
            new_row.append(new_value if isinstance(new_value, str) else value)
        rewritten.append(new_row)
    with outputs[".csv"].open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, dialect)
        writer.writerows(rewritten)
    outputs[".txt"].write_text(
        "\n".join("\t".join(row) for row in rewritten),
        encoding="utf-8",
    )
    return hits, False


def anonymize_cell(value: str, enabled: set | None = None) -> str:
    hits = detect(value, enabled)
    return apply(value, hits)


def _display(value, cached):
    if isinstance(value, str) and value.startswith("=") and cached is not None:
        return cached
    return value


def _anonymize_value(value, enabled: set):
    if value is None or isinstance(value, bool):
        return value, []
    if isinstance(value, int):
        text = str(value)
    elif isinstance(value, float) and value.is_integer():
        text = str(int(value))
    elif isinstance(value, str):
        text = value
    else:
        return value, []
    hits = detect(text, enabled)
    if not hits:
        return value, []
    return apply(text, hits), hits


def _sheets(book, cached):
    cached_sheets = list(cached.worksheets) if cached is not None else [None] * len(book.worksheets)
    return zip(book.worksheets, cached_sheets)


def _rows(sheet, cached_sheet):
    cached_rows = list(cached_sheet.iter_rows()) if cached_sheet is not None else []
    for index, row in enumerate(sheet.iter_rows()):
        cached_row = cached_rows[index] if index < len(cached_rows) else (None,) * len(row)
        yield row, cached_row


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")
