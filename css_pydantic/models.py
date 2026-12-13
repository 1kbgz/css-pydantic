"""Immutable stylesheet models for trusted author input."""

from functools import cache
from typing import Annotated, Literal, cast, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from typing_extensions import Unpack

from .properties import Properties, Value

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"\S")]
Property = Annotated[str, Field(pattern=r"^(?:--[a-zA-Z0-9_-]+|-?[a-zA-Z_][a-zA-Z0-9_-]*)$")]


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
    value: Text | int | float
    important: bool = False

    def css(self) -> str:
        priority = " !important" if self.important else ""
        return f"{self.name}:{self.value}{priority};"


class Rule(_Model):
    """A selector with declarations in cascade order."""

    selector: Text
    declarations: tuple[Declaration, ...] = Field(min_length=1)

    def css(self) -> str:
        return self.selector + "{" + "".join(d.css() for d in self.declarations) + "}"


class Media(_Model):
    """A group of rules under one media query."""

    query: Text
    rules: tuple[Rule, ...] = Field(min_length=1)

    def css(self) -> str:
        return f"@media {self.query}" + "{" + "".join(r.css() for r in self.rules) + "}"


class StyleSheet(_Model):
    """Rules in source order, optionally scoped to a subtree."""

    rules: tuple[Rule | Media, ...]
    scope: Text | None = None

    def css(self) -> str:
        css = "\n".join(r.css() for r in self.rules)
        if self.scope is not None:
            return f"@scope ({self.scope}) {{\n{css}\n}}"
        return css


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
    declaration = Declaration(name=name, value=value)
    if keywords:
        text = " ".join(str(declaration.value).lower().split())
        if text not in keywords and not text.startswith(("var(", "env(", "attr(", "if(")):
            raise ValueError(f"Invalid {name} value {value!r}")
    return declaration


def rule(selector: str, /, *declarations: Declaration, **properties: Unpack[Properties]) -> Rule:
    """Append keyword declarations after explicit declarations, preserving their order."""
    return Rule(selector=selector, declarations=(*declarations, *(_property(key, cast(Value, value)) for key, value in properties.items())))


def media(query: str, /, *rules: Rule) -> Media:
    """Group rules under a media query."""
    return Media(query=query, rules=rules)


def stylesheet(*rules: Rule | Media, scope: str | None = None) -> str:
    """Render a stylesheet as CSS text."""
    return StyleSheet(rules=rules, scope=scope).css()
