import difflib
import html
import random
import re
from collections import Counter
from typing import List

from fastapi import HTTPException


LOREM_WORDS = [
    "lorem", "ipsum", "dolor", "sit", "amet", "consectetur", "adipiscing", "elit",
    "sed", "do", "eiusmod", "tempor", "incididunt", "ut", "labore", "et", "dolore",
    "magna", "aliqua", "enim", "ad", "minim", "veniam", "quis", "nostrud",
    "exercitation", "ullamco", "laboris", "nisi", "aliquip", "ex", "ea", "commodo",
    "consequat", "duis", "aute", "irure", "in", "reprehenderit", "voluptate", "velit",
    "esse", "cillum", "eu", "fugiat", "nulla", "pariatur", "excepteur", "sint",
    "occaecat", "cupidatat", "non", "proident", "sunt", "culpa", "qui", "officia",
    "deserunt", "mollit", "anim", "id", "est", "laborum", "vitae", "suscipit",
    "tellus", "mauris", "a", "diam", "maecenas", "ultricies", "mi", "eget",
    "nibh", "praesent", "tristique", "fermentum", "sollicitudin", "ac", "orci",
    "phasellus", "egestas", "facilisi", "cras", "tincidunt", "lobortis", "feugiat",
    "vivamus", "at", "augue", "euismod", "elementum", "integer", "neque", "volutpat",
]

CLASSIC_OPENING = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor "
    "incididunt ut labore et dolore magna aliqua."
)


def count_words(text: str) -> dict:
    words = re.findall(r"\b[\w'-]+\b", text)
    word_count = len(words)
    unique_words = len({w.lower() for w in words})
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()] if text.strip() else []
    chars = len(text)
    chars_no_spaces = len(re.sub(r"\s", "", text))

    stop_words = {
        "the", "and", "a", "an", "to", "of", "in", "is", "it", "that", "for", "on",
        "with", "as", "are", "be", "this", "by", "or", "at", "from", "not", "but",
    }
    filtered = [w.lower() for w in words if len(w) > 2 and w.lower() not in stop_words]
    top_keywords = [
        {"word": w, "count": c} for w, c in Counter(filtered).most_common(8)
    ]

    reading_minutes = round(word_count / 200, 1) if word_count else 0.0
    speaking_minutes = round(word_count / 130, 1) if word_count else 0.0

    return {
        "words": word_count,
        "unique_words": unique_words,
        "characters": chars,
        "characters_no_spaces": chars_no_spaces,
        "sentences": len(sentences),
        "paragraphs": len(paragraphs),
        "lines": len(text.splitlines()) if text else 0,
        "reading_time_minutes": reading_minutes,
        "speaking_time_minutes": speaking_minutes,
        "avg_word_length": round(sum(len(w) for w in words) / word_count, 2) if word_count else 0.0,
        "top_keywords": top_keywords,
    }


def count_characters(text: str) -> dict:
    letters = sum(1 for c in text if c.isalpha())
    digits = sum(1 for c in text if c.isdigit())
    spaces = sum(1 for c in text if c.isspace())
    symbols = len(text) - letters - digits - spaces
    words = len(re.findall(r"\b[\w'-]+\b", text))
    return {
        "characters": len(text),
        "characters_no_spaces": len(text) - spaces,
        "letters": letters,
        "digits": digits,
        "spaces": spaces,
        "symbols": symbols,
        "words": words,
        "lines": len(text.splitlines()) if text else 0,
        "utf8_bytes": len(text.encode("utf-8")),
    }


def _split_words_for_case(text: str) -> List[str]:
    # Split camelCase / snake_case / kebab-case / whitespace
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    spaced = re.sub(r"[_-]+", " ", spaced)
    return [w for w in re.split(r"\s+", spaced.strip()) if w]


