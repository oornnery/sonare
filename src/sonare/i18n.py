"""Interface languages.

The text in the code is English. Each other language is a `locale/<code>/` folder with JSON
files `{"English text": "translation"}`; anything missing shows in English. To add a language,
create the folder, copy the JSON files from `locale/pt-BR/` and translate the values.

The language is fixed when the app opens: from the `language` file in the data folder (what
Settings writes), from `SONARE_LANG` or from the system language, in that order; English otherwise.
"""

from __future__ import annotations

import json
import locale
import os
from pathlib import Path

from sonare.paths import root_dir

SOURCE = DEFAULT = 'en'  # the code's language, and the one used when nothing else is set
NAMES = {
    'pt-BR': 'Português (Brasil)',
    'en': 'English',
}  # name of each language in its own language
_FOLDER = Path(__file__).with_name('locale')
_CHOICE = root_dir() / 'language'  # one language for every profile


def available() -> list[str]:
    """The languages that exist: the code one and a folder per translation."""
    return [SOURCE, *sorted(p.name for p in _FOLDER.iterdir() if p.is_dir() and p.name != SOURCE)]


def _system() -> str:
    code = (locale.getlocale()[0] or os.environ.get('LANG', '')).lower()
    return 'pt-BR' if code.startswith('pt') else DEFAULT


def chosen() -> str:
    saved = _CHOICE.read_text(encoding='utf-8').strip() if _CHOICE.is_file() else ''
    # what was chosen in Settings wins; SONARE_LANG applies while nothing was chosen
    code = saved or os.environ.get('SONARE_LANG') or _system()
    return code if code in available() else DEFAULT


def choose(code: str) -> None:
    """Stores the language for the next start."""
    if code not in available():
        raise ValueError(f'unknown language: {code}')
    _CHOICE.parent.mkdir(parents=True, exist_ok=True)
    _CHOICE.write_text(code, encoding='utf-8')


def load(code: str) -> dict[str, str]:
    if code == SOURCE:
        return {}
    catalog: dict[str, str] = {}
    for file in sorted((_FOLDER / code).glob('*.json')):
        catalog.update(json.loads(file.read_text(encoding='utf-8')))
    return catalog


current = chosen()
_catalog = load(current)


def t(text: str, /, ctx: str = '', **values: object) -> str:
    """The text in the interface language; `t('{n} calls', n=3)` fills in after translating.

    `ctx` tells apart one English text that needs two translations: `t('Missed', ctx='plural')`
    looks up `plural|Missed` in the catalog and falls back to plain `Missed`.
    """
    found = _catalog.get(f'{ctx}|{text}', text) if ctx else _catalog.get(text, text)
    return found.format(**values) if values else found
