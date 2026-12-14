"""Immutable stylesheet models for trusted author input."""

from functools import cache
from typing import Annotated, Literal, Protocol, cast, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationInfo, field_validator
from typing_extensions import Unpack

from .properties import Properties, Value

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"\S")]
Property = Annotated[str, Field(pattern=r"^(?:--[a-zA-Z0-9_\x80-\U0010FFFF-]+|-?[a-zA-Z_\x80-\U0010FFFF][a-zA-Z0-9_\x80-\U0010FFFF-]*)$")]


class CssText(Protocol):
    def to_css(self) -> str: ...


CssTextInput = str | CssText
# Empty blocks are legal CSS input, but the authoring helpers require content.
_nonempty = TypeAdapter(Annotated[tuple, Field(min_length=1)])


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False, strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def _check_end_tag(cls, value):
        if isinstance(value, str) and "</style" in value.lower():
            raise ValueError("Cannot embed a style end tag in HTML")
        return value


class Declaration(_Model):
    """A literal declaration. Use the CSS spelling for custom properties and fallbacks."""

    name: Property
    value: str | int | float
    important: bool = False

    @field_validator("value")
    @classmethod
    def _value(cls, value, info: ValidationInfo):
        if isinstance(value, str) and not info.data.get("name", "").startswith("--"):
            value = value.strip()
            if not value:
                raise ValueError("Empty CSS value")
        return value

    def css(self) -> str:
        priority = "!important" if self.important else ""
        if priority and not self.name.startswith("--"):
            priority = " " + priority
        return f"{self.name}:{self.value}{priority};"

    @classmethod
    def from_css(cls, css: str) -> "Declaration":
        block = DeclarationBlock.from_css(css)
        if len(block.declarations) != 1:
            raise ValueError("Expected exactly one CSS declaration")
        return block.declarations[0]

    def to_css(self) -> str:
        return self.css()


class DeclarationBlock(_Model):
    """An ordered declaration list, including repeated properties and mixed priorities."""

    declarations: tuple[Declaration, ...]

    @classmethod
    def from_css(cls, css: str) -> "DeclarationBlock":
        from .parsing import parse_declaration_block

        return cls(declarations=parse_declaration_block(css))

    def css(self) -> str:
        return "".join(declaration.css() for declaration in self.declarations)

    def to_css(self) -> str:
        return self.css()


class Rule(_Model):
    """A selector with declarations in cascade order."""

    selector: Text
    declarations: tuple[Declaration, ...]

    @field_validator("selector", mode="before")
    @classmethod
    def _selector_text(cls, value):
        return value.to_css() if callable(getattr(value, "to_css", None)) else value

    def css(self) -> str:
        return self.selector + "{" + "".join(d.css() for d in self.declarations) + "}"

    @classmethod
    def from_css(cls, css: str) -> "Rule":
        from .parsing import parse_stylesheet

        sheet = parse_stylesheet(css)
        if sheet.scope is not None or len(sheet.rules) != 1 or not isinstance(sheet.rules[0], Rule):
            raise ValueError("Expected exactly one unscoped style rule")
        return sheet.rules[0]

    def to_css(self) -> str:
        return self.css()


class Media(_Model):
    """A group of rules under one media query."""

    query: Text
    rules: tuple[Rule, ...]

    @field_validator("query", mode="before")
    @classmethod
    def _query_text(cls, value):
        return value.to_css() if callable(getattr(value, "to_css", None)) else value

    def css(self) -> str:
        return f"@media {self.query}" + "{" + "".join(r.css() for r in self.rules) + "}"

    @classmethod
    def from_css(cls, css: str) -> "Media":
        from .parsing import parse_stylesheet

        sheet = parse_stylesheet(css)
        if sheet.scope is not None or len(sheet.rules) != 1 or not isinstance(sheet.rules[0], Media):
            raise ValueError("Expected exactly one unscoped @media rule")
        return sheet.rules[0]

    def to_css(self) -> str:
        return self.css()


class StyleSheet(_Model):
    """Rules in source order, optionally scoped to a subtree."""

    rules: tuple[Rule | Media, ...]
    scope: Text | None = None

    @field_validator("scope", mode="before")
    @classmethod
    def _scope_text(cls, value):
        return value.to_css() if callable(getattr(value, "to_css", None)) else value

    def css(self) -> str:
        css = "\n".join(r.css() for r in self.rules)
        if self.scope is not None:
            return f"@scope ({self.scope}) {{\n{css}\n}}"
        return css

    @classmethod
    def from_css(cls, css: str) -> "StyleSheet":
        from .parsing import parse_stylesheet

        return parse_stylesheet(css)

    def to_css(self) -> str:
        return self.css()

    def validate_css(self):
        from .parsing import validate_css

        return validate_css(self)


@cache
def _keywords(key: str) -> tuple[str, ...]:
    annotation = Properties.__annotations__.get(key)
    if annotation is None:
        raise ValueError(f"Unknown CSS property {key!r}. Use Declaration for a literal property.")
    # The generated annotations include Literal choices for keyword properties.
    return tuple(word for part in get_args(annotation) if get_origin(part) is Literal for word in get_args(part))


def _property(key: str, value: Value) -> Declaration:
    keywords = _keywords(key)
    name = key.removesuffix("_").replace("_", "-")
    to_css = getattr(value, "to_css", None)
    css_value = cast(str | int | float, to_css() if callable(to_css) else value)
    declaration = Declaration(name=name, value=css_value)
    if callable(to_css):
        from .values import validate_property

        validate_property(name, declaration.value)
    if keywords:
        text = " ".join(str(declaration.value).lower().split())
        if text not in keywords and not text.startswith(("var(", "env(", "attr(", "if(")):
            raise ValueError(f"Invalid {name} value {value!r}")
    return declaration


def rule(selector: CssTextInput, /, *declarations: Declaration, **properties: Unpack[Properties]) -> Rule:
    """Append keyword declarations after explicit declarations, preserving their order."""
    if not properties:
        _nonempty.validate_python(declarations)
    return Rule(selector=selector, declarations=(*declarations, *(_property(key, cast(Value, value)) for key, value in properties.items())))


def media(query: CssTextInput, /, *rules: Rule) -> Media:
    """Group rules under a media query."""
    _nonempty.validate_python(rules)
    return Media(query=query, rules=rules)


def stylesheet(*rules: Rule | Media, scope: CssTextInput | None = None) -> str:
    """Render a stylesheet as CSS text."""
    return StyleSheet(rules=rules, scope=scope).css()
