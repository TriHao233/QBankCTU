from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable

from modules.generation.schemas import GeneratedQuestion, GenerationRejection


POSTPROCESSOR_VERSION = "question-post-v5"
MAX_QUESTION_CODE_LINES = 12
MAX_QUESTION_CODE_CHARS = 800
MAX_TRUE_FALSE_LENGTH = 320
MAX_SOURCE_KEYWORDS = 6
MIN_SOURCE_CONTEXT_CHARS = 24
MIN_SOURCE_CONTEXT_WORDS = 4
_EVIDENCE_STOPWORDS = {
    "câu", "hỏi", "theo", "trong", "ngoài", "cho", "với", "một", "những", "các",
    "nội", "dung", "kiến", "thức", "phần", "được", "của", "và", "hoặc", "khi",
    "nếu", "vì", "do", "là", "có", "không", "này", "đó", "để", "từ", "về",
    "như", "sau", "trước", "giữa", "cùng", "chỉ", "rằng", "thì", "đã", "sẽ",
    "bằng", "trên", "dưới", "hay", "còn", "rất", "nhiều", "ít", "hơn", "nhất",
    "the", "and", "or", "for", "with", "from", "that", "this", "are", "was",
}


@dataclass(frozen=True)
class DuplicateStats:
    exact: int = 0
    near: int = 0

    @property
    def total(self) -> int:
        return self.exact + self.near


def normalize_exact_text(value: str) -> str:
    """Normalize only representation details; accents and punctuation stay intact."""
    normalized = unicodedata.normalize("NFC", str(value or "")).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def fold_vietnamese_ocr(value: str) -> str:
    """Accent-folded compact form for matching lightly corrected OCR quotes."""

    decomposed = unicodedata.normalize("NFD", normalize_exact_text(value))
    without_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"[\W_]+", "", without_marks, flags=re.UNICODE)


def contains_exact_text(container: str, expected: str) -> bool:
    normalized_expected = normalize_exact_text(expected)
    if not normalized_expected:
        return False
    normalized_container = normalize_exact_text(container)
    pattern = rf"(?<!\w){re.escape(normalized_expected)}(?!\w)"
    if re.search(pattern, normalized_container, flags=re.UNICODE) is not None:
        return True

    # OCR/PDF extraction can split a Vietnamese word at different positions
    # (for example ``n ày`` versus ``nà y``). Keep accents and character order
    # strict while ignoring only separators so grounded quotes still match.
    compact_expected = re.sub(r"[\W_]+", "", normalized_expected, flags=re.UNICODE)
    compact_container = re.sub(r"[\W_]+", "", normalized_container, flags=re.UNICODE)
    if len(compact_expected) >= 12 and compact_expected in compact_container:
        return True
    # Scanned PDFs often confuse diacritics (dể/để, dịnh/định). Allow a folded
    # match only for longer quotes so short accidental collisions stay rejected.
    folded_expected = fold_vietnamese_ocr(expected)
    folded_container = fold_vietnamese_ocr(container)
    return len(folded_expected) >= 24 and folded_expected in folded_container


def _context_evidence_sections(context_text: str) -> list[str]:
    """Extract only the RAG payload after each `Nội dung:` label."""
    sections = [
        match.strip()
        for match in re.findall(
            r"(?:^|\n)Nội dung:\s*(.*?)(?=\n\s*---\s*(?:\n|$)|\Z)",
            str(context_text or ""),
            flags=re.DOTALL,
        )
        if match.strip()
    ]
    if sections:
        return sections
    # Compatibility for older/exported contexts that omit the Nội dung label.
    fallback = str(context_text or "").strip()
    return [fallback] if fallback else []


def _is_substantive_source_context(value: str) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    without_heading_marker = re.sub(r"^#+\s*", "", text).strip()
    if "\n" not in text and text.lstrip().startswith("#"):
        return False
    words = re.findall(r"\w+", without_heading_marker, flags=re.UNICODE)
    return len(without_heading_marker) >= MIN_SOURCE_CONTEXT_CHARS and len(words) >= MIN_SOURCE_CONTEXT_WORDS


