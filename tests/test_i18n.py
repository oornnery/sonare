"""Languages: every t() text has a translation, and nothing is left over in the catalogs."""

import ast
from pathlib import Path

import pytest

from sonare import i18n

SRC = Path(i18n.__file__).parent


def marked() -> set[str]:
    """The literal texts passed to t() in the code."""
    found = set()
    for file in SRC.rglob('*.py'):
        for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == 't'
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                ctx = next((k.value for k in node.keywords if k.arg == 'ctx'), None)
                text = node.args[0].value
                found.add(f'{ctx.value}|{text}' if isinstance(ctx, ast.Constant) else text)
    return found


@pytest.mark.parametrize('code', [c for c in i18n.available() if c != i18n.SOURCE])
def test_every_marked_text_is_translated_and_nothing_is_left_over(code) -> None:
    catalog = i18n.load(code)
    texts = marked()
    assert sorted(texts - catalog.keys()) == []
    assert sorted(catalog.keys() - texts) == []


@pytest.mark.parametrize('code', [c for c in i18n.available() if c != i18n.SOURCE])
def test_translations_keep_the_same_placeholders(code) -> None:
    import string

    def fields(text: str) -> set[str]:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}

    assert [k for k, v in i18n.load(code).items() if fields(k) != fields(v)] == []


def test_missing_translation_falls_back_to_portuguese() -> None:
    assert i18n.t('texto que ninguém traduziu') == 'texto que ninguém traduziu'
    assert i18n.t('{n} chamadas ao todo aqui', n=3) == '3 chamadas ao todo aqui'
