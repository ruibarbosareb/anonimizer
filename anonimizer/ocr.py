"""OCR local com Tesseract. Só é importado quando há imagem ou PDF sem texto."""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


class OcrIndisponivel(RuntimeError):
    pass


@dataclass(frozen=True)
class Word:
    text: str
    start: int
    end: int
    left: int
    top: int
    width: int
    height: int
    conf: float


def read_image(image) -> tuple[str, list[Word], bool]:
    """Devolve texto, caixas e se a confiança média é baixa."""
    data = _engine().image_to_data(image, lang=_langs(), config=_config(), output_type=_output())
    return _assemble(data)


def boxes_for_hits(words: list[Word], hits: list) -> list[Word]:
    covered = []
    for word in words:
        if any(word.start < hit.end and word.end > hit.start for hit in hits):
            covered.append(word)
    return covered


def _engine():
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = _binary()
    return pytesseract


def _output():
    from pytesseract import Output

    return Output.DICT


_cached_binary: str | None = None


def _binary() -> str:
    global _cached_binary
    if _cached_binary:
        return _cached_binary
    for candidate in _candidates():
        if _runs(candidate):
            _cached_binary = candidate
            return candidate
    found = shutil.which("tesseract")
    if found and _runs(found):
        _cached_binary = found
        return found
    raise OcrIndisponivel("Tesseract não encontrado.")


def _candidates() -> list[str]:
    names = ["tesseract.exe", "tesseract"] if sys.platform == "win32" else ["tesseract"]
    roots = []
    argv = Path(sys.argv[0]).resolve().parent
    roots.append(argv)
    roots.append(Path(sys.executable).resolve().parent)
    if sys.platform == "darwin":
        roots.append(argv.parent / "Resources")
    found = []
    for root in roots:
        for name in names:
            found.append(str(root / name))
    return found


def _runs(path: str) -> bool:
    if not Path(path).is_file():
        return False
    try:
        result = subprocess.run(
            [path, "--version"],
            check=False,
            capture_output=True,
            timeout=8,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def _langs() -> str:
    present = _trained()
    codes = [code for code in ("por", "eng") if code in present]
    return "+".join(codes) if codes else "por"


def _config() -> str:
    binary = _binary()
    tessdata = Path(binary).resolve().parent / "tessdata"
    if _trained(tessdata):
        return f'--tessdata-dir "{tessdata}"'
    return ""


def _trained(directory: Path | None = None) -> set[str]:
    if directory is None:
        directory = Path(_binary()).resolve().parent / "tessdata"
    return {
        code
        for code in ("por", "eng")
        if (directory / f"{code}.traineddata").is_file()
    }


def _assemble(data: dict) -> tuple[str, list[Word], bool]:
    parts: list[str] = []
    words: list[Word] = []
    cursor = 0
    last_line = None
    confidences = []
    total = len(data.get("text", []))
    for index in range(total):
        token = data["text"][index].strip()
        if not token:
            continue
        line = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        if last_line is not None and line != last_line:
            parts.append("\n")
            cursor += 1
        elif parts:
            parts.append(" ")
            cursor += 1
        start = cursor
        parts.append(token)
        cursor += len(token)
        try:
            conf = float(data["conf"][index])
        except (TypeError, ValueError):
            conf = -1
        if conf >= 0:
            confidences.append(conf)
        words.append(
            Word(
                text=token,
                start=start,
                end=cursor,
                left=int(data["left"][index]),
                top=int(data["top"][index]),
                width=int(data["width"][index]),
                height=int(data["height"][index]),
                conf=conf,
            )
        )
        last_line = line
    text = "".join(parts)
    uncertain = bool(confidences) and (sum(confidences) / len(confidences) < 40)
    return text, words, uncertain
