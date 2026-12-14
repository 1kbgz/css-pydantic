"""Typed, immutable CSS value models for the supported typography subset."""

from __future__ import annotations

import re
from functools import cache
from typing import Annotated, Any, Literal

import tinycss2
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator
from tinycss2.color4 import parse_color
from tinycss2.serializer import serialize_string_value
from typing_extensions import Self

__all__ = [
    "CSSValue",
    "CSSWide",
    "Color",
    "Expression",
    "FamilyName",
    "Font",
    "FontFamily",
    "FontSize",
    "FontStyle",
    "FontValue",
    "FontWeight",
    "GenericFamily",
    "HexColor",
    "Length",
    "LineHeight",
    "Percentage",
    "Spacing",
    "Status",
    "SystemFont",
    "TextDecoration",
    "TextDecorationLine",
    "TextStyle",
    "TextTransform",
    "Var",
    "validate_property",
]

Status = Literal["supported", "unsupported", "deferred"]
LengthUnit = Literal[
    "px",
    "em",
    "rem",
    "ex",
    "rex",
    "ch",
    "rch",
    "cap",
    "rcap",
    "ic",
    "ric",
    "lh",
    "rlh",
    "vw",
    "vh",
    "vi",
    "vb",
    "vmin",
    "vmax",
    "svw",
    "svh",
    "lvw",
    "lvh",
    "dvw",
    "dvh",
    "cqw",
    "cqh",
    "cqi",
    "cqb",
    "cqmin",
    "cqmax",
    "cm",
    "mm",
    "Q",
    "in",
    "pt",
    "pc",
]
_LENGTH_UNITS = set(LengthUnit.__args__)
CSS_WIDE = {"inherit", "initial", "unset", "revert", "revert-layer"}
CSSWide = Literal["inherit", "initial", "unset", "revert", "revert-layer"]
SYSTEM_FONTS = {"caption", "icon", "menu", "message-box", "small-caption", "status-bar"}
GENERIC_FAMILIES = (
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "ui-serif",
    "ui-sans-serif",
    "ui-monospace",
    "ui-rounded",
    "math",
    "emoji",
    "fangsong",
)
GenericFamilyName = Literal[
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "ui-serif",
    "ui-sans-serif",
    "ui-monospace",
    "ui-rounded",
    "math",
    "emoji",
    "fangsong",
]
NAMED_COLORS = frozenset(
    [
        "aliceblue",
        "antiquewhite",
        "aqua",
        "aquamarine",
        "azure",
        "beige",
        "bisque",
        "black",
        "blanchedalmond",
        "blue",
        "blueviolet",
        "brown",
        "burlywood",
        "cadetblue",
        "chartreuse",
        "chocolate",
        "coral",
        "cornflowerblue",
        "cornsilk",
        "crimson",
        "cyan",
        "darkblue",
        "darkcyan",
        "darkgoldenrod",
        "darkgray",
        "darkgreen",
        "darkgrey",
        "darkkhaki",
        "darkmagenta",
        "darkolivegreen",
        "darkorange",
        "darkorchid",
        "darkred",
        "darksalmon",
        "darkseagreen",
        "darkslateblue",
        "darkslategray",
        "darkslategrey",
        "darkturquoise",
        "darkviolet",
        "deeppink",
        "deepskyblue",
        "dimgray",
        "dimgrey",
        "dodgerblue",
        "firebrick",
        "floralwhite",
        "forestgreen",
        "fuchsia",
        "gainsboro",
        "ghostwhite",
        "gold",
        "goldenrod",
        "gray",
        "green",
        "greenyellow",
        "grey",
        "honeydew",
        "hotpink",
        "indianred",
        "indigo",
        "ivory",
        "khaki",
        "lavender",
        "lavenderblush",
        "lawngreen",
        "lemonchiffon",
        "lightblue",
        "lightcoral",
        "lightcyan",
        "lightgoldenrodyellow",
        "lightgray",
        "lightgreen",
        "lightgrey",
        "lightpink",
        "lightsalmon",
        "lightseagreen",
        "lightskyblue",
        "lightslategray",
        "lightslategrey",
        "lightsteelblue",
        "lightyellow",
        "lime",
        "limegreen",
        "linen",
        "magenta",
        "maroon",
        "mediumaquamarine",
        "mediumblue",
        "mediumorchid",
        "mediumpurple",
        "mediumseagreen",
        "mediumslateblue",
        "mediumspringgreen",
        "mediumturquoise",
        "mediumvioletred",
        "midnightblue",
        "mintcream",
        "mistyrose",
        "moccasin",
        "navajowhite",
        "navy",
        "oldlace",
        "olive",
        "olivedrab",
        "orange",
        "orangered",
        "orchid",
        "palegoldenrod",
        "palegreen",
        "paleturquoise",
        "palevioletred",
        "papayawhip",
        "peachpuff",
        "peru",
        "pink",
        "plum",
        "powderblue",
        "purple",
        "rebeccapurple",
        "red",
        "rosybrown",
        "royalblue",
        "saddlebrown",
        "salmon",
        "sandybrown",
        "seagreen",
        "seashell",
        "sienna",
        "silver",
        "skyblue",
        "slateblue",
        "slategray",
        "slategrey",
        "snow",
        "springgreen",
        "steelblue",
        "tan",
        "teal",
        "thistle",
        "tomato",
        "turquoise",
        "violet",
        "wheat",
        "white",
        "whitesmoke",
        "yellow",
        "yellowgreen",
        "transparent",
    ]
)
SYSTEM_COLORS = {
    c.lower(): c
    for c in [
        "AccentColor",
        "AccentColorText",
        "ActiveText",
        "ButtonBorder",
        "ButtonFace",
        "ButtonText",
        "Canvas",
        "CanvasText",
        "Field",
        "FieldText",
        "GrayText",
        "Highlight",
        "HighlightText",
        "LinkText",
        "Mark",
        "MarkText",
        "SelectedItem",
        "SelectedItemText",
        "VisitedText",
    ]
}
COLOR_FUNCTIONS = {"rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch", "color"}
MATH_FUNCTIONS = {"calc", "min", "max", "clamp"}
SUBSTITUTIONS = {"var", "env", "attr"}
_IDENT = re.compile(r"^-?[_a-zA-Z][\w-]*$")


