"""Cryptographic generation and factual feedback, without strength guarantees."""

import secrets
import string
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratorOptions:
    length: int = 20
    lowercase: bool = True
    uppercase: bool = True
    digits: bool = True
    symbols: bool = True


def generate_password(options: GeneratorOptions = GeneratorOptions()) -> str:
    if type(options.length) is not int or not 12 <= options.length <= 128:
        raise ValueError("Choose a whole-number length between 12 and 128.")
    categories = [
        chars
        for enabled, chars in (
            (options.lowercase, string.ascii_lowercase),
            (options.uppercase, string.ascii_uppercase),
            (options.digits, string.digits),
            (options.symbols, string.punctuation),
        )
        if enabled
    ]
    if not categories:
        raise ValueError("Select at least one character category.")
    alphabet = "".join(categories)
    # Rejection sampling is uniform over passwords satisfying the selected rules.
    while True:
        result = "".join(secrets.choice(alphabet) for _ in range(options.length))
        if all(any(c in category for c in result) for category in categories):
            return result


def password_feedback(password: str) -> str:
    categories = [
        name
        for name, chars in (
            ("lowercase", string.ascii_lowercase),
            ("uppercase", string.ascii_uppercase),
            ("digits", string.digits),
            ("symbols", string.punctuation),
        )
        if any(c in chars for c in password)
    ]
    present = ", ".join(categories) or "no ASCII character categories"
    return f"{len(password)} characters · {present}. Length and rules do not measure guessability."
