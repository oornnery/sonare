"""What the config.toml editor suggests at the caret (`|`)."""

import tomllib

from sonare.settings.suggest import OPTIONS, TABLES, complete


def at(text: str, prefix: str = '') -> dict[str, str | None]:
    before, _, after = text.partition('|')
    line = before.count('\n') + 1
    column = len(before) - (before.rfind('\n') + 1) + 1
    return {c.label: c.insert for c in complete(before + after, line, column, prefix)}


def test_offers_the_keys_the_table_still_lacks():
    found = at('[settings]\nsip_port = 5070\n|\n[app]\nlanguage = "en"')
    assert found['rtp_port'] == 'rtp_port = '
    assert 'sip_port' not in found
    assert 'language' not in found


def test_offers_known_values_and_adds_quotes_only_when_missing():
    assert at('[settings]\ntransport = |')['tls'] == '"tls"'
    assert at('[settings]\ntransport = "t|"', 't') == {'tcp': 'tcp', 'tls': 'tls'}
    assert set(at('[settings]\nkey_tones = |')) == {'true', 'false'}


def test_value_with_a_dot_completes_from_the_word_at_the_caret():
    found = at('[[webhooks]]\nevents = ["call.ended", "call.inc|"]', 'inc')
    assert found == {'call.incoming': 'incoming'}


def test_tables_follow_the_brackets_and_do_not_repeat():
    assert set(at('[app]\n[|]')) == {'settings', 'appearance', 'variables.values'}
    assert 'accounts' in at('[[|]]')


def test_nothing_in_a_comment_or_an_unknown_table():
    assert at('[settings]\n# tra|', 'tra') == {}
    assert at('[other]\n|') == {}


def test_every_suggested_value_belongs_to_a_known_key():
    assert all(key in TABLES[table] for table, key in OPTIONS)


def test_editor_text_of_the_app_has_no_key_the_suggestions_lack(desk) -> None:
    desk.ui.navigate('settings')
    desk.ui.click('section-config')
    config = tomllib.loads(desk.ui.find('config-text').props['value'])
    for table in ('app', 'settings', 'appearance'):
        assert config[table].keys() <= TABLES[table].keys()