def _num(v: float) -> str:
    f = float(v)
    return str(int(f)) if f.is_integer() and abs(f) < 1e16 else repr(f)


def _check_tokens(tokens):
    for token in tokens:
        if token.type == "error":
            raise ValueError(f"{token.message} at line {token.source_line}, column {token.source_column}")
        if token.type == "function":
            _check_tokens(token.arguments)
        elif token.type.endswith(" block"):
            _check_tokens(token.content)


def _tokens(css: str) -> list:
    tokens = tinycss2.parse_component_value_list(css, skip_comments=True)
    _check_tokens(tokens)
    if any(t.type == "literal" and t.value in (";", "!") for t in tokens):
        raise ValueError("Expected one CSS value")
    tokens = [t for t in tokens if t.type not in ("whitespace", "comment")]
    if not tokens:
        raise ValueError("empty CSS value")
    return tokens


def _dim(tok) -> Length | Percentage | None:
    if tok.type == "dimension":
        unit = "Q" if tok.lower_unit == "q" else tok.lower_unit
        if unit not in _LENGTH_UNITS:
            raise ValueError(f"unknown length unit {tok.unit!r}")
        return Length(value=tok.value, unit=unit)
    if tok.type == "percentage":
        return Percentage(value=tok.value)
    if tok.type == "number" and tok.value == 0:
        return Length(value=0, unit="px")
    return None


def _deferred(tok) -> Var | Expression | None:
    if tok.type == "function" and tok.lower_name == "var":
        return Var._parse([tok])
    if tok.type == "function" and tok.lower_name in MATH_FUNCTIONS:
        return Expression(css=tinycss2.serialize([tok]))
    return None


def _single(tokens: list) -> Any:
    if len(tokens) != 1:
        raise ValueError(f"expected one value, got {tinycss2.serialize(tokens)!r}")
    t = tokens[0]
    if t.type == "ident":
        return t.lower_value
    if t.type == "number":
        if t.value == 0:
            return Length(value=0, unit="px")
        return t.int_value if t.is_integer else t.value
    value = _dim(t) or _deferred(t)
    if value is None:
        raise ValueError(f"unsupported value {tinycss2.serialize([t])!r}")
    return value