def convert_case(text: str, mode: str) -> dict:
    m = mode.lower().strip()
    if m == "upper":
        result = text.upper()
    elif m == "lower":
        result = text.lower()
    elif m == "title":
        result = text.title()
    elif m == "sentence":
        result = re.sub(
            r"(^\s*[a-z])|([.!?]\s+[a-z])",
            lambda match: match.group(0).upper(),
            text.lower(),
        )
    elif m == "camel":
        words = _split_words_for_case(text)
        result = (
            words[0].lower() + "".join(w.capitalize() for w in words[1:])
            if words
            else ""
        )
    elif m == "pascal":
        words = _split_words_for_case(text)
        result = "".join(w.capitalize() for w in words)
    elif m == "snake":
        lines = []
        for line in text.splitlines():
            words = _split_words_for_case(line)
            lines.append("_".join(w.lower() for w in words))
        result = "\n".join(lines)
    elif m == "kebab":
        lines = []
        for line in text.splitlines():
            words = _split_words_for_case(line)
            lines.append("-".join(w.lower() for w in words))
        result = "\n".join(lines)
    elif m == "constant":
        lines = []
        for line in text.splitlines():
            words = _split_words_for_case(line)
            lines.append("_".join(w.upper() for w in words))
        result = "\n".join(lines)
    elif m == "alternating":
        out = []
        idx = 0
        for ch in text:
            if ch.isalpha():
                out.append(ch.upper() if idx % 2 == 0 else ch.lower())
                idx += 1
            else:
                out.append(ch)
        result = "".join(out)
    elif m == "inverse":
        result = text.swapcase()
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported case mode '{mode}'.")

    return {"result": result, "mode": m}


def compare_texts(text_a: str, text_b: str, ignore_case: bool = False, ignore_whitespace: bool = False) -> dict:
    lines_a = text_a.splitlines()
    lines_b = text_b.splitlines()

    def norm(s: str) -> str:
        out = s.strip() if ignore_whitespace else s
        if ignore_whitespace:
            out = re.sub(r"\s+", " ", out)
        return out.lower() if ignore_case else out

    norm_a = [norm(l) for l in lines_a]
    norm_b = [norm(l) for l in lines_b]

    matcher = difflib.SequenceMatcher(None, norm_a, norm_b)
    similarity = round(matcher.ratio() * 100, 1)

    diff_rows = []
    added = 0
    removed = 0
    unchanged = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for a_i, b_i in zip(range(i1, i2), range(j1, j2)):
                diff_rows.append(
                    {"type": "equal", "line_a": a_i + 1, "line_b": b_i + 1, "text_a": lines_a[a_i], "text_b": lines_b[b_i]}
                )
                unchanged += 1
        elif tag == "delete":
            for a_i in range(i1, i2):
                diff_rows.append({"type": "remove", "line_a": a_i + 1, "line_b": None, "text_a": lines_a[a_i], "text_b": ""})
                removed += 1
        elif tag == "insert":
            for b_i in range(j1, j2):
                diff_rows.append({"type": "add", "line_a": None, "line_b": b_i + 1, "text_a": "", "text_b": lines_b[b_i]})
                added += 1
        elif tag == "replace":
            max_len = max(i2 - i1, j2 - j1)
            for k in range(max_len):
                has_a = (i1 + k) < i2
                has_b = (j1 + k) < j2
                diff_rows.append(
                    {
                        "type": "modify",
                        "line_a": (i1 + k + 1) if has_a else None,
                        "line_b": (j1 + k + 1) if has_b else None,
                        "text_a": lines_a[i1 + k] if has_a else "",
                        "text_b": lines_b[j1 + k] if has_b else "",
                    }
                )
                if has_a:
                    removed += 1
                if has_b:
                    added += 1

    unified = "\n".join(
        difflib.unified_diff(lines_a, lines_b, fromfile="Original", tofile="Modified", lineterm="")
    )

    return {
        "similarity_percent": similarity,
        "added_lines": added,
        "removed_lines": removed,
        "unchanged_lines": unchanged,
        "rows": diff_rows,
        "unified_diff": unified,
    }


