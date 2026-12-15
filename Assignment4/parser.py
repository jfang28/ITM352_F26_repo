"""Resume text extraction and canonical skill matching."""

import re
import unicodedata
from pathlib import Path
from zipfile import BadZipFile

import pdfplumber
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from pdfplumber.utils.exceptions import PdfminerException


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def _clean_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _read_txt(file_stream) -> str:
    content = file_stream.read()
    if isinstance(content, bytes):
        try:
            return content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("The TXT resume is not valid UTF-8 text") from exc
    if isinstance(content, str):
        return content
    raise ValueError("The TXT resume could not be read as text")


def _read_pdf(file_stream) -> str:
    try:
        with pdfplumber.open(file_stream) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    except (OSError, ValueError, PdfminerException) as exc:
        raise ValueError("The PDF resume is corrupted or could not be read") from exc


def _read_docx(file_stream) -> str:
    try:
        document = Document(file_stream)
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
        return "\n".join(parts)
    except (
        BadZipFile,
        KeyError,
        OSError,
        PackageNotFoundError,
        ValueError,
        XMLSyntaxError,
    ) as exc:
        raise ValueError("The DOCX resume is corrupted or could not be read") from exc


def extract_resume_text(file_stream, filename: str) -> str:
    """Extract normalized lowercase text from a PDF, DOCX, or TXT resume."""
    extension = Path(filename).suffix.casefold()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported resume file type; expected {supported}")

    seek = getattr(file_stream, "seek", None)
    if callable(seek):
        seek(0)

    if extension == ".pdf":
        text = _read_pdf(file_stream)
    elif extension == ".docx":
        text = _read_docx(file_stream)
    else:
        text = _read_txt(file_stream)
    return _clean_text(text)


def _alias_pattern(alias: str) -> re.Pattern:
    normalized_alias = alias.strip().casefold()
    escaped_alias = re.escape(normalized_alias)
    right_boundary = r"(?!\w)"
    if normalized_alias == "c":
        right_boundary = r"(?![\w+#])"
    elif normalized_alias and not (
        normalized_alias[-1].isalnum() or normalized_alias[-1] == "_"
    ):
        right_boundary = rf"(?![\w{re.escape(normalized_alias[-1])}])"
    return re.compile(rf"(?<!\w){escaped_alias}{right_boundary}")


def normalize_skills(raw_text: str, synonym_map: dict) -> set[str]:
    """Return canonical skill names found at token boundaries in raw text."""
    if not isinstance(raw_text, str):
        raise TypeError("raw_text must be a string")
    if not isinstance(synonym_map, dict):
        raise TypeError("synonym_map must be a dictionary")

    normalized_text = re.sub(r"\s+", " ", raw_text).casefold()
    matched_skills = set()
    for canonical_skill, aliases in synonym_map.items():
        if not isinstance(canonical_skill, str) or not canonical_skill.strip():
            raise ValueError("Canonical skill names must be non-empty strings")
        if isinstance(aliases, str):
            aliases = [aliases]
        if not isinstance(aliases, (list, tuple, set)):
            raise ValueError(f"Aliases for {canonical_skill!r} must be a list")

        candidates = set(aliases)
        candidates.add(canonical_skill)
        for alias in candidates:
            if not isinstance(alias, str) or not alias.strip():
                raise ValueError(
                    f"Aliases for {canonical_skill!r} must be non-empty strings"
                )
            if _alias_pattern(alias).search(normalized_text):
                matched_skills.add(canonical_skill)
                break
    return matched_skills