def _nonneg(v: Any) -> Any:
    raw = v.value if isinstance(v, (Length, Percentage)) else v
    if isinstance(raw, (int, float)) and raw < 0:
        raise ValueError("value must be nonnegative")
    return v


class CSSValue(BaseModel):
    """Base for values that parse from and serialize to CSS text."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def _input(cls, data: Any) -> Any:
        if isinstance(data, str):
            parsed = cls._parse(_tokens(data))
            return parsed.model_dump() if isinstance(parsed, cls) else parsed
        if isinstance(data, cls):
            return data.model_dump()
        if isinstance(data, dict):
            return data
        return cls._coerce(data)

    @classmethod
    def _parse(cls, tokens: list) -> Any:
        raise ValueError(f"{cls.__name__} cannot be parsed from CSS")

    @classmethod
    def _coerce(cls, data: Any) -> Any:
        return data

    @classmethod
    def from_css(cls, css: str) -> Self:
        return cls.model_validate(css)

    def to_css(self) -> str:
        raise NotImplementedError

    def __str__(self) -> str:
        return self.to_css()


class Length(CSSValue):
    value: float
    unit: LengthUnit

    @classmethod
    def _parse(cls, tokens):
        value = _single(tokens)
        if not isinstance(value, Length):
            raise ValueError(f"expected a length, got {tinycss2.serialize(tokens)!r}")  # noqa: TRY004
        return value

    def to_css(self) -> str:
        return f"{_num(self.value)}{self.unit}"


class Percentage(CSSValue):
    value: float

    @classmethod
    def _parse(cls, tokens):
        value = _single(tokens)
        if not isinstance(value, Percentage):
            raise ValueError(f"expected a percentage, got {tinycss2.serialize(tokens)!r}")  # noqa: TRY004
        return value

    def to_css(self) -> str:
        return f"{_num(self.value)}%"


class Var(CSSValue):
    """A deferred var() reference; the name is case-sensitive."""

    name: str
    fallback: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value):
        tokens = _tokens(value)
        if len(tokens) != 1 or tokens[0].type != "ident" or not tokens[0].value.startswith("--") or tokens[0].value == "--":
            raise ValueError("Expected a custom property name")
        return tinycss2.serialize(tokens)

    @field_validator("fallback")
    @classmethod
    def _fallback(cls, value):
        if value:
            _tokens(value)
        return value

    @classmethod
    def _parse(cls, tokens):
        if len(tokens) != 1 or tokens[0].type != "function" or tokens[0].lower_name != "var":
            raise ValueError("expected var(--name[, fallback])")
        args = tokens[0].arguments
        idx = next((i for i, a in enumerate(args) if a.type == "literal" and a.value == ","), None)
        name = tinycss2.serialize(args[:idx]).strip()
        fallback = None if idx is None else tinycss2.serialize(args[idx + 1 :]).strip()
        return {"name": name, "fallback": fallback}

    def to_css(self) -> str:
        return f"var({self.name}, {self.fallback})" if self.fallback is not None else f"var({self.name})"


class Expression(CSSValue):
    """A deferred math function (calc, min, max, clamp) kept verbatim."""

    css: Annotated[str, Field(pattern=r"(?is)^(calc|min|max|clamp)\(.*\)$")]

    @classmethod
    def _parse(cls, tokens):
        value = _single(tokens)
        if not isinstance(value, Expression):
            raise ValueError("expected calc(), min(), max() or clamp()")  # noqa: TRY004
        return value

    def to_css(self) -> str:
        return self.css


class HexColor(CSSValue):
    value: Annotated[str, Field(pattern=r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")]

    @classmethod
    def _parse(cls, tokens):
        if len(tokens) != 1 or tokens[0].type != "hash":
            raise ValueError(f"expected a hex color, got {tinycss2.serialize(tokens)!r}")
        return {"value": "#" + tokens[0].value}

    def to_css(self) -> str:
        return self.value


def _color_from_token(tok) -> Color | None:
    if tok.type == "hash":
        return Color(kind="hex", value="#" + tok.value)
    if tok.type == "ident":
        name = tok.lower_value
        if name == "currentcolor":
            return Color(kind="current", value="currentColor")
        if name in SYSTEM_COLORS:
            return Color(kind="system", value=SYSTEM_COLORS[name])
        return Color(kind="named", value=name)
    if tok.type == "function" and tok.lower_name in COLOR_FUNCTIONS:
        return Color(kind="function", value=tinycss2.serialize([tok]))
    return None


class Color(CSSValue):
    """A specified color: hex, named, system, currentColor or a color function."""

    kind: Literal["hex", "named", "system", "current", "function"]
    value: str

    @classmethod
    def _coerce(cls, data):
        return {"kind": "hex", "value": data.value} if isinstance(data, HexColor) else data

    @classmethod
    def _parse(cls, tokens):
        color = _color_from_token(tokens[0]) if len(tokens) == 1 else None
        if color is None:
            raise ValueError(f"expected a color, got {tinycss2.serialize(tokens)!r}")
        return color

    @model_validator(mode="after")
    def _check(self) -> Self:
        k, v = self.kind, self.value
        if k == "hex":
            HexColor(value=v)
        elif k == "named" and v not in NAMED_COLORS:
            raise ValueError(f"unknown color name {v!r}")
        elif k == "system" and v not in SYSTEM_COLORS.values():
            raise ValueError(f"unknown system color {v!r}")
        elif k == "current" and v != "currentColor":
            raise ValueError("current color must be 'currentColor'")
        elif k == "function":
            tokens = _tokens(v)
            if len(tokens) != 1 or tokens[0].type != "function" or parse_color(tokens[0]) is None:
                raise ValueError(f"invalid color function {v!r}")
        return self

    def to_css(self) -> str:
        return self.value


class FamilyName(CSSValue):
    name: Annotated[str, Field(min_length=1)]

    def to_css(self) -> str:
        words = self.name.split(" ")
        if all(_IDENT.fullmatch(w) for w in words) and self.name.lower() not in (*GENERIC_FAMILIES, *CSS_WIDE, "default"):
            return self.name
        return '"' + serialize_string_value(self.name) + '"'


class GenericFamily(CSSValue):
    keyword: GenericFamilyName

    def to_css(self) -> str:
        return self.keyword


class FontFamily(CSSValue):
    families: tuple[FamilyName | GenericFamily, ...] = Field(min_length=1)

    @classmethod
    def _parse(cls, tokens):
        groups, current = [], []
        for t in tokens + [None]:
            if t is None or (t.type == "literal" and t.value == ","):
                if not current:
                    raise ValueError("empty font family entry")
                groups.append(current)
                current = []
            else:
                current.append(t)
        families = []
        for g in groups:
            if len(g) == 1 and g[0].type == "string":
                families.append(FamilyName(name=g[0].value))
            elif all(t.type == "ident" for t in g):
                if len(g) == 1 and g[0].lower_value in GENERIC_FAMILIES:
                    families.append(GenericFamily(keyword=g[0].lower_value))
                elif len(g) == 1 and g[0].lower_value in CSS_WIDE | {"default"}:
                    raise ValueError(f"{g[0].value!r} must be quoted as a family name")
                else:
                    families.append(FamilyName(name=" ".join(t.value for t in g)))
            else:
                raise ValueError(f"invalid font family {tinycss2.serialize(g)!r}")
        return {"families": tuple(families)}

    def to_css(self) -> str:
        return ", ".join(f.to_css() for f in self.families)


class _Wrapper(CSSValue):
    value: Any

    @classmethod
    def _coerce(cls, data):
        return {"value": data}

    @classmethod
    def _parse(cls, tokens):
        return {"value": _single(tokens)}

    def to_css(self) -> str:
        v = self.value
        if isinstance(v, CSSValue):
            return v.to_css()
        return _num(v) if isinstance(v, (int, float)) else v


Deferred = Var | Expression
SizeKeyword = Literal[
    "xx-small",
    "x-small",
    "small",
    "medium",
    "large",
    "x-large",
    "xx-large",
    "xxx-large",
    "larger",
    "smaller",
    "math",
]
WeightKeyword = Literal["normal", "bold", "bolder", "lighter"]


class FontSize(_Wrapper):
    value: SizeKeyword | Length | Percentage | Deferred
    _nonneg = field_validator("value")(lambda cls, v: _nonneg(v))


class FontWeight(_Wrapper):
    value: WeightKeyword | Annotated[float, Field(ge=1, le=1000)] | Deferred


class LineHeight(_Wrapper):
    value: Literal["normal"] | Annotated[float, Field(ge=0)] | Length | Percentage | Deferred
    _nonneg = field_validator("value")(lambda cls, v: _nonneg(v))


class Spacing(_Wrapper):
    """letter-spacing / word-spacing."""

    value: Literal["normal"] | Length | Percentage | Deferred


class FontStyle(CSSValue):
    keyword: Literal["normal", "italic", "oblique"]
    angle: Annotated[float, Field(ge=-90, le=90)] | None = None

    @classmethod
    def _parse(cls, tokens):
        if tokens[0].type != "ident" or len(tokens) > 2:
            raise ValueError(f"invalid font-style {tinycss2.serialize(tokens)!r}")
        angle = None
        if len(tokens) == 2:
            t = tokens[1]
            if t.type != "dimension" or t.lower_unit != "deg":
                raise ValueError("oblique angle must be in deg")
            angle = t.value
        return {"keyword": tokens[0].lower_value, "angle": angle}

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.angle is not None and self.keyword != "oblique":
            raise ValueError("an angle is only allowed with oblique")
        return self

    def to_css(self) -> str:
        return self.keyword if self.angle is None else f"oblique {_num(self.angle)}deg"


class TextTransform(CSSValue):
    case: Literal["capitalize", "uppercase", "lowercase"] | None = None
    full_width: bool = False
    full_size_kana: bool = False

    @classmethod
    def _parse(cls, tokens):
        words = [t.lower_value if t.type == "ident" else None for t in tokens]
        if words == ["none"]:
            return {}
        if None in words or len(set(words)) != len(words):
            raise ValueError(f"invalid text-transform {tinycss2.serialize(tokens)!r}")
        cases = [w for w in words if w not in ("full-width", "full-size-kana")]
        if len(cases) > 1:
            raise ValueError("only one case transformation is allowed")
        return {"case": cases[0] if cases else None, "full_width": "full-width" in words, "full_size_kana": "full-size-kana" in words}

    def to_css(self) -> str:
        parts: list[str] = [self.case] if self.case else []
        parts += ["full-width"] * self.full_width + ["full-size-kana"] * self.full_size_kana
        return " ".join(parts) or "none"


DecorationLine = Literal["underline", "overline", "line-through", "blink"]
DecorationStyle = Literal["solid", "double", "dotted", "dashed", "wavy"]


class TextDecorationLine(CSSValue):
    """The ``text-decoration-line`` longhand, including compatible line combinations."""

    value: tuple[DecorationLine, ...] = ()

    @classmethod
    def _parse(cls, tokens):
        words = [t.lower_value for t in tokens if t.type == "ident"]
        if len(words) != len(tokens) or not words:
            raise ValueError("text-decoration-line requires line keywords")
        if words == ["none"]:
            return {"value": ()}
        if len(set(words)) != len(words) or any(word not in DecorationLine.__args__ for word in words):
            raise ValueError(f"invalid text-decoration-line {tinycss2.serialize(tokens)!r}")
        return {"value": tuple(words)}

    def to_css(self) -> str:
        return " ".join(self.value) or "none"


class TextDecoration(CSSValue):
    """text-decoration shorthand; an empty ``line`` means ``none``."""

    line: tuple[DecorationLine, ...] = ()
    style: DecorationStyle | None = None
    color: Color | None = None
    thickness: Literal["auto", "from-font"] | Length | Percentage | Deferred | None = None

    @classmethod
    def _parse(cls, tokens):
        data: dict = {"line": []}
        none = False
        for t in tokens:
            word = t.lower_value if t.type == "ident" else None
            if word == "none" and not data["line"] and not none:
                none = True
            elif word in DecorationLine.__args__ and not none:
                data["line"].append(word)
            elif word in DecorationStyle.__args__ and "style" not in data:
                data["style"] = word
            elif word in ("auto", "from-font") and "thickness" not in data:
                data["thickness"] = word
            elif t.type in ("dimension", "percentage", "number") or _deferred(t):
                if "thickness" in data:
                    raise ValueError("duplicate text-decoration-thickness")
                data["thickness"] = _single([t])
            elif "color" not in data and (color := _color_from_token(t)) is not None:
                data["color"] = color
            else:
                raise ValueError(f"invalid text-decoration component {tinycss2.serialize([t])!r}")
        data["line"] = tuple(data["line"])
        return data

    @field_validator("line")
    @classmethod
    def _unique(cls, v):
        if len(set(v)) != len(v):
            raise ValueError("duplicate text-decoration-line keyword")
        return v

    @property
    def text_decoration_line(self) -> str:
        return " ".join(self.line) or "none"

    @property
    def text_decoration_style(self) -> str:
        return self.style or "solid"

    @property
    def text_decoration_color(self) -> str:
        return self.color.to_css() if self.color else "currentColor"

    @property
    def text_decoration_thickness(self) -> str:
        t = self.thickness
        return "auto" if t is None else t if isinstance(t, str) else t.to_css()

    def to_declarations(self, important: bool = False) -> tuple:
        from .models import Declaration

        values = (
            ("text-decoration-line", self.text_decoration_line),
            ("text-decoration-style", self.text_decoration_style),
            ("text-decoration-color", self.text_decoration_color),
            ("text-decoration-thickness", self.text_decoration_thickness),
        )
        return tuple(Declaration(name=name, value=value, important=important) for name, value in values)

    def to_css(self) -> str:
        parts: list[str] = list(self.line)
        if self.style:
            parts.append(self.style)
        if self.color:
            parts.append(self.color.to_css())
        if self.thickness is not None:
            parts.append(self.text_decoration_thickness)
        return " ".join(parts) or "none"


class SystemFont(CSSValue):
    """A system font keyword accepted by the complete ``font`` property grammar."""

    keyword: Literal["caption", "icon", "menu", "message-box", "small-caption", "status-bar"]

    @classmethod
    def _parse(cls, tokens):
        if len(tokens) != 1 or tokens[0].type != "ident":
            raise ValueError("expected a system font keyword")
        return {"keyword": tokens[0].lower_value}

    def to_css(self) -> str:
        return self.keyword


class Font(CSSValue):
    """The font shorthand; omitted subproperties reset to their initial values."""

    style: FontStyle | None = None
    variant: Literal["normal", "small-caps"] | None = None
    weight: FontWeight | None = None
    width: (
        Literal[
            "normal",
            "ultra-condensed",
            "extra-condensed",
            "condensed",
            "semi-condensed",
            "semi-expanded",
            "expanded",
            "extra-expanded",
            "ultra-expanded",
        ]
        | None
    ) = None
    size: FontSize
    line_height: LineHeight | None = None
    family: FontFamily

    @classmethod
    def _parse(cls, tokens):
        data: dict = {}
        i = 0
        normals = 0
        while i < len(tokens) and "size" not in data:
            t = tokens[i]
            word = t.lower_value if t.type == "ident" else None
            prior = len(data)
            if word in ("italic", "oblique"):
                angle = tokens[i + 1] if word == "oblique" and i + 1 < len(tokens) else None
                if angle is not None and angle.type == "dimension" and angle.lower_unit == "deg":
                    data["style"] = FontStyle(keyword="oblique", angle=angle.value)
                    i += 1
                else:
                    data["style"] = FontStyle(keyword=word)
            elif word == "small-caps":
                data["variant"] = word
            elif word in (
                "ultra-condensed",
                "extra-condensed",
                "condensed",
                "semi-condensed",
                "semi-expanded",
                "expanded",
                "extra-expanded",
                "ultra-expanded",
            ):
                data["width"] = word
            elif word in ("bold", "bolder", "lighter") or (t.type == "number" and t.value != 0):
                data["weight"] = _single([t])
            elif word in SizeKeyword.__args__ or word is None and t.type != "string":
                data["size"] = _single([t])
            elif word == "normal":
                normals += 1
            else:
                raise ValueError(f"unexpected font component {tinycss2.serialize([t])!r}")
            if "size" not in data and ((word != "normal" and prior == len(data)) or len(data) + normals > 4):
                raise ValueError("duplicate or excess font components")
            i += 1
        if "size" not in data:
            raise ValueError("font shorthand requires a size")
        if i < len(tokens) and tokens[i].type == "literal" and tokens[i].value == "/":
            if i + 1 >= len(tokens):
                raise ValueError("missing line-height after '/'")
            data["line_height"] = _single([tokens[i + 1]])
            i += 2
        if i >= len(tokens):
            raise ValueError("font shorthand requires a family")
        data["family"] = FontFamily._parse(tokens[i:])
        return data

    def to_css(self) -> str:
        parts = [p.to_css() if isinstance(p, CSSValue) else p for p in (self.style, self.variant, self.weight, self.width) if p is not None]
        size = self.size.to_css() + (f"/{self.line_height.to_css()}" if self.line_height else "")
        return " ".join([*parts, size, self.family.to_css()])


FontValue = Font | SystemFont | CSSWide | Var


class TextStyle(BaseModel):
    """Typography longhands that expand to declarations sharing one priority."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    font_family: FontFamily | CSSWide | Var | None = None
    font_size: FontSize | Length | Percentage | Deferred | CSSWide | None = None
    font_style: FontStyle | CSSWide | Var | None = None
    font_variant: Literal["normal", "small-caps"] | CSSWide | Var | None = None
    font_weight: FontWeight | CSSWide | Var | None = None
    line_height: LineHeight | CSSWide | Var | None = None
    letter_spacing: Spacing | CSSWide | Var | None = None
    word_spacing: Spacing | CSSWide | Var | None = None
    text_align: Literal["start", "end", "left", "right", "center", "justify", "match-parent"] | CSSWide | Var | None = None
    text_indent: Length | Percentage | Deferred | CSSWide | None = None
    text_transform: TextTransform | CSSWide | Var | None = None
    text_decoration: TextDecoration | CSSWide | Var | None = None
    text_decoration_line: TextDecorationLine | CSSWide | Var | None = None
    text_decoration_style: DecorationStyle | CSSWide | Var | None = None
    text_decoration_color: Color | CSSWide | Var | None = None
    text_decoration_thickness: Literal["auto", "from-font"] | Length | Percentage | Deferred | CSSWide | None = None
    white_space: Literal["normal", "pre", "nowrap", "pre-wrap", "break-spaces", "pre-line"] | CSSWide | None = None
    overflow_wrap: Literal["normal", "break-word", "anywhere"] | CSSWide | None = None
    word_break: Literal["normal", "break-all", "keep-all", "break-word"] | CSSWide | None = None
    hyphens: Literal["none", "manual", "auto"] | CSSWide | None = None
    color: HexColor | Color | Var | CSSWide | None = None
    important: bool = False

    @field_validator("font_size")
    @classmethod
    def _size(cls, value):
        return _nonneg(value)

    @model_validator(mode="after")
    def _decoration_shorthand(self) -> Self:
        longhands = (
            self.text_decoration_line,
            self.text_decoration_style,
            self.text_decoration_color,
            self.text_decoration_thickness,
        )
        if self.text_decoration is not None and any(value is not None for value in longhands):
            raise ValueError("Use either text-decoration or its longhands")
        return self

    def to_declarations(self) -> tuple:
        from .models import Declaration

        out = []
        for field in type(self).model_fields:
            value = getattr(self, field)
            if field == "important" or value is None:
                continue
            if field == "text_decoration" and isinstance(value, TextDecoration):
                out.extend(value.to_declarations(important=self.important))
                continue
            css = value.to_css() if isinstance(value, CSSValue) else str(value)
            out.append(Declaration(name=field.replace("_", "-"), value=css, important=self.important))
        return tuple(out)

    @classmethod
    def from_css(cls, css: str) -> Self:
        data: dict = {}
        priorities = set()
        for node in tinycss2.parse_blocks_contents(css, skip_comments=True, skip_whitespace=True):
            if node.type != "declaration":
                raise ValueError(f"expected a declaration, got {node.type}")
            field = node.lower_name.replace("-", "_")
            if field == "important" or field not in cls.model_fields:
                raise ValueError(f"TextStyle cannot represent property {node.name!r}")
            if field in data:
                raise ValueError(f"repeated property {node.name!r}; use a DeclarationBlock")
            data[field] = tinycss2.serialize(node.value).strip()
            priorities.add(node.important)
        if len(priorities) > 1:
            raise ValueError("mixed priorities; use a DeclarationBlock")
        return cls(**data, important=priorities == {True})

    def to_css(self) -> str:
        return "".join(d.css() for d in self.to_declarations())


