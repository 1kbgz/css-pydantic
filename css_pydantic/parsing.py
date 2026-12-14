"""Parse, serialize and partially validate stylesheets built from the typed models.

Parsing uses tinycss2 tokens, so commas, semicolons and nested blocks inside
strings, functions and brackets are never split textually. Validation is a
bounded catalog: declarations whose grammar is not covered are reported as
``unsupported`` rather than accepted or rejected. This is not a universal CSS
validator.
"""

from typing import Literal

import tinycss2
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .models import Declaration, Media, Rule, StyleSheet
from .values import _check_tokens, validate_property

__all__ = (
    "CoverageReport",
    "MediaCondition",
    "SelectorList",
    "ValidationIssue",
    "coverage_report",
    "parse_declaration_block",
    "parse_stylesheet",
    "serialize_stylesheet",
    "validate_css",
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


def _where(node) -> str:
    line = getattr(node, "source_line", None)
    column = getattr(node, "source_column", None)
    if line is None:
        return ""
    return f" at line {line}, column {column}"


def _error(message: str, node) -> ValueError:
    return ValueError(message + _where(node))


def _tokens(css: str) -> list:
    return tinycss2.parse_component_value_list(css, skip_comments=True)


def _shape_check(tokens: list, what: str) -> None:
    """Reject empty input, parse errors, top-level blocks, semicolons and at-keywords."""
    if not any(t.type not in ("whitespace", "comment") for t in tokens):
        raise ValueError(f"Empty {what}")
    _check_tokens(tokens)
    previous = None
    for token in tokens:
        if token.type == "whitespace":
            continue
        if token.type == "literal" and token.value == "," and previous in (None, ","):
            raise _error(f"Empty entry in {what}", token)
        previous = token.value if token.type == "literal" else token.type
        if token.type == "{} block":
            raise _error(f"Unexpected block in {what}", token)
        if token.type == "literal" and token.value == ";":
            raise _error(f"Unexpected ';' in {what}", token)
        if token.type == "at-keyword":
            raise _error(f"Unexpected at-keyword in {what}", token)
    if previous in (",", ">", "+", "~", ":", "."):
        raise _error(f"Incomplete {what}", tokens[-1])


class SelectorList(_Frozen):
    """A comma-separated selector list, split on top-level comma tokens only. Shape checks only."""

    selectors: tuple[str, ...] = Field(min_length=1)

    @classmethod
    def from_css(cls, css: str) -> "SelectorList":
        tokens = _tokens(css)
        _shape_check(tokens, "selector")
        parts: list[list] = [[]]
        for token in tokens:
            if token.type == "literal" and token.value == ",":
                parts.append([])
            else:
                parts[-1].append(token)
        selectors = tuple(tinycss2.serialize(part).strip() for part in parts)
        if not all(selectors):
            raise ValueError(f"Empty selector in selector list {css!r}")
        return cls(selectors=selectors)

    def to_css(self) -> str:
        return ", ".join(self.selectors)


class MediaCondition(_Frozen):
    """A media query list kept as token-serialized text. Shape checks only."""

    query: str = Field(min_length=1)

    @classmethod
    def from_css(cls, css: str) -> "MediaCondition":
        tokens = _tokens(css)
        _shape_check(tokens, "media query")
        return cls(query=tinycss2.serialize(tokens).strip())

    def to_css(self) -> str:
        return self.query


def _declarations(content: list | str) -> tuple[Declaration, ...]:
    result = []
    for item in tinycss2.parse_declaration_list(content, skip_comments=True, skip_whitespace=True):
        if item.type == "error":
            raise _error(f"Invalid declaration: {item.message}", item)
        if item.type != "declaration":
            raise _error(f"Unsupported nested {item.type} in declaration block", item)
        _check_tokens(item.value)
        value = tinycss2.serialize(item.value)
        try:
            # item.name keeps the source case, which matters for custom properties.
            result.append(Declaration(name=item.name, value=value, important=item.important))
        except ValidationError as exc:
            raise _error(f"Invalid declaration {item.name!r}: {exc.errors()[0]['msg']}", item) from None
    return tuple(result)


def parse_declaration_block(css: str) -> tuple[Declaration, ...]:
    """Parse an ordered declaration fragment, retaining duplicates and priorities."""
    return _declarations(css)


def _rule(node) -> Rule:
    if node.type == "error":
        raise _error(f"Syntax error: {node.message}", node)
    if node.type != "qualified-rule":
        raise _error(f"Unsupported {node.type} here", node)
    text = tinycss2.serialize(node.prelude).strip()
    try:
        # Shape check only; keep the original selector text.
        SelectorList.from_css(text)
    except ValueError as exc:
        raise _error(str(exc), node) from None
    try:
        return Rule(selector=text, declarations=_declarations(node.content))
    except ValidationError as exc:
        raise _error(f"Invalid rule: {exc.errors()[0]['msg']}", node) from None


def _media(node) -> Media:
    try:
        query = MediaCondition.from_css(tinycss2.serialize(node.prelude))
    except ValueError as exc:
        raise _error(str(exc), node) from None
    if node.content is None:
        raise _error("@media without a block", node)
    rules = tuple(_rule(n) for n in tinycss2.parse_rule_list(node.content, skip_comments=True, skip_whitespace=True))
    try:
        return Media(query=query.to_css(), rules=rules)
    except ValidationError as exc:
        raise _error(f"Invalid @media: {exc.errors()[0]['msg']}", node) from None


def _items(nodes: list) -> tuple[Rule | Media, ...]:
    items: list[Rule | Media] = []
    for node in nodes:
        if node.type == "at-rule":
            if node.lower_at_keyword == "media":
                items.append(_media(node))
            elif node.lower_at_keyword == "scope":
                raise _error("@scope must be the only top-level rule and cannot nest", node)
            else:
                raise _error(f"Unsupported at-rule @{node.at_keyword}", node)
        else:
            items.append(_rule(node))
    return tuple(items)


def _scope(node) -> str:
    prelude = [t for t in node.prelude if t.type not in ("whitespace", "comment")]
    if len(prelude) != 1 or prelude[0].type != "() block":
        raise _error("Only '@scope (<selector>)' is supported", node)
    if node.content is None:
        raise _error("@scope without a block", node)
    try:
        SelectorList.from_css(tinycss2.serialize(prelude[0].content))
    except ValueError as exc:
        raise _error(f"Invalid @scope root: {exc}", node) from None
    return tinycss2.serialize(prelude[0].content).strip()


def parse_stylesheet(css: str) -> StyleSheet:
    """Parse CSS into a StyleSheet. Raises ValueError with line/column on unsupported input."""
    nodes = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
    for node in nodes:
        if node.type == "error":
            raise _error(f"Syntax error: {node.message}", node)
    scopes = [n for n in nodes if n.type == "at-rule" and n.lower_at_keyword == "scope"]
    if scopes:
        if len(nodes) != 1:
            other = next(n for n in nodes if n is not scopes[0])
            raise _error("@scope must be the only top-level rule", other)
        node = scopes[0]
        scope = _scope(node)
        inner = tinycss2.parse_rule_list(node.content, skip_comments=True, skip_whitespace=True)
        return StyleSheet(rules=_items(inner), scope=scope)
    return StyleSheet(rules=_items(nodes))


def serialize_stylesheet(sheet: StyleSheet) -> str:
    """Render a StyleSheet; the output parses back to an equal StyleSheet for parser-produced sheets."""
    return sheet.css()


class ValidationIssue(_Frozen):
    severity: Literal["error", "unsupported", "deferred"]
    message: str
    property: str
    value: str
    selector: str
    media: str | None = None


class CoverageReport(_Frozen):
    total: int
    valid: int
    invalid: int
    deferred: int
    unsupported: int
    unsupported_properties: tuple[str, ...]


def _check(declaration: Declaration) -> tuple[Literal["valid", "error", "unsupported", "deferred"], str]:
    name = declaration.name
    if name.startswith("--"):
        return "unsupported", "Custom property values are not validated"
    try:
        result = validate_property(name, declaration.value)
    except ValueError as exc:
        return "error", str(exc)
    if result == "unsupported":
        return "unsupported", f"Grammar for {name!r} is not supported"
    if result == "deferred":
        return "deferred", f"Value for {name!r} requires browser substitution"
    return "valid", ""


def _walk(sheet: StyleSheet):
    for item in sheet.rules:
        if isinstance(item, Media):
            for rule in item.rules:
                for declaration in rule.declarations:
                    yield declaration, rule.selector, item.query
        else:
            for declaration in item.declarations:
                yield declaration, item.selector, None


def validate_css(sheet: StyleSheet) -> tuple[ValidationIssue, ...]:
    """Report errors and unsupported grammars for each declaration, in source order."""
    issues = []
    for declaration, selector, query in _walk(sheet):
        status, message = _check(declaration)
        if status != "valid":
            issues.append(
                ValidationIssue(
                    severity=status,
                    message=message,
                    property=declaration.name,
                    value=str(declaration.value),
                    selector=selector,
                    media=query,
                )
            )
    return tuple(issues)


def coverage_report(sheet: StyleSheet) -> CoverageReport:
    """Count how many declarations the bounded catalog could actually check."""
    counts = {"valid": 0, "error": 0, "unsupported": 0, "deferred": 0}
    unsupported: dict[str, None] = {}
    for declaration, _, _ in _walk(sheet):
        status, _ = _check(declaration)
        counts[status] += 1
        if status == "unsupported":
            unsupported[declaration.name] = None
    return CoverageReport(
        total=sum(counts.values()),
        valid=counts["valid"],
        invalid=counts["error"],
        deferred=counts["deferred"],
        unsupported=counts["unsupported"],
        unsupported_properties=tuple(unsupported),
    )
