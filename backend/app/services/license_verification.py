from datetime import date, datetime
from difflib import SequenceMatcher
from io import BytesIO
import re
from typing import Optional

from PIL import Image, UnidentifiedImageError
import pytesseract
from pytesseract import TesseractNotFoundError

from ..config import settings

MAX_IMAGE_PIXELS = 40_000_000
MAX_PDF_PAGES = 20
MAX_EXTRACTED_TEXT = 50_000

_DATE_PATTERNS = (
    re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-]((?:19|20)\d{2})\b"),
    re.compile(r"\b((?:19|20)\d{2})[./-](\d{1,2})[./-](\d{1,2})\b"),
    re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})[,. ]+((?:19|20)\d{2})\b", re.IGNORECASE),
    re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2}),?\s+((?:19|20)\d{2})\b", re.IGNORECASE),
)
_EXPIRY_LABEL = re.compile(
    r"(?:expir(?:y|es|ation)|valid\s+(?:until|through|till|up\s+to)|date\s+of\s+expiry)",
    re.IGNORECASE,
)


def _normalise(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def _parse_date(match: re.Match, pattern_index: int) -> Optional[date]:
    try:
        if pattern_index == 0:
            day, month, year = (int(value) for value in match.groups())
            return date(year, month, day)
        if pattern_index == 1:
            year, month, day = (int(value) for value in match.groups())
            return date(year, month, day)
        if pattern_index == 2:
            day, month, year = match.groups()
            return datetime.strptime(f"{day} {month} {year}", "%d %B %Y").date()
        month, day, year = match.groups()
        for month_format in ("%B", "%b"):
            try:
                month_number = datetime.strptime(month, month_format).month
                return date(int(year), month_number, int(day))
            except ValueError:
                continue
    except ValueError:
        return None
    return None


def _expiry_check(text: str) -> dict:
    candidates = []
    for label in _EXPIRY_LABEL.finditer(text):
        start = max(label.start(), label.end() - 5)
        end = min(len(text), label.end() + 100)
        fragment = text[start:end]
        for pattern_index, pattern in enumerate(_DATE_PATTERNS):
            for match in pattern.finditer(fragment):
                parsed = _parse_date(match, pattern_index)
                if parsed:
                    distance = abs(start + match.start() - label.end())
                    candidates.append((distance, parsed, match.group(0)))
    if not candidates:
        return {
            "state": "not_found",
            "expected": "A current expiry date",
            "found": None,
            "message": "No expiry date was detected. Check the document manually.",
        }
    _, expiry, rendered = min(candidates, key=lambda candidate: candidate[0])
    if expiry < date.today():
        return {
            "state": "expired",
            "expected": "A date on or after today",
            "found": rendered,
            "message": f"The detected expiry date ({rendered}) has passed. Verify this with the issuing authority.",
        }
    return {
        "state": "match",
        "expected": "A current expiry date",
        "found": rendered,
        "message": "A future expiry date was detected; this does not establish licence authenticity.",
    }


def _text_match(value: str, text: str, kind: str) -> dict:
    expected = _normalise(value)
    if not expected:
        return {"state": "not_checked", "expected": value, "found": None, "message": "No value was provided."}
    normalised_text = _normalise(text)
    if expected in normalised_text:
        return {"state": "match", "expected": value, "found": value, "message": "The submitted value was found in the extracted text."}

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    threshold = 0.82 if kind == "hospital_name" else 0.9
    best_line = max(lines, key=lambda line: SequenceMatcher(None, expected, _normalise(line)).ratio(), default="")
    similarity = SequenceMatcher(None, expected, _normalise(best_line)).ratio() if best_line else 0
    if similarity >= threshold:
        return {
            "state": "possible_match",
            "expected": value,
            "found": best_line[:180],
            "message": "A similar value was detected. Confirm it manually.",
        }
    if not text.strip():
        return {"state": "not_found", "expected": value, "found": None, "message": "No document text was extracted; inspect the uploaded file."}
    return {
        "state": "mismatch",
        "expected": value,
        "found": best_line[:180] or None,
        "message": "The submitted value was not found in the extracted document text.",
    }


def _run_ocr(image: Image.Image) -> str:
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    return pytesseract.image_to_string(image, lang="eng", timeout=20)


def verify_license_document(
    data: bytes,
    content_type: str,
    hospital_name: str,
    license_id: str,
) -> dict:
    """Extract text and compare it with the submission; never makes an authenticity decision."""
    text_parts = []
    extraction_method = "pdf_text"
    ocr_status = "not_needed"
    ocr_error = None

    if content_type == "application/pdf":
        import pymupdf

        try:
            with pymupdf.open(stream=data, filetype="pdf") as document:
                if document.page_count > MAX_PDF_PAGES:
                    raise ValueError(f"PDFs may contain at most {MAX_PDF_PAGES} pages.")
                for page in document:
                    page_text = page.get_text("text") or ""
                    if page_text.strip():
                        text_parts.append(page_text)
                        continue
                    extraction_method = "pdf_text_and_ocr"
                    ocr_status = "complete"
                    try:
                        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.8, 1.8), alpha=False)
                        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                        text_parts.append(_run_ocr(image))
                    except TesseractNotFoundError:
                        ocr_status = "unavailable"
                        ocr_error = "Tesseract is not installed or TESSERACT_CMD is not configured."
                    except pytesseract.TesseractError:
                        ocr_status = "error"
                        ocr_error = "Tesseract could not process one or more PDF pages."
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The PDF could not be read. Upload a valid, unencrypted PDF.") from exc
    else:
        extraction_method = "tesseract_ocr"
        ocr_status = "complete"
        try:
            with Image.open(BytesIO(data)) as source:
                source.verify()
            with Image.open(BytesIO(data)) as source:
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Images must be 40 megapixels or smaller.")
                text_parts.append(_run_ocr(source.convert("RGB")))
        except TesseractNotFoundError:
            ocr_status = "unavailable"
            ocr_error = "Tesseract is not installed or TESSERACT_CMD is not configured."
        except pytesseract.TesseractError:
            ocr_status = "error"
            ocr_error = "Tesseract could not process the uploaded image."
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("The image could not be read. Upload a valid JPG or PNG file.") from exc

    extracted_text = "\n".join(text_parts)[:MAX_EXTRACTED_TEXT]
    if content_type == "application/pdf" and not extracted_text.strip() and ocr_status == "not_needed":
        ocr_status = "unavailable"
        ocr_error = "No searchable PDF text was found. Install Tesseract to inspect scanned pages."

    checks = {
        "license_id": _text_match(license_id, extracted_text, "license_id"),
        "hospital_name": _text_match(hospital_name, extracted_text, "hospital_name"),
        "expiry_date": _expiry_check(extracted_text),
    }
    return {
        "extraction_method": extraction_method,
        "ocr_status": ocr_status,
        "ocr_message": ocr_error,
        "checks": checks,
        "authenticity_notice": (
            "Automated text checks are advisory only. OCR does not verify that a licence is genuine. "
            "An administrator must check the issuing authority or other reliable evidence before approval."
        ),
        "extracted_text": extracted_text,
    }