def question_fingerprint(question: str) -> str:
    normalized = normalize_exact_text(question)
    normalized = re.sub(r"[_\W]+", " ", normalized, flags=re.UNICODE)
    return re.sub(r"\s+", " ", normalized).strip()


def _near_duplicate(first: str, second: str) -> bool:
    if not first or not second:
        return False
    if first == second:
        return True

    first_tokens = set(first.split())
    second_tokens = set(second.split())
    union = first_tokens | second_tokens
    jaccard = len(first_tokens & second_tokens) / len(union) if union else 0.0
    containment = (
        len(first_tokens & second_tokens) / min(len(first_tokens), len(second_tokens))
        if first_tokens and second_tokens
        else 0.0
    )
    sequence_ratio = SequenceMatcher(None, first, second).ratio()

    # Short statements share many generic words, so use the stricter sequence gate.
    if min(len(first_tokens), len(second_tokens)) < 5:
        return sequence_ratio >= 0.96
    return (
        jaccard >= 0.88
        or sequence_ratio >= 0.94
        or (
            containment >= 0.92
            and abs(len(first_tokens) - len(second_tokens)) <= 4
        )
    )


def _plausible_near_duplicate(first: str, second: str) -> bool:
    """Cheap prefilter before the more expensive SequenceMatcher comparison."""
    first_tokens = set(first.split())
    second_tokens = set(second.split())
    if not first_tokens or not second_tokens:
        return False
    length_ratio = min(len(first), len(second)) / max(len(first), len(second))
    if length_ratio < 0.55:
        return False
    overlap = len(first_tokens & second_tokens) / min(len(first_tokens), len(second_tokens))
    return overlap >= 0.5


def filter_duplicate_questions(
    questions: list[GeneratedQuestion],
    seen_question_fingerprints: set[str],
    *,
    limit: int,
    keep_duplicates: bool = False,
) -> tuple[list[GeneratedQuestion], DuplicateStats]:
    kept: list[GeneratedQuestion] = []
    exact_count = 0
    near_count = 0

    for question in questions:
        fingerprint = question_fingerprint(question.question)
        if not fingerprint or fingerprint in seen_question_fingerprints:
            exact_count += 1
            if keep_duplicates:
                question.validation_warnings.append(
                    "Câu này có nội dung trùng với câu đã có hoặc câu vừa sinh."
                )
                kept.append(question)
                if len(kept) >= limit:
                    break
            continue
        if any(
            _near_duplicate(fingerprint, seen)
            for seen in seen_question_fingerprints
            if _plausible_near_duplicate(fingerprint, seen)
        ):
            near_count += 1
            if keep_duplicates:
                question.validation_warnings.append(
                    "Câu này gần giống một câu đã có hoặc câu vừa sinh."
                )
                kept.append(question)
                if len(kept) >= limit:
                    break
            continue
        seen_question_fingerprints.add(fingerprint)
        kept.append(question)
        if len(kept) >= limit:
            break

    return kept, DuplicateStats(exact=exact_count, near=near_count)


def _rejection(
    code: str,
    message: str,
    *,
    item: dict,
    candidate_index: int,
    repairable: bool,
) -> GenerationRejection:
    return GenerationRejection(
        code=code,
        message=message,
        candidate_index=candidate_index,
        question_excerpt=str(item.get("question") or "")[:180],
        repairable=repairable,
    )


_META_QUESTION_PREFIX = re.compile(
    r"^\s*(?:theo\s+(?:nội\s*dung|đoạn\s*văn|tài\s*liệu|context|ngữ\s*cảnh)"
    r"(?:\s+(?:trên|sau|dưới\s*đây|đã\s*cho))?|dựa\s+vào\s+(?:nội\s*dung|đoạn\s*văn|tài\s*liệu)"
    r"(?:\s+(?:trên|sau|dưới\s*đây))?)\s*[,:\-–]?\s*",
    flags=re.IGNORECASE,
)

