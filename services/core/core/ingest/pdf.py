"""PDF path: Docling reads pages (tables + OCR), an LLM normalizes them into spend lines."""

import logging
import shutil
import tempfile
from dataclasses import dataclass
from typing import BinaryIO, Protocol

from pydantic import BaseModel, Field, field_validator

from core.llm.client import LLMClient
from core.llm.prompt_loader import load_prompt

log = logging.getLogger(__name__)
LOW_CONFIDENCE = 0.7


@dataclass(frozen=True)
class PdfPage:
    number: int  # 1-based
    markdown: str  # text with tables rendered as markdown


class PdfExtractor(Protocol):
    def pages(self, f: BinaryIO) -> list[PdfPage]: ...


class DoclingExtractor:
    """Docling with its automatic OCR engine; falls back to full-page Tesseract if a page
    comes back (nearly) empty, which is what scanned documents do when OCR did not run."""

    MIN_CHARS = 20

    def _convert(self, path: str, tesseract: bool) -> list[PdfPage]:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import (
            OcrMode,
            PdfPipelineOptions,
            TesseractCliOcrOptions,
        )
        from docling.document_converter import DocumentConverter, PdfFormatOption

        opts = PdfPipelineOptions(do_ocr=True, do_table_structure=True)
        if tesseract:
            opts.ocr_options = TesseractCliOcrOptions(lang=["eng"], mode=OcrMode.FULL_PAGE)
        elif shutil.which("tesseract"):  # deterministic, no model downloads (Docker image)
            opts.ocr_options = TesseractCliOcrOptions(lang=["eng"])
        conv = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
        )
        doc = conv.convert(path).document
        return [PdfPage(n, doc.export_to_markdown(page_no=n)) for n in sorted(doc.pages.keys())]

    def pages(self, f: BinaryIO) -> list[PdfPage]:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
            f.seek(0)
            tmp.write(f.read())
            tmp.flush()
            pages = self._convert(tmp.name, tesseract=False)
            if all(len(p.markdown.strip()) < self.MIN_CHARS for p in pages):
                log.info("no text from default OCR; retrying with Tesseract")
                pages = self._convert(tmp.name, tesseract=True)
            return pages


class ExtractedLine(BaseModel):
    supplier: str | None = None
    description: str | None = None
    quantity: float | None = None
    unit: str | None = None
    unit_price: float | None = None
    amount: float
    currency: str | None = None
    date: str | None = None
    invoice_number: str | None = None
    po_number: str | None = None
    confidence: float = Field(ge=0, le=1)
    source_text: str | None = None

    @field_validator("quantity", "unit_price", mode="after")
    @classmethod
    def _negative_means_unknown(cls, v: float | None) -> float | None:
        # Some models emit -1 for an unreadable value instead of null.
        return None if v is not None and v < 0 else v


class ExtractedPage(BaseModel):
    lines: list[ExtractedLine]
    page_total: float | None = None


@dataclass
class PdfLine:
    page: int
    index: int
    line: ExtractedLine


@dataclass
class PdfExtraction:
    lines: list[PdfLine]
    stated_total: float | None
    failed_pages: list[int]


def extract_lines(pages: list[PdfPage], llm: LLMClient) -> PdfExtraction:
    from core.llm.types import LLMValidationError

    prompt, version = load_prompt("pdf_extraction")
    out: list[PdfLine] = []
    total: float | None = None
    failed: list[int] = []
    for p in pages:
        if not p.markdown.strip():
            continue
        try:
            r = llm.complete(
                "pdf_extraction",
                [{"role": "system", "content": prompt}, {"role": "user", "content": p.markdown}],
                ExtractedPage,
                version,
            )
        except LLMValidationError:
            failed.append(p.number)  # becomes a review item; never silently dropped
            continue
        out += [PdfLine(p.number, i + 1, ln) for i, ln in enumerate(r.lines)]
        if r.page_total is not None:
            total = r.page_total
    return PdfExtraction(out, total, failed)
