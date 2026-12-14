import pytest

from css_pydantic import (
    CoverageReport,
    Declaration,
    DeclarationBlock,
    Media,
    MediaCondition,
    Rule,
    SelectorList,
    StyleSheet,
    coverage_report,
    parse_stylesheet,
    serialize_stylesheet,
    validate_css,
)
from css_pydantic.tests.fixtures.spaday_styles import BOX_OFFICE, PAGE


def _flatten_rules(sheet):
    for item in sheet.rules:
        if isinstance(item, Media):
            yield from item.rules
        else:
            yield item


@pytest.mark.parametrize("css", [PAGE, BOX_OFFICE])
def test_spaday_sheets_round_trip_through_css_and_json(css):
    sheet = parse_stylesheet(css)
    rendered = serialize_stylesheet(sheet)
    assert parse_stylesheet(rendered) == sheet
    assert StyleSheet.model_validate_json(sheet.model_dump_json()) == sheet


def test_box_office_fixture_structure_and_coverage():
    sheet = parse_stylesheet(BOX_OFFICE)
    assert sheet.scope == ".box-office"
    rules = list(_flatten_rules(sheet))
    page = parse_stylesheet(PAGE)
    page_rules = list(_flatten_rules(page))
    assert len(page_rules) + len(rules) == 56
    assert sum(len(rule.declarations) for rule in page_rules + rules) == 148
    coverage = coverage_report(sheet)
    assert isinstance(coverage, CoverageReport)
    assert coverage.total == 143
    assert coverage.valid + coverage.unsupported + coverage.deferred + coverage.invalid == coverage.total
    assert coverage.deferred == 18
    assert coverage.invalid == 0
    assert coverage.unsupported > 0
    assert validate_css(sheet)


def test_page_fixture_validates_shared_margin_background_and_typography():
    report = coverage_report(parse_stylesheet(PAGE))
    assert report.total == 5
    assert report.valid == 5
    assert report.invalid == report.unsupported == 0


def test_declarations_preserve_duplicates_priority_and_nested_tokens():
    sheet = parse_stylesheet(
        "a, :is(.one, .two) { display: -webkit-box; display: flex; "
        'content: "a;b,c"; --Accent_Tone: var(--accent, { color: red; label: "x;y" }); '
        "color: red !important; }"
    )
    first_rule = sheet.rules[0]
    assert isinstance(first_rule, Rule)
    declarations = first_rule.declarations
    assert [item.name for item in declarations] == ["display", "display", "content", "--Accent_Tone", "color"]
    assert declarations[0].value == "-webkit-box"
    assert declarations[1].value == "flex"
    assert declarations[2].value == '"a;b,c"'
    assert "x;y" in str(declarations[3].value)
    assert declarations[4].important
    restored = parse_stylesheet(sheet.css())
    assert restored == sheet


def test_selector_and_media_fragment_types_keep_nested_commas():
    selector = SelectorList.from_css(':is(.one, .two), [data-label="a,b"]')
    assert selector.to_css() == ':is(.one, .two), [data-label="a,b"]'
    condition = MediaCondition.from_css("(width > 20rem), screen and (color)")
    assert condition.to_css() == "(width > 20rem), screen and (color)"


def test_fragment_parsers_keep_order_and_expose_css_methods():
    block = DeclarationBlock.from_css("display: -webkit-box; display: flex; color: red !important;")
    assert block.to_css() == "display:-webkit-box;display:flex;color:red !important;"
    assert Declaration.from_css("color: red !important;").important
    rule = Rule.from_css("a { color: red; }")
    assert rule.to_css() == "a{color:red;}"
    media = Media.from_css("@media (width > 20rem) { a { color: blue; } }")
    assert media.to_css() == "@media (width > 20rem){a{color:blue;}}"
    sheet = StyleSheet.from_css("a { color: red; }")
    assert sheet.to_css() == "a{color:red;}"
    assert sheet.validate_css() == validate_css(sheet)


@pytest.mark.parametrize("css", ["a{color:}", "@import url(x);", "a{color:red; @media (width: 2px) {b{color:blue}}}"])
def test_malformed_or_unsupported_structure_reports_position(css):
    with pytest.raises(ValueError, match="line \\d+, column \\d+"):
        parse_stylesheet(css)


def test_validation_distinguishes_invalid_and_unsupported_values():
    sheet = parse_stylesheet("p{color:bleu;margin:2px;--custom:var(--value)}")
    issues = validate_css(sheet)
    assert any(issue.severity == "error" and issue.property == "color" for issue in issues)
    assert any(issue.severity == "unsupported" and issue.property == "--custom" for issue in issues)
    report = coverage_report(sheet)
    assert report.invalid == 1
    assert report.unsupported == 1
    assert report.valid == 1


def test_custom_property_tokens_empty_blocks_and_escaped_identifiers():
    css = r".a\:b{--Caf\e9 :  red  !important;--empty:;--block:{x;y};c\6flor:red;}x{}@media print{}"
    sheet = StyleSheet.from_css(css)
    assert "--Café:  red  !important;--empty:;--block:{x;y};color:red;" in sheet.css()
    assert sheet == StyleSheet.from_css(sheet.css()) == StyleSheet.model_validate_json(sheet.model_dump_json())


@pytest.mark.parametrize("css", ["p, {color:red}", "p > {color:blue}", "@media screen, {a{color:red}}", "p{color:rgb(1 2 ]);}"])
def test_malformed_fragments_have_source_positions(css):
    with pytest.raises(ValueError, match="line [0-9]+, column [0-9]+"):
        StyleSheet.from_css(css)


def test_substitution_is_distinct_from_unknown_and_invalid_values():
    sheet = StyleSheet.from_css("p{color:var(--Ink, red);color:var(ink);width:calc(100% - var(--gap));future:unknown}")
    assert [item.severity for item in sheet.validate_css()] == ["deferred", "error", "deferred", "unsupported"]
    report = coverage_report(sheet)
    assert (report.valid, report.deferred, report.unsupported, report.invalid) == (0, 2, 1, 1)