# Meta/learning-objective stems that pass format/grounding but have little theory value.
_OBJECTIVE_QUESTION_PATTERN = re.compile(
    r"(?i)\b(?:"
    r"sau\s+khi\s+học\s+xong|"
    r"mục\s*tiêu\s+(?:của\s+)?(?:chương|môn|học\s*phần)|"
    r"phần\s+chính\s+của\s+chương|"
    r"sinh\s+viên\s+(?:cần|phải)\s+(?:đạt|nắm)|"
    r"nắm\s+vững\s+vấn\s+đề\s+nào|"
    r"yếu\s+tố\s+nào\s+được\s+coi\s+là\s+nền\s+tảng\s+để\s+sinh\s+viên|"
    r"cần\s+đạt\s+được\s+mục\s*tiêu"
    r")\b"
)

_OBJECTIVE_EVIDENCE_PATTERN = re.compile(
    r"(?i)\b(?:"
    r"sau\s+khi\s+học\s+xong|"
    r"mục\s*tiêu\b|"
    r"tổng\s*kết\s+chương|"
    r"sinh\s+viên\s+(?:cần|phải)\s*:|"
    r"nắm\s+vững\s+(?:các\s+)?(?:vấn\s+đề|khái\s+niệm|kiểu)"
    r")\b"
)

_THEORY_SIGNAL_PATTERN = re.compile(
    r"(?i)\b(?:"
    r"định\s*nghĩa|là\s+một|tuân\s+theo|nguyên\s*tắc|phép\s*toán|"
    r"đặc\s*điểm|thuộc\s*tính|cấu\s*trúc|độ\s*phức\s*tạp|"
    r"lifo|fifo|o\s*\(|thời\s*gian|bộ\s*nhớ|con\s*trỏ|nút|"
    r"chèn|xóa|xoá|tìm\s*kiếm|duyệt|cài\s*đặt"
    r")\b"
)


def sanitize_generated_question_text(question: str) -> str:
    """Strip meta source-referencing prefixes the model often prepends."""

    cleaned = str(question or "").strip()
    previous = None
    while previous != cleaned:
        previous = cleaned
        cleaned = _META_QUESTION_PREFIX.sub("", cleaned).strip()
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def _best_evidence_span(source_context: str, evidence_sections: list[str]) -> str | None:
    """Map a near-verbatim quote onto the actual RAG evidence text when possible.

    Keeps grounding strict: the returned span must already exist in CONTEXT as an
    exact substring (after whitespace-insensitive matching via contains_exact_text).
    Useful when the model collapses newlines/spacing from a code or OCR passage.
    """

    quote = str(source_context or "").strip()
    if not quote or not evidence_sections:
        return None
    if any(contains_exact_text(section, quote) for section in evidence_sections):
        return quote

    folded_quote = fold_vietnamese_ocr(quote)
    if len(folded_quote) < 24:
        return None

    best: tuple[float, str] | None = None
    for section in evidence_sections:
        windows = re.split(r"(?<=[\.\!\?…])\s+|\n+", section)
        windows.append(section.strip())
        for window in windows:
            window = window.strip()
            if len(window) < 24:
                continue
            # Always return an exact evidence window, never the model paraphrase.
            if not contains_exact_text(section, window):
                continue
            window_folded = fold_vietnamese_ocr(window)
            if len(window_folded) < 24:
                continue
            if folded_quote in window_folded or window_folded in folded_quote:
                score = 1.0
            else:
                score = SequenceMatcher(None, folded_quote, window_folded).ratio()
            if score < 0.82:
                continue
            if best is None or score > best[0]:
                best = (score, window)
    return best[1] if best else None


def _shared_keyword_candidates(source_context: str, statement: str) -> list[str]:
    """Pick short evidence phrases that already appear in the statement."""

    source = str(source_context or "").strip()
    text = str(statement or "").strip()
    if not source or not text:
        return []
    tokens = re.findall(r"[\w\(\)\-/]+(?:\s+[\w\(\)\-/]+){0,3}", source, flags=re.UNICODE)
    ranked: list[tuple[int, str]] = []
    seen: set[str] = set()
    for token in tokens:
        value = re.sub(r"\s+", " ", token).strip(" ,;:.")
        key = normalize_exact_text(value)
        if len(value) < 4 or key in seen:
            continue
        if contains_exact_text(source, value) and contains_exact_text(text, value):
            seen.add(key)
            ranked.append((len(value), value))
    ranked.sort(reverse=True)
    return [value for _, value in ranked[:MAX_SOURCE_KEYWORDS]]