def remove_duplicate_lines(
    text: str,
    case_sensitive: bool = True,
    trim_whitespace: bool = True,
    remove_empty: bool = False,
    sort_result: bool = False,
) -> dict:
    lines = text.splitlines()
    original_count = len(lines)
    seen = set()
    kept = []

    for line in lines:
        processed = line.strip() if trim_whitespace else line
        if remove_empty and not processed.strip():
            continue
        key = processed if case_sensitive else processed.lower()
        if key not in seen:
            seen.add(key)
            kept.append(processed)

    if sort_result:
        kept.sort(key=(lambda s: s) if case_sensitive else (lambda s: s.lower()))

    return {
        "result": "\n".join(kept),
        "original_lines": original_count,
        "unique_lines": len(kept),
        "removed_lines": original_count - len(kept),
    }


def clean_text(
    text: str,
    remove_extra_spaces: bool = True,
    trim_lines: bool = True,
    remove_empty_lines: bool = False,
    strip_html: bool = False,
    remove_urls: bool = False,
    remove_emails: bool = False,
    remove_numbers: bool = False,
    remove_punctuation: bool = False,
    remove_line_breaks: bool = False,
) -> dict:
    out = text.replace("\r\n", "\n").replace("\r", "\n")
    if strip_html:
        out = re.sub(r"<[^>]+>", "", out)
        out = html.unescape(out)
    if remove_urls:
        out = re.sub(r"https?://\S+|www\.\S+", "", out)
    if remove_emails:
        out = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "", out)
    if remove_numbers:
        out = re.sub(r"\d+", "", out)
    if remove_punctuation:
        out = re.sub(r"[^\w\s\n]", "", out)

    if remove_line_breaks:
        out = re.sub(r"\n+", " ", out)
    else:
        lines = out.split("\n")
        if trim_lines:
            lines = [l.strip() for l in lines]
        if remove_empty_lines:
            lines = [l for l in lines if l.strip()]
        out = "\n".join(lines)

    if remove_extra_spaces:
        out = "\n".join(re.sub(r"[ \t]{2,}", " ", line) for line in out.split("\n"))

    return {
        "result": out,
        "original_length": len(text),
        "cleaned_length": len(out),
        "chars_removed": max(0, len(text) - len(out)),
    }


def _make_sentence(min_words: int = 7, max_words: int = 16) -> str:
    n = random.randint(min_words, max_words)
    words = [random.choice(LOREM_WORDS) for _ in range(n)]
    words[0] = words[0].capitalize()
    return " ".join(words) + "."


def generate_lorem_ipsum(
    count: int = 3,
    unit: str = "paragraphs",
    start_with_lorem: bool = True,
    html_wrap: bool = False,
) -> dict:
    count = max(1, min(100, int(count)))
    u = unit.lower().strip()
    if u == "words":
        pool = []
        if start_with_lorem:
            pool.extend(["Lorem", "ipsum", "dolor", "sit", "amet"])
        while len(pool) < count:
            pool.append(random.choice(LOREM_WORDS))
        text = " ".join(pool[:count])
        output = f"<p>{text}</p>" if html_wrap else text
    elif u == "sentences":
        sentences = []
        if start_with_lorem:
            sentences.append(CLASSIC_OPENING)
        while len(sentences) < count:
            sentences.append(_make_sentence())
        sentences = sentences[:count]
        output = " ".join(f"<p>{s}</p>" for s in sentences) if html_wrap else " ".join(sentences)
    else:  # paragraphs
        paragraphs = []
        for i in range(count):
            s_list = []
            if i == 0 and start_with_lorem:
                s_list.append(CLASSIC_OPENING)
            target_s = random.randint(4, 6)
            while len(s_list) < target_s:
                s_list.append(_make_sentence())
            paragraphs.append(" ".join(s_list))
        output = (
            "\n".join(f"<p>{p}</p>" for p in paragraphs)
            if html_wrap
            else "\n\n".join(paragraphs)
        )

    return {
        "text": output,
        "unit": u,
        "count": count,
        "word_count": len(re.findall(r"\b\w+\b", re.sub(r"<[^>]+>", "", output))),
    }
