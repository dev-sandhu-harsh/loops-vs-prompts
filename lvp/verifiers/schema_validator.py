import json
from dataclasses import dataclass

import jsonschema


@dataclass
class ValidationResult:
    valid: bool
    feedback: str
    parse_failed: bool


def extract_json(text):
    """Recover the first balanced JSON object from a possibly chatty completion."""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def validate(text, schema):
    obj = extract_json(text)
    if obj is None:
        return ValidationResult(False, "Output is not valid JSON.", True), None
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(obj), key=lambda e: list(e.path))
    if not errors:
        return ValidationResult(True, "", False), obj
    msg = "\n".join(f"- {e.message}" for e in errors[:10])
    return ValidationResult(False, msg, False), obj