def _significant_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[\w\(\)\-/]+", normalize_exact_text(text), flags=re.UNICODE)
    return {
        token
        for token in tokens
        if len(token) >= 3 and token not in _EVIDENCE_STOPWORDS and not token.isdigit()
    }


def _correct_answer_text(item: dict) -> str:
    options = item.get("options")
    answer = str(item.get("correct_answer") or "").strip()
    if not answer:
        return ""
    primary = answer.split(",")[0].strip()
    if isinstance(options, dict):
        value = options.get(primary)
        if value is None and primary.upper() in options:
            value = options.get(primary.upper())
        if value is not None:
            return str(value).strip()
    return answer


def _candidate_evidence_spans(section: str) -> list[str]:
    text = str(section or "").strip()
    if not text:
        return []
    spans = [
        part.strip()
        for part in re.split(r"(?<=[\.\!\?…])\s+|\n+", text)
        if part and part.strip()
    ]
    # Also keep short multi-sentence windows for denser theory paragraphs.
    for index in range(len(spans) - 1):
        joined = f"{spans[index]} {spans[index + 1]}".strip()
        if MIN_SOURCE_CONTEXT_CHARS <= len(joined) <= 420:
            spans.append(joined)
    return spans


def reattach_supporting_evidence(item: dict, *, context_text: str) -> str | None:
    """Find a verbatim theory span in CONTEXT that supports an otherwise valid question.

    Used when the model wrote a usable stem/options but cited an overview/objective
    passage (or a paraphrase) that cannot ground the answer.
    """

    sections = _context_evidence_sections(context_text)
    if not sections:
        return None
    question = str(item.get("question") or "").strip()
    answer_text = _correct_answer_text(item)
    explanation = str(item.get("explanation") or "").strip()
    query_tokens = _significant_tokens(f"{question} {answer_text} {explanation}")
    answer_tokens = _significant_tokens(answer_text)
    if len(query_tokens) < 2:
        return None

    best: tuple[float, str] | None = None
    for section in sections:
        for span in _candidate_evidence_spans(section):
            if not _is_substantive_source_context(span):
                continue
            if _evidence_is_learning_objective_list(span):
                continue
            if not contains_exact_text(section, span) and fold_vietnamese_ocr(span) not in fold_vietnamese_ocr(section):
                # Prefer spans that remain recoverable as evidence substrings.
                if len(fold_vietnamese_ocr(span)) < 24:
                    continue
            span_tokens = _significant_tokens(span)
            overlap = query_tokens & span_tokens
            answer_hits = answer_tokens & span_tokens
            if not answer_hits and len(overlap) < 3:
                continue
            if answer_tokens and not answer_hits and len(overlap) < 4:
                continue
            score = float(len(overlap) + (2 * len(answer_hits)))
            # Slight preference for shorter precise quotes over long overviews.
            score += max(0.0, 1.5 - (len(span) / 300.0))
            if best is None or score > best[0]:
                best = (score, span)
    if not best or best[0] < 3.0:
        return None
    return best[1]


