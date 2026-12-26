from fastapi import APIRouter
from pydantic import BaseModel

from app.services import text_service

router = APIRouter(prefix="/text", tags=["Text Tools"])


class TextRequest(BaseModel):
    text: str


class CaseConvertRequest(BaseModel):
    text: str
    mode: str = "upper"


class CompareRequest(BaseModel):
    text_a: str
    text_b: str
    ignore_case: bool = False
    ignore_whitespace: bool = False


class RemoveDuplicatesRequest(BaseModel):
    text: str
    case_sensitive: bool = True
    trim_whitespace: bool = True
    remove_empty: bool = False
    sort_result: bool = False


class CleanTextRequest(BaseModel):
    text: str
    remove_extra_spaces: bool = True
    trim_lines: bool = True
    remove_empty_lines: bool = False
    strip_html: bool = False
    remove_urls: bool = False
    remove_emails: bool = False
    remove_numbers: bool = False
    remove_punctuation: bool = False
    remove_line_breaks: bool = False


class LoremRequest(BaseModel):
    count: int = 3
    unit: str = "paragraphs"
    start_with_lorem: bool = True
    html_wrap: bool = False


@router.post("/word-count", summary="Count words, sentences, paragraphs, and reading time")
async def word_count_endpoint(payload: TextRequest):
    return text_service.count_words(payload.text)


@router.post("/char-count", summary="Count characters, letters, digits, symbols, and bytes")
async def char_count_endpoint(payload: TextRequest):
    return text_service.count_characters(payload.text)


@router.post("/case-convert", summary="Convert text between cases")
async def case_convert_endpoint(payload: CaseConvertRequest):
    return text_service.convert_case(payload.text, payload.mode)


@router.post("/compare", summary="Compare two blocks of text line by line")
async def compare_endpoint(payload: CompareRequest):
    return text_service.compare_texts(
        payload.text_a,
        payload.text_b,
        ignore_case=payload.ignore_case,
        ignore_whitespace=payload.ignore_whitespace,
    )


@router.post("/remove-duplicates", summary="Remove duplicate lines from text")
async def remove_duplicates_endpoint(payload: RemoveDuplicatesRequest):
    return text_service.remove_duplicate_lines(
        payload.text,
        case_sensitive=payload.case_sensitive,
        trim_whitespace=payload.trim_whitespace,
        remove_empty=payload.remove_empty,
        sort_result=payload.sort_result,
    )


@router.post("/clean", summary="Clean and normalize text")
async def clean_text_endpoint(payload: CleanTextRequest):
    return text_service.clean_text(
        payload.text,
        remove_extra_spaces=payload.remove_extra_spaces,
        trim_lines=payload.trim_lines,
        remove_empty_lines=payload.remove_empty_lines,
        strip_html=payload.strip_html,
        remove_urls=payload.remove_urls,
        remove_emails=payload.remove_emails,
        remove_numbers=payload.remove_numbers,
        remove_punctuation=payload.remove_punctuation,
        remove_line_breaks=payload.remove_line_breaks,
    )


@router.post("/lorem-ipsum", summary="Generate Lorem Ipsum placeholder text")
async def lorem_endpoint(payload: LoremRequest):
    return text_service.generate_lorem_ipsum(
        count=payload.count,
        unit=payload.unit,
        start_with_lorem=payload.start_with_lorem,
        html_wrap=payload.html_wrap,
    )