def _has_substitution(tokens) -> bool:
    found = False
    for t in tokens:
        if t.type == "function":
            if t.lower_name == "var":
                Var.model_validate(Var._parse([t]))
            found |= t.lower_name in SUBSTITUTIONS
            found |= _has_substitution(t.arguments)
        elif t.type.endswith(" block"):
            found |= _has_substitution(t.content)
    return found


def _margin(css: str, limit: int = 4) -> None:
    tokens = _tokens(css)
    if len(tokens) > limit:
        raise ValueError(f"Expected at most {limit} margin components")
    for t in tokens:
        if not (t.type == "ident" and t.lower_value == "auto") and not (_dim(t) or _deferred(t)):
            raise ValueError(f"invalid margin value {tinycss2.serialize([t])!r}")


def _size(css: str) -> None:
    value = _single(_tokens(css))
    if value not in ("auto", "min-content", "max-content", "fit-content") and not isinstance(_nonneg(value), (Length, Percentage, Expression)):
        raise ValueError(f"invalid size {css!r}")


def _background(css: str) -> None:
    try:
        Color.from_css(css)
    except ValueError as exc:
        raise NotImplementedError("Only a color-only background value is checked") from exc


def _font(css: str) -> None:
    tokens = _tokens(css)
    if len(tokens) == 1 and tokens[0].type == "ident" and tokens[0].lower_value in SYSTEM_FONTS:
        return
    Font.from_css(css)


