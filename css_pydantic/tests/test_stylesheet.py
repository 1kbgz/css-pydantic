from typing import Any, Literal, get_args, get_origin

import pytest
from pydantic import ValidationError

from css_pydantic import Declaration, Properties, StyleSheet, media, rule, stylesheet


def test_scoped_stylesheet_round_trip():
    card = rule(".card", display="grid", grid_template_columns="1fr 1fr", gap="1rem")
    mobile = media("(max-width: 40rem)", rule(".card", grid_template_columns="1fr"))
    sheet = StyleSheet(rules=(card, mobile), scope="#catalog")
    expected = """@scope (#catalog) {
.card{display:grid;grid-template-columns:1fr 1fr;gap:1rem;}
@media (max-width: 40rem){.card{grid-template-columns:1fr;}}
}"""
    assert sheet.css() == stylesheet(card, mobile, scope="#catalog") == expected
    assert StyleSheet.model_validate_json(sheet.model_dump_json()) == sheet


def test_source_order_fallbacks_and_explicit_priority():
    first = rule("p", font_size="1rem", font="inherit")
    second = rule("p", Declaration(name="display", value="-webkit-box"), display="flex")
    third = rule("p", Declaration(name="color", value="red", important=True), color="blue")
    assert stylesheet(first, second, third).splitlines() == [
        "p{font-size:1rem;font:inherit;}",
        "p{display:-webkit-box;display:flex;}",
        "p{color:red !important;color:blue;}",
    ]


def test_literal_declarations_preserve_spelling():
    result = rule(":root", Declaration(name="--Accent_Tone", value="red"), Declaration(name="future-property", value="auto"))
    assert result.css() == ":root{--Accent_Tone:red;future-property:auto;}"


def test_numbers_and_css_expressions():
    result = rule("a::before", content='""', opacity=0.5, z_index=0, width="calc(100% - 1em)", float_="left")
    assert result.css() == 'a::before{content:"";opacity:0.5;z-index:0;width:calc(100% - 1em);float:left;}'


@pytest.mark.parametrize("value", ["block", "inline grid", "list-item flow-root", "GRID", "revert-layer", "var(--layout, flex)"])
def test_display_values(value):
    assert rule("main", display=value).css() == f"main{{display:{value};}}"


def test_property_completion_and_runtime_keywords_share_the_same_catalog():
    assert "grid_template_columns" in Properties.__annotations__
    for key, hint in Properties.__annotations__.items():
        words = [word for part in get_args(hint) if get_origin(part) is Literal for word in get_args(part)]
        kwargs: Any = {key: words[0] if words else "initial"}
        assert rule("p", **kwargs).declarations[0].name == key.removesuffix("_").replace("_", "-")


@pytest.mark.parametrize("kwargs", [{"disply": "grid"}, {"position": "absolte"}, {"display": "flex grid"}, {"display": "grdi"}])
def test_unknown_properties_and_invalid_keywords(kwargs: Any):
    with pytest.raises(ValueError):
        rule("p", **kwargs)


@pytest.mark.parametrize("kwargs", [{"color": "bleu"}, {"font_weight": "1001"}, {"font_size": "-2px"}])
def test_value_validation_is_available_for_existing_stylesheets(kwargs: Any):
    sheet = StyleSheet(rules=(rule("p", **kwargs),))
    assert sheet.validate_css()[0].severity == "error"


@pytest.mark.parametrize("value", [True, None, float("nan"), float("inf"), "", "  ", "</STYLE >"])
def test_invalid_values(value: Any):
    with pytest.raises(ValidationError):
        rule("p", width=value)


def test_invalid_structure():
    with pytest.raises(ValidationError):
        rule("p")
    with pytest.raises(ValidationError):
        rule(" ", margin=0)
    with pytest.raises(ValidationError):
        Declaration(name="color: red; border", value="none")
    with pytest.raises(ValidationError):
        media("screen")
    with pytest.raises(ValidationError):
        stylesheet(scope="</Style>")
    with pytest.raises(ValidationError):
        StyleSheet.model_validate_json('{"rules": [], "typo": true}')
