import string

import pytest

from password_vault.generator import GeneratorOptions, generate_password, password_feedback


def test_default_password_meets_all_selected_categories():
    for _ in range(50):
        result = generate_password()
        assert len(result) == 20
        assert any(c in string.ascii_lowercase for c in result)
        assert any(c in string.ascii_uppercase for c in result)
        assert any(c in string.digits for c in result)
        assert any(c in string.punctuation for c in result)


@pytest.mark.parametrize("length", [12, 128])
def test_numeric_only_and_length_boundaries(length):
    result = generate_password(GeneratorOptions(length, False, False, True, False))
    assert len(result) == length
    assert set(result) <= set("0123456789")


@pytest.mark.parametrize("length", [0, 11, 129, True, 12.5])
def test_invalid_lengths_are_rejected(length):
    with pytest.raises(ValueError):
        generate_password(GeneratorOptions(length=length))


def test_no_categories_rejected():
    with pytest.raises(ValueError):
        generate_password(GeneratorOptions(20, False, False, False, False))


def test_feedback_is_factual_and_accepts_unicode():
    assert "3 characters" in password_feedback("密碼🔑")
    assert "strong" not in password_feedback("aaaaaaaaaaaa")
    assert "lowercase" in password_feedback("aaaaaaaaaaaa")