@cache
def _field_adapter(field: str) -> TypeAdapter[Any]:
    annotation = TextStyle.model_fields[field].annotation
    if annotation is None:
        raise TypeError(f"Missing annotation for TextStyle.{field}")
    return TypeAdapter(annotation)


def _longhand(field: str):
    def check(css: str):
        return _field_adapter(field).validate_python(css.lower())

    return check


_VALIDATORS = {
    "color": Color.from_css,
    "background-color": Color.from_css,
    "background": _background,
    "margin": _margin,
    "width": _size,
    "height": _size,
    "font": _font,
    "font-family": FontFamily.from_css,
    "font-size": FontSize.from_css,
    "font-style": FontStyle.from_css,
    "font-weight": FontWeight.from_css,
    "line-height": LineHeight.from_css,
    "letter-spacing": Spacing.from_css,
    "word-spacing": Spacing.from_css,
    "text-transform": TextTransform.from_css,
    "text-decoration": TextDecoration.from_css,
    "text-decoration-color": Color.from_css,
    "text-indent": _longhand("text_indent"),
    **{f"margin-{side}": lambda css: _margin(css, 1) for side in ("top", "right", "bottom", "left")},
    **{f"text-decoration-{p}": _longhand(f"text_decoration_{p}") for p in ("line", "style", "thickness")},
    **{f.replace("_", "-"): _longhand(f) for f in ("font_variant", "text_align", "white_space", "overflow_wrap", "word_break", "hyphens")},
}


