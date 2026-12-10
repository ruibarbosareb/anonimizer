"""Lote: uma pasta ou ficheiros soltos, um de cada vez, com saída espelhada."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from anonimizer.detect import count_hits, phrase
from anonimizer.ner import model_missing

SUPPORTED = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
    ".webp",
    ".xlsx",
    ".csv",
}

_SUFFIXES = {
    ".pdf": (".pdf", ".txt"),
    ".png": (".png", ".txt"),
    ".jpg": (".png", ".txt"),
    ".jpeg": (".png", ".txt"),
    ".tif": (".png", ".txt"),
    ".tiff": (".png", ".txt"),
    ".webp": (".png", ".txt"),
    ".xlsx": (".xlsx", ".txt"),
    ".csv": (".csv", ".txt"),
}


@dataclass
class FileResult:
    source: Path
    phrase: str
    counts: dict[str, int] = field(default_factory=dict)
    preview: Path | None = None
    error: str | None = None
    uncertain: bool = False

    @property
    def line(self) -> str:
        if self.error:
            return self.error
        if self.uncertain:
            return f"{self.phrase} · texto incerto"
        return self.phrase


@dataclass
class BatchResult:
    files: list[FileResult]
    output_dir: Path
    cancelled: bool = False
    warning: str = ""

    @property
    def counts(self) -> dict[str, int]:
        total: dict[str, int] = {}
        for item in self.files:
            for label, count in item.counts.items():
                total[label] = total.get(label, 0) + count
        return total


def collect(paths: list[Path], skip_under: Path | None = None) -> tuple[list[Path], Path | None]:
    """Devolve os ficheiros suportados e a pasta raiz, se a escolha foi uma pasta."""
    files: list[Path] = []
    root: Path | None = None
    skip = skip_under.resolve() if skip_under else None
    for path in paths:
        path = path.resolve()
        if path.is_dir():
            if root is None:
                root = path
            files.extend(_walk(path, skip))
        elif _supported(path) and _allowed(path, skip):
            files.append(path)
    return files, root


def run_batch(paths, output_dir: Path, enabled: set, on_item=None, cancel=None) -> BatchResult:
    if isinstance(paths, tuple):
        files, root = paths
    else:
        files, root = collect(list(paths), output_dir)
    output_dir = output_dir.resolve()
    files = [path for path in files if _allowed(path, output_dir)]
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[FileResult] = []
    cancelled = False
    total = len(files)
    for index, source in enumerate(files, start=1):
        if cancel is not None and cancel.is_set():
            cancelled = True
            break
        if on_item is not None:
            on_item(index, total, source, None)
        try:
            result = _one(source, root, output_dir, enabled)
        except Exception as exc:
            message = str(exc).strip() or exc.__class__.__name__
            result = FileResult(source=source, phrase="", error=message)
        results.append(result)
        if on_item is not None:
            on_item(index, total, source, result)
    warning = ""
    if model_missing() and enabled & {"pessoa", "local", "organizacao"}:
        warning = "Nomes e locais não foram revistos: falta o modelo de português."
    batch = BatchResult(files=results, output_dir=output_dir, cancelled=cancelled, warning=warning)
    _write_summary(batch)
    return batch


def _one(source: Path, root: Path | None, output_dir: Path, enabled: set) -> FileResult:
    suffix = source.suffix.lower()
    outputs = _allocate(source, root, output_dir, _SUFFIXES[suffix])
    if suffix == ".pdf":
        from anonimizer.pdf import process_pdf

        hits, uncertain = process_pdf(source, outputs, enabled)
    elif suffix == ".xlsx":
        from anonimizer.tabular import process_xlsx

        hits, uncertain = process_xlsx(source, outputs, enabled)
    elif suffix == ".csv":
        from anonimizer.tabular import process_csv

        hits, uncertain = process_csv(source, outputs, enabled)
    else:
        from anonimizer.image import process_image

        hits, uncertain = process_image(source, outputs, enabled)
    counts = count_hits(hits)
    return FileResult(
        source=source,
        phrase=phrase(counts),
        counts=counts,
        preview=outputs.get(".txt"),
        uncertain=uncertain,
    )


def _walk(root: Path, skip: Path | None) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            name
            for name in dirnames
            if name != "anonimizado" and not name.startswith(".")
        ]
        current = Path(dirpath)
        if not _allowed(current, skip):
            dirnames[:] = []
            continue
        for name in sorted(filenames):
            if name.startswith("."):
                continue
            path = current / name
            if _supported(path) and _allowed(path, skip):
                found.append(path)
    return found


def _supported(path: Path) -> bool:
    return path.is_file() and not path.is_symlink() and path.suffix.lower() in SUPPORTED


def _allowed(path: Path, skip: Path | None) -> bool:
    if skip is None:
        return True
    try:
        path.resolve().relative_to(skip)
    except ValueError:
        return True
    return False


def _allocate(source: Path, root: Path | None, output_dir: Path, suffixes: tuple[str, ...]) -> dict[str, Path]:
    if root is not None and _is_relative_to(source, root):
        folder = output_dir / source.relative_to(root).parent
    else:
        folder = output_dir
    folder.mkdir(parents=True, exist_ok=True)
    index = None
    while True:
        marker = "" if index is None else f"-{index}"
        paths = {suffix: folder / f"{source.stem}{marker}.anon{suffix}" for suffix in suffixes}
        if not any(path.exists() for path in paths.values()):
            return paths
        index = 2 if index is None else index + 1


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def _write_summary(batch: BatchResult) -> None:
    payload = {
        "ficheiros": len(batch.files),
        "erros": sum(1 for item in batch.files if item.error),
        "cancelado": batch.cancelled,
        "contagens": batch.counts,
    }
    (batch.output_dir / "resumo.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