def prepare_candidate_for_validation(item: dict, *, context_text: str, question_type: str | None = None) -> dict:
    """Best-effort local repairs before schema/grounding checks."""

    prepared = dict(item)
    prepared["question"] = sanitize_generated_question_text(str(prepared.get("question") or ""))
    source_context = str(prepared.get("source_context") or "").strip()
    source_context = re.sub(
        r"^Nội dung:\s*(?:\.{3}|…)?\s*",
        "",
        source_context,
        count=1,
        flags=re.IGNORECASE,
    )
    evidence_sections = _context_evidence_sections(context_text)
    aligned = _best_evidence_span(source_context, evidence_sections)
    if aligned:
        source_context = aligned
    needs_reattach = (
        not source_context
        or _evidence_is_learning_objective_list(source_context)
        or not any(contains_exact_text(section, source_context) for section in evidence_sections)
    )
    if not needs_reattach and evidence_sections:
        answer_tokens = _significant_tokens(_correct_answer_text(prepared))
        span_tokens = _significant_tokens(source_context)
        # Keep a weak overview citation from blocking an otherwise grounded MCQ
        # when the cited span shares no answer terms with the correct option.
        if answer_tokens and not (answer_tokens & span_tokens):
            needs_reattach = True
    if needs_reattach:
        replacement = reattach_supporting_evidence(prepared, context_text=context_text)
        if replacement:
            source_context = replacement
    prepared["source_context"] = source_context

    raw_keywords = prepared.get("source_keywords")
    cleaned_keywords: list[str] = []
    if isinstance(raw_keywords, list):
        for keyword in raw_keywords:
            if not isinstance(keyword, str):
                continue
            value = keyword.strip()
            if not value:
                continue
            if contains_exact_text(source_context, value) and contains_exact_text(
                prepared["question"], value
            ):
                cleaned_keywords.append(value)
    if question_type == "dung_sai" and not cleaned_keywords:
        cleaned_keywords = _shared_keyword_candidates(source_context, prepared["question"])
    elif question_type != "dung_sai":
        # Non-TF keywords are optional; keep evidence-grounded values even when
        # they are absent from the stem so highlighting still works.
        if isinstance(raw_keywords, list):
            for keyword in raw_keywords:
                if not isinstance(keyword, str):
                    continue
                value = keyword.strip()
                if (
                    value
                    and contains_exact_text(source_context, value)
                    and value not in cleaned_keywords
                ):
                    cleaned_keywords.append(value)
    prepared["source_keywords"] = cleaned_keywords[:MAX_SOURCE_KEYWORDS]
    return attach_missing_question_code(prepared)


