import pytest
from pydantic import ValidationError

from css_pydantic import (
    Color,
    CSSValue,
    Font,
    FontFamily,
    FontSize,
    FontStyle,
    FontWeight,
    Length,
    MediaCondition,
    SelectorList,
    StyleSheet,
    TextDecoration,
    TextStyle,
    TextTransform,
    rule,
    validate_property,
)


def test_length_and_color_values_round_trip():
    assert Length.from_css("12px").to_css() == "12px"
    assert Length.from_css("0").to_css() == "0px"
    assert Color.from_css("#f6f5f1").to_css() == "#f6f5f1"
    assert Color.from_css("oklch(62% 0.18 270)").to_css() == "oklch(62% 0.18 270)"


def test_font_family_preserves_quoted_generic_name():
    value = FontFamily.from_css('"Source Serif 4", "serif", serif')
    assert value.to_css() == '"Source Serif 4", "serif", serif'
    assert FontFamily.from_css(r"A\26 B, sans-serif").to_css() == '"A&B", sans-serif'


def test_font_shorthand_round_trip():
    value = Font.from_css('italic small-caps 650 16px/1.45 "Source Serif 4", serif')
    assert Font.from_css(value.to_css()) == value
    assert value.to_css() == 'italic small-caps 650 16px/1.45 "Source Serif 4", serif'
    assert Font.from_css("condensed 16px system-ui").to_css() == "condensed 16px system-ui"
    assert validate_property("font", "menu") == "supported"


def test_nbprint_typography_fields_and_decoration_longhands():
    style = TextStyle(
        font_family=FontFamily.from_css('"Source Serif 4", serif'),
        font_size=Length(value=18, unit="px"),
        font_style=FontStyle.from_css("oblique 12deg"),
        font_weight=FontWeight.from_css("650"),
        text_transform=TextTransform.from_css("uppercase full-width"),
        text_decoration=TextDecoration.from_css("underline overline wavy #5246bf 0.08em"),
        color=Color.from_css("#202339"),
        important=True,
    )
    declarations = style.to_declarations()
    assert [declaration.name for declaration in declarations] == [
        "font-family",
        "font-size",
        "font-style",
        "font-weight",
        "text-transform",
        "text-decoration-line",
        "text-decoration-style",
        "text-decoration-color",
        "text-decoration-thickness",
        "color",
    ]
    assert all(declaration.important for declaration in declarations)
    assert declarations[5].value == "underline overline"
    assert declarations[6].value == "wavy"
    assert declarations[8].value == "0.08em"
    assert rule(".heading", *declarations).css().startswith(".heading{font-family:")


def test_text_style_css_round_trip_and_zero_size():
    style = TextStyle.from_css("font-size: 0 !important; color: red !important;")
    assert isinstance(style.font_size, CSSValue)
    assert style.font_size.to_css() == "0px"
    assert style.to_declarations()[0].value == "0px"
    assert style.to_declarations()[0].important
    inherited = TextStyle.from_css("font-size: revert-layer; color: inherit;")
    assert [item.value for item in inherited.to_declarations()] == ["revert-layer", "inherit"]


def test_text_style_reads_decoration_longhands():
    style = TextStyle.from_css(
        "text-decoration-line: underline overline; text-decoration-style: wavy; text-decoration-color: #5246bf; text-decoration-thickness: 0.08em;"
    )
    assert [declaration.name for declaration in style.to_declarations()] == [
        "text-decoration-line",
        "text-decoration-style",
        "text-decoration-color",
        "text-decoration-thickness",
    ]
    assert style.to_declarations()[0].value == "underline overline"


def test_typed_values_and_fragments_feed_existing_authoring_api():
    sheet = StyleSheet(
        rules=(
            rule(
                SelectorList.from_css(".notice, :is(.warning, .error)"),
                margin=Length(value=4, unit="rem"),
                color=Color.from_css("#202339"),
            ),
        ),
        scope=SelectorList.from_css("#catalog"),
    )
    assert sheet.css() == "@scope (#catalog) {\n.notice, :is(.warning, .error){margin:4rem;color:#202339;}\n}"
    assert MediaCondition.from_css("(width > 20rem)").to_css() == "(width > 20rem)"
    assert rule("p", font_weight=FontWeight.from_css("650")).css() == "p{font-weight:650;}"


@pytest.mark.parametrize(
    "value",
    [
        lambda: FontSize.from_css("-1px"),
        lambda: FontWeight.from_css("1001"),
        lambda: FontStyle.from_css("italic 12deg"),
        lambda: TextTransform.from_css("uppercase lowercase"),
        lambda: TextDecoration.from_css("underline underline"),
        lambda: FontFamily.from_css("serif, , sans-serif"),
    ],
)
def test_invalid_typed_values_raise(value):
    with pytest.raises((ValueError, ValidationError)):
        value()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("margin-top", "1px 2px"),
        ("font", "bold 600 1em serif"),
        ("font", "italic italic 1em serif"),
        ("color", "rgb(red blue green)"),
        ("text-decoration-style", "none"),
        ("color", "var(--a, var(invalid))"),
        ("color", "var(--a); display: none"),
    ],
)
def test_invalid_property_components(name, value):
    with pytest.raises(ValueError):
        validate_property(name, value)


def test_text_style_does_not_bypass_font_size_constraints():
    with pytest.raises(ValidationError):
        TextStyle.from_css("font-size:-1px")
    with pytest.raises(ValidationError):
        TextStyle(font_size=Length(value=-1, unit="px"))


def test_raw_values_outside_the_catalog_and_typed_inputs():
    assert rule("p", width="fit-content(40ch)", color="color-mix(in srgb, red, blue)").css() == (
        "p{width:fit-content(40ch);color:color-mix(in srgb, red, blue);}"
    )
    with pytest.raises(ValueError):
        rule("p", font_size=Length(value=-1, unit="px"))
