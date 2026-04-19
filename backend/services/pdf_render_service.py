"""
Рендер PDF в растровое изображение для vision-анализа.
"""
import logging
from typing import Tuple

logger = logging.getLogger("competitor_monitor.pdf_render")


def pdf_first_page_png_bytes(
    pdf_bytes: bytes,
    *,
    max_side_px: int = 1920,
) -> Tuple[bytes, int]:
    """
    Первая страница PDF как PNG.

    Возвращает (png_bytes, page_count).
    """
    import fitz

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        page_count = doc.page_count
        if page_count < 1:
            raise ValueError("PDF не содержит страниц")
        page = doc.load_page(0)
        rect = page.rect
        w, h = rect.width, rect.height
        longest = max(w, h)
        scale = 1.0
        if longest > max_side_px:
            scale = max_side_px / longest
        matrix = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        png = pix.tobytes("png")
        logger.debug(
            "PDF: страниц=%s, рендер %.0fx%.0f",
            page_count,
            pix.width,
            pix.height,
        )
        return png, page_count
    finally:
        doc.close()