def validate_property(name: str, value: Any) -> Status:
    """Validate a declaration value; raise ValueError when a supported property is invalid."""
    from .models import _keywords
    from .properties import Properties

    name = name.lower()
    key = "float_" if name == "float" else name.replace("-", "_")
    if key not in Properties.__annotations__:
        return "unsupported"
    if isinstance(value, (CSSValue, TextStyle)):
        css = value.to_css()
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        css = _num(value)
    else:
        css = str(value)
    tokens = _tokens(css)
    if len(tokens) == 1 and tokens[0].type == "ident" and tokens[0].lower_value in CSS_WIDE:
        return "supported"
    if _has_substitution(tokens):
        return "deferred"
    # Preserve syntax outside the implemented grammars, including CSS math.
    if any(t.type == "function" and t.lower_name not in COLOR_FUNCTIONS for t in tokens):
        return "unsupported"
    validator = _VALIDATORS.get(name)
    if validator is None:
        keywords = _keywords(key)
        if not keywords or any(t.type != "ident" or t.value.startswith("-") for t in tokens):
            return "unsupported"
        if " ".join(t.lower_value for t in tokens) not in keywords:
            raise ValueError(f"Invalid {name} value {css!r}")
        return "supported"
    try:
        validator(css)
    except NotImplementedError:
        return "unsupported"
    return "supported"
