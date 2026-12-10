"""PDF: texto quando existe, OCR só na página sem texto, tarjas na cópia."""

from __future__ import annotations

from pathlib import Path

from anonimizer.detect import Hit, apply, detect


def process_pdf(path: Path, outputs: dict[str, Path], enabled: set) -> tuple[list[Hit], bool]:
    import fitz

    document = fitz.open(path)
    pages = []
    hits: list[Hit] = []
    uncertain = False
    try:
        for page in document:
            text = page.get_text("text").strip()
            if len(text) >= 20:
                page_hits = detect(text, enabled)
                _redact(page, text, page_hits)
                pages.append(apply(text, page_hits))
                hits.extend(page_hits)
            else:
                page_text, page_hits, page_uncertain = _ocr_page(page, enabled)
                pages.append(apply(page_text, page_hits))
                hits.extend(page_hits)
                uncertain = uncertain or page_uncertain
        document.save(outputs[".pdf"], garbage=4, deflate=True)
    finally:
        document.close()
    outputs[".txt"].write_text("\n\n".join(pages), encoding="utf-8")
    return hits, uncertain


def _redact(page, text: str, hits: list[Hit]) -> None:
    for hit in hits:
        snippet = " ".join(text[hit.start : hit.end].split())
        if len(snippet) < 2:
            continue
        rects = page.search_for(snippet)
        if not rects and " " in snippet:
            for part in snippet.split():
                if len(part) >= 4:
                    rects.extend(page.search_for(part))
        for rect in rects:
            page.add_redact_annot(rect, fill=(0, 0, 0))
    if hits:
        page.apply_redactions()


def _ocr_page(page, enabled: set) -> tuple[str, list[Hit], bool]:
    import io

    import fitz
    from PIL import Image

    from anonimizer.ocr import boxes_for_hits, read_image

    pixmap = page.get_pixmap(dpi=150)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    text, words, uncertain = read_image(image)
    hits = detect(text, enabled)
    scale_x = page.rect.width / pixmap.width
    scale_y = page.rect.height / pixmap.height
    for word in boxes_for_hits(words, hits):
        rect = fitz.Rect(
            word.left * scale_x,
            word.top * scale_y,
            (word.left + word.width) * scale_x,
            (word.top + word.height) * scale_y,
        )
        page.draw_rect(rect, color=(0, 0, 0), fill=(0, 0, 0), overlay=True)
    image.close()
    return text, hits, uncertain
