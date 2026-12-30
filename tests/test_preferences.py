import pytest
from rich.color import Color

from infra_guide.preferences import THEMES, PreferencesStore


def test_hacker_is_default_theme():
    from infra_guide.preferences import DEFAULT_THEME, THEMES

    assert DEFAULT_THEME == "hacker"
    assert "hacker" in THEMES
    assert THEMES["hacker"]["brand"] == "bright_green"



def test_preferences_store_persists_theme_and_history(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    store = PreferencesStore()
    store.set_theme("forest")
    store.record_execution("plan", ["-out=tfplan"], "tofu plan -out=tfplan", "/tmp/app", 0)

    reloaded = PreferencesStore()

    assert reloaded.get_theme_name() == "forest"
    history = reloaded.get_history(limit=1)
    assert len(history) == 1
    assert history[0]["command_name"] == "plan"
    assert history[0]["args"] == ["-out=tfplan"]


def test_toggle_favorite_round_trip(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    store = PreferencesStore()
    enabled = store.toggle_favorite("plan", ["-out=tfplan"], "tofu plan -out=tfplan")
    disabled = store.toggle_favorite("plan", ["-out=tfplan"], "tofu plan -out=tfplan")

    assert enabled is True
    assert disabled is False
    assert store.get_favorites() == []


@pytest.mark.parametrize("theme", sorted(THEMES))
def test_theme_colors_are_readable_on_black(theme):
    def luminance(color):
        rgb = Color.parse(color).get_truecolor()
        parts = [v / 255 for v in rgb]
        parts = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    # "surface" colors borders with the terminal's own palette, so only check fixed colors.
    color = THEMES[theme]["surface_alt"]
    number = Color.parse(color).number
    if number is not None and number < 16:
        pytest.skip("depends on the terminal palette")
    assert (luminance(color) + 0.05) / 0.05 >= 4.5