def validate_source_grounding(
    item: dict,
    *,
    context_text: str,
    question_type: str,
    candidate_index: int,
) -> list[GenerationRejection]:
    errors: list[GenerationRejection] = []
    source_context = str(item.get("source_context") or "").strip()
    # Small Ollama models sometimes copy the RAG wrapper together with the
    # evidence. Remove only that wrapper; the quote must still match content.
    source_context = re.sub(
        r"^Nội dung:\s*(?:\.{3}|…)?\s*",
        "",
        source_context,
        count=1,
        flags=re.IGNORECASE,
    )
    evidence_sections = _context_evidence_sections(context_text)
    aligned = _best_evidence_span(source_context, evidence_sections)
    if aligned:
        source_context = aligned
    item["source_context"] = source_context
    statement = str(item.get("question") or "").strip()

    if not source_context:
        errors.append(
            _rejection(
                "SOURCE_CONTEXT_MISSING",
                "Thiếu trích dẫn source_context để đối chiếu với ngữ cảnh RAG.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
        return errors
    if not any(contains_exact_text(section, source_context) for section in evidence_sections):
        errors.append(
            _rejection(
                "SOURCE_CONTEXT_NOT_IN_CONTENT",
                "source_context phải là trích dẫn nguyên văn từ phần Nội dung của RAG, không phải mục lục.",
                item=item,
                candidate_index=candidate_index,
                repairable=False,
            )
        )
    if not _is_substantive_source_context(source_context):
        errors.append(
            _rejection(
                "SOURCE_CONTEXT_TOO_SHORT",
                "source_context phải là một đoạn nội dung cụ thể, không được chỉ là tiêu đề chương/mục.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )

    raw_keywords = item.get("source_keywords")
    keywords = raw_keywords if isinstance(raw_keywords, list) else []
    invalid_keyword_types = [keyword for keyword in keywords if not isinstance(keyword, str)]
    keywords = [keyword.strip() for keyword in keywords if isinstance(keyword, str) and keyword.strip()]
    if question_type != "dung_sai":
        # Keywords are optional highlighting metadata for non true/false
        # questions. Keep only grounded values instead of rejecting an
        # otherwise traceable question because the model returned noisy tags.
        keywords = [
            keyword
            for keyword in keywords
            if contains_exact_text(source_context, keyword)
        ][:MAX_SOURCE_KEYWORDS]
        item["source_keywords"] = keywords
        invalid_keyword_types = []
    if invalid_keyword_types:
        errors.append(
            _rejection(
                "SOURCE_KEYWORDS_INVALID",
                "source_keywords chỉ được chứa chuỗi không rỗng.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if question_type == "dung_sai" and not keywords:
        errors.append(
            _rejection(
                "SOURCE_KEYWORDS_MISSING",
                "Câu Đúng/Sai phải khai báo ít nhất một keyword neo từ nguồn.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if question_type == "dung_sai" and len(keywords) > MAX_SOURCE_KEYWORDS:
        errors.append(
            _rejection(
                "TOO_MANY_SOURCE_KEYWORDS",
                f"Chỉ cho phép tối đa {MAX_SOURCE_KEYWORDS} keyword nguồn.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )

    mutation = item.get("false_mutation") if question_type == "dung_sai" else None
    mutation_original = (
        str((mutation or {}).get("original") or "").strip()
        if isinstance(mutation, dict)
        else ""
    )
    for keyword in keywords[:MAX_SOURCE_KEYWORDS]:
        if not contains_exact_text(source_context, keyword):
            errors.append(
                _rejection(
                    "KEYWORD_NOT_IN_EVIDENCE",
                    f"Keyword '{keyword}' không xuất hiện chính xác trong source_context.",
                    item=item,
                    candidate_index=candidate_index,
                    repairable=False,
                )
            )
        elif question_type == "dung_sai" and not contains_exact_text(statement, keyword):
            # False statements may mutate the keyword itself; allow the original
            # evidence keyword when it is the recorded mutation.original.
            answer = str(item.get("correct_answer") or "").strip()
            mutated_keyword = (
                answer == "B"
                and mutation_original
                and normalize_exact_text(keyword) == normalize_exact_text(mutation_original)
            )
            if not mutated_keyword:
                errors.append(
                    _rejection(
                        "KEYWORD_NOT_IN_STATEMENT",
                        f"Keyword '{keyword}' chưa được dùng nguyên dạng trong mệnh đề Đúng/Sai.",
                        item=item,
                        candidate_index=candidate_index,
                        repairable=True,
                    )
                )

    if question_type == "dung_sai":
        answer = str(item.get("correct_answer") or "").strip()
        mutation = item.get("false_mutation")
        if answer == "B":
            if not isinstance(mutation, dict):
                errors.append(
                    _rejection(
                        "FALSE_MUTATION_MISSING",
                        "Câu Sai phải mô tả một phép biến đổi có kiểm soát từ evidence.",
                        item=item,
                        candidate_index=candidate_index,
                        repairable=True,
                    )
                )
            else:
                original = str(mutation.get("original") or "").strip()
                replacement = str(mutation.get("replacement") or "").strip()
                field = str(mutation.get("field") or "").strip()
                if not field or not original or not replacement or normalize_exact_text(original) == normalize_exact_text(replacement):
                    errors.append(
                        _rejection(
                            "FALSE_MUTATION_INVALID",
                            "false_mutation phải có field, original và replacement khác nhau.",
                            item=item,
                            candidate_index=candidate_index,
                            repairable=True,
                        )
                    )
                else:
                    if not contains_exact_text(source_context, original):
                        errors.append(
                            _rejection(
                                "MUTATION_ORIGINAL_NOT_IN_EVIDENCE",
                                "Giá trị original của câu Sai không có trong source_context.",
                                item=item,
                                candidate_index=candidate_index,
                                repairable=False,
                            )
                        )
                    if not contains_exact_text(statement, replacement):
                        errors.append(
                            _rejection(
                                "MUTATION_REPLACEMENT_NOT_IN_STATEMENT",
                                "Giá trị replacement của câu Sai không có trong mệnh đề.",
                                item=item,
                                candidate_index=candidate_index,
                                repairable=True,
                            )
                        )
        elif mutation not in (None, {}):
            errors.append(
                _rejection(
                    "TRUE_STATEMENT_HAS_MUTATION",
                    "Câu có đáp án Đúng không được khai báo false_mutation.",
                    item=item,
                    candidate_index=candidate_index,
                    repairable=True,
                )
            )

    return errors


def _looks_like_code_evidence(text: str) -> bool:
    sample = str(text or "")
    if "```" in sample:
        return True
    code_hits = sum(
        1
        for token in (
            "{",
            "}",
            ";",
            "void ",
            "int ",
            "return ",
            "#include",
            "while (",
            "for (",
            "if (",
        )
        if token in sample
    )
    return code_hits >= 3


def attach_missing_question_code(item: dict) -> dict:
    """If the stem refers to code but omits a fence, attach evidence code in-place."""

    prepared = dict(item)
    question = str(prepared.get("question") or "")
    blocks = re.findall(r"```[^\n`]*\n([\s\S]*?)```", question)
    if blocks and any(block.strip() for block in blocks):
        return prepared
    prose = re.sub(r"```[\s\S]*?```", "", question)
    depends_on_code = re.search(
        r"(?:đoạn\s+(?:mã|code)|mã nguồn|chương trình)\s+(?:sau|dưới đây|này|trên)"
        r"|(?:cho|xét)\s+(?:đoạn\s+)?(?:mã|code|chương trình)"
        r"|(?:kết quả|đầu ra|tìm lỗi|thực thi|chạy)\b[^.?!\n]{0,80}\bđoạn\s+(?:mã|code)",
        prose,
        flags=re.IGNORECASE,
    )
    source = str(prepared.get("source_context") or "").strip()
    if not depends_on_code or not _looks_like_code_evidence(source):
        return prepared
    lines = [line.rstrip() for line in source.splitlines()]
    non_empty = [line for line in lines if line.strip()]
    clipped = non_empty[:MAX_QUESTION_CODE_LINES]
    code = "\n".join(clipped).strip()
    if not code or len(code) > MAX_QUESTION_CODE_CHARS:
        code = code[:MAX_QUESTION_CODE_CHARS].rstrip()
    if not code:
        return prepared
    stem = re.sub(
        r"\bđoạn\s+mã\s+trên\b",
        "đoạn mã sau",
        question,
        flags=re.IGNORECASE,
    ).strip()
    prepared["question"] = f"{stem}\n```c\n{code}\n```"
    return prepared


def validate_question_code(item: dict, *, candidate_index: int) -> list[GenerationRejection]:
    question = str(item.get("question") or "")
    blocks = re.findall(r"```[^\n`]*\n([\s\S]*?)```", question)
    prose = re.sub(r"```[\s\S]*?```", "", question)
    depends_on_code = re.search(
        r"(?:đoạn\s+(?:mã|code)|mã nguồn|chương trình)\s+(?:sau|dưới đây|này|trên)"
        r"|(?:cho|xét)\s+(?:đoạn\s+)?(?:mã|code|chương trình)"
        r"|(?:kết quả|đầu ra|tìm lỗi|thực thi|chạy)\b[^.?!\n]{0,80}\bđoạn\s+(?:mã|code)",
        prose,
        flags=re.IGNORECASE,
    )
    if depends_on_code and (not blocks or not any(block.strip() for block in blocks)):
        return [_rejection(
            "QUESTION_CODE_MISSING",
            "Câu hỏi tham chiếu mã nhưng thiếu khối mã trong question. Kèm mã nguồn đủ dữ kiện "
            "trong khối ```, tối đa 12 dòng không trống và 800 ký tự; không thay bằng source_context.",
            item=item, candidate_index=candidate_index, repairable=True,
        )]
    code = "\n".join(block.strip() for block in blocks)
    if len(code) > MAX_QUESTION_CODE_CHARS or sum(bool(line.strip()) for line in code.splitlines()) > MAX_QUESTION_CODE_LINES:
        return [_rejection(
            "QUESTION_CODE_TOO_LONG",
            "Rút đoạn mã về tối đa 12 dòng không trống và 800 ký tự, vẫn giữ đủ dữ kiện để trả lời.",
            item=item, candidate_index=candidate_index, repairable=True,
        )]
    return []


def _evidence_is_learning_objective_list(source_context: str) -> bool:
    """True when evidence is mostly chapter/course objective framing, not theory prose."""

    text = str(source_context or "").strip()
    if not text:
        return False
    normalized = normalize_exact_text(text)
    theory_hits = len(_THEORY_SIGNAL_PATTERN.findall(normalized))
    if re.search(
        r"(?i)^\s*[-•¾]?\s*nắm\s+vững(?:\s+và\s+cài\s+đặt)?\s+được\b",
        text,
    ) and theory_hits <= 1:
        return True
    objective_hits = len(_OBJECTIVE_EVIDENCE_PATTERN.findall(normalized))
    if objective_hits == 0:
        return False
    bulletish = normalized.count("-") + normalized.count("•")
    # Objective lists often have several "nắm vững" bullets and little operational theory.
    if theory_hits <= 1 and (bulletish >= 2 or objective_hits >= 2):
        return True
    folded = fold_vietnamese_ocr(text)
    if "sau khi học xong" in normalized or "tongketchuong" in folded:
        return theory_hits <= 2 and objective_hits >= 1
    return False


def validate_pedagogical_value(
    item: dict,
    *,
    candidate_index: int,
) -> list[GenerationRejection]:
    """Reject technically grounded but pedagogically empty objective/meta questions."""

    errors: list[GenerationRejection] = []
    question = str(item.get("question") or "").strip()
    source_context = str(item.get("source_context") or "").strip()
    if _OBJECTIVE_QUESTION_PATTERN.search(question):
        errors.append(
            _rejection(
                "LOW_PEDAGOGICAL_VALUE",
                "Câu hỏi mang tính mục tiêu/hình thức chương thay vì kiểm tra khái niệm hoặc phép toán.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if _evidence_is_learning_objective_list(source_context):
        errors.append(
            _rejection(
                "OBJECTIVE_LIST_EVIDENCE",
                "source_context đang là đoạn Mục tiêu/Tổng kết yêu cầu học; hãy dùng đoạn lý thuyết hoặc phép toán.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    return errors


def validate_true_false_clarity(
    item: dict,
    *,
    candidate_index: int,
) -> list[GenerationRejection]:
    prose = re.sub(r"```[\s\S]*?```", "", str(item.get("question") or ""))
    statement = re.sub(r"\s+", " ", prose).strip()
    normalized = normalize_exact_text(statement)
    errors: list[GenerationRejection] = []

    if len(statement) > MAX_TRUE_FALSE_LENGTH:
        errors.append(
            _rejection(
                "STATEMENT_TOO_LONG",
                f"Mệnh đề Đúng/Sai vượt quá {MAX_TRUE_FALSE_LENGTH} ký tự.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if statement.endswith("?"):
        errors.append(
            _rejection(
                "STATEMENT_IS_QUESTION",
                "Dạng Đúng/Sai phải là mệnh đề, không phải câu nghi vấn.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if ";" in statement or re.search(r"\b(đồng thời|trong khi|tuy nhiên|nhưng)\b", normalized):
        errors.append(
            _rejection(
                "MULTIPLE_PROPOSITIONS",
                "Mệnh đề có dấu hiệu gộp nhiều nhận định độc lập.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if len(re.findall(r"\b(không|chưa|chẳng)\b", normalized)) >= 2:
        errors.append(
            _rejection(
                "DOUBLE_NEGATION",
                "Mệnh đề chứa nhiều lớp phủ định và có thể gây mơ hồ.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    if re.search(
        r"\b(theo tài liệu|theo giáo trình|nội dung trên|đoạn trên|điều này|như đã nêu|ở trên)\b",
        normalized,
    ):
        errors.append(
            _rejection(
                "CONTEXT_DEPENDENT_STATEMENT",
                "Mệnh đề phụ thuộc vào cách gọi nguồn hoặc ngữ cảnh bên ngoài.",
                item=item,
                candidate_index=candidate_index,
                repairable=True,
            )
        )
    return errors


def rejection_counts(rejections: Iterable[GenerationRejection]) -> dict[str, int]:
    counts = {"format": 0, "grounding": 0, "clarity": 0}
    for rejection in rejections:
        if rejection.code.startswith(("SOURCE_", "KEYWORD_", "FALSE_", "MUTATION_", "TRUE_STATEMENT_")):
            counts["grounding"] += 1
        elif rejection.code in {
            "STATEMENT_TOO_LONG",
            "STATEMENT_IS_QUESTION",
            "MULTIPLE_PROPOSITIONS",
            "DOUBLE_NEGATION",
            "CONTEXT_DEPENDENT_STATEMENT",
            "QUESTION_CODE_MISSING",
            "QUESTION_CODE_TOO_LONG",
            "LOW_PEDAGOGICAL_VALUE",
            "OBJECTIVE_LIST_EVIDENCE",
        }:
            counts["clarity"] += 1
        else:
            counts["format"] += 1
    return counts
