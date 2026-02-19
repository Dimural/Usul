import re
import string
from dataclasses import dataclass


@dataclass
class ValidationResult:
    accepted: bool
    normalized_answer: str
    feedback: str


_PUNCT_TRANSLATION = str.maketrans("", "", string.punctuation)


def normalize_answer(text: str, strip_punctuation: bool = False) -> str:
    normalized = text.strip().lower()
    if strip_punctuation:
        normalized = normalized.translate(_PUNCT_TRANSLATION)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def validate_answer(validation_type: str, validator_config: dict, answer: str) -> ValidationResult:
    strip_punctuation = bool(validator_config.get("strip_punctuation", False))

    if validation_type == "ordered_sequence":
        delimiter = validator_config.get("delimiter", ",")
        expected_sequence = [normalize_answer(item, strip_punctuation) for item in validator_config.get("canonical_sequence", [])]
        given_items = [normalize_answer(item, strip_punctuation) for item in answer.split(delimiter)]
        normalized_answer = delimiter.join(given_items)

        if given_items == expected_sequence:
            return ValidationResult(True, normalized_answer, "Matched expected sequence.")

        return ValidationResult(False, normalized_answer, "Sequence order is incorrect.")

    normalized_answer = normalize_answer(answer, strip_punctuation)
    accepted_answers = [normalize_answer(item, strip_punctuation) for item in validator_config.get("accepted_answers", [])]

    if validation_type in {"exact", "multi_answer"} and normalized_answer in accepted_answers:
        return ValidationResult(True, normalized_answer, "Answer accepted.")

    return ValidationResult(False, normalized_answer, "Answer did not match expected output.")
