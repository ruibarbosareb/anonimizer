"""Imagem: OCR, texto anonimizado e retângulos nas palavras detetadas."""

from __future__ import annotations

from pathlib import Path

from anonimizer.detect import Hit, apply, detect


def process_image(path: Path, outputs: dict[str, Path], enabled: set) -> tuple[list[Hit], bool]:
    from PIL import Image, ImageDraw

    from anonimizer.ocr import boxes_for_hits, read_image

    image = Image.open(path).convert("RGB")
    text, words, uncertain = read_image(image)
    hits = detect(text, enabled)
    draw = ImageDraw.Draw(image)
    for word in boxes_for_hits(words, hits):
        draw.rectangle(
            (
                word.left - 2,
                word.top - 2,
                word.left + word.width + 2,
                word.top + word.height + 2,
            ),
            fill="black",
        )
    image.save(outputs[".png"], "PNG")
    outputs[".txt"].write_text(apply(text, hits), encoding="utf-8")
    image.close()
    return hits, uncertain
