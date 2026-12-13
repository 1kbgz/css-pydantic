# css-pydantic

Write CSS in Python with Pydantic models and editor completion

[![Build Status](https://github.com/1kbgz/css-pydantic/actions/workflows/build.yaml/badge.svg?branch=main&event=push)](https://github.com/1kbgz/css-pydantic/actions/workflows/build.yaml)
[![codecov](https://codecov.io/gh/1kbgz/css-pydantic/branch/main/graph/badge.svg)](https://codecov.io/gh/1kbgz/css-pydantic)
[![License](https://img.shields.io/github/license/1kbgz/css-pydantic)](https://github.com/1kbgz/css-pydantic)
[![PyPI](https://img.shields.io/pypi/v/css-pydantic.svg)](https://pypi.python.org/pypi/css-pydantic)

## Write a stylesheet

Install with `pip install css-pydantic`. Python 3.10 or later is required.

```python
from css_pydantic import media, rule, stylesheet

cards = rule(".cards", display="grid", grid_template_columns="1fr 1fr", gap="1rem")
mobile = media("(max-width: 40rem)", rule(".cards", grid_template_columns="1fr"))
css = stylesheet(cards, mobile, scope="#catalog")
```

The result is ordinary CSS. Omit `scope` for a page-wide stylesheet.

```css
@scope (#catalog) {
.cards{display:grid;grid-template-columns:1fr 1fr;gap:1rem;}
@media (max-width: 40rem){.cards{grid-template-columns:1fr;}}
}
```

## Properties and values

Use underscores for property names, as in `font_size="1rem"`. Use `float_` for
`float`. Numeric values have no implicit unit. Editors can suggest property
names and keywords from the generated `Properties` type.

`rule()` checks keyword argument names, simple keyword choices and combinations
for `display`. For example, `display="grdi"` raises
`ValueError`. The browser resolves variables and interprets selectors, queries
and complex values such as `calc()`.

Use `Declaration` for a literal CSS property, including custom properties,
new syntax and repeated fallbacks. The output follows the order of the
positional declarations, then the keyword arguments.

```python
from css_pydantic import Declaration, rule

theme = rule(":root", Declaration(name="--accent", value="indigo"))
row = rule(".row", Declaration(name="display", value="-webkit-box"), display="flex")
highlight = rule("mark", Declaration(name="color", value="var(--accent)", important=True))
```

Use trusted input. The library checks for HTML style end tags but does not
sanitize arbitrary CSS.

## Store and load rules

`Declaration`, `Rule`, `Media` and `StyleSheet` are frozen Pydantic models.
The JSON representation preserves declaration order and duplicate properties.

```python
from css_pydantic import StyleSheet

sheet = StyleSheet(rules=(theme, row, highlight))
restored = StyleSheet.model_validate_json(sheet.model_dump_json())
assert restored.css() == sheet.css()
```

## Update the catalog

Run `make develop` and `python tools/generate.py` from a checkout.
The generator verifies a pinned [MDN Data](https://github.com/mdn/data) archive
(CC0) and writes the Python types. Installed packages require no JavaScript or
network access to render CSS.

> [!NOTE]
> This library was generated using [copier](https://copier.readthedocs.io/en/stable/) from the [Base Python Project Template repository](https://github.com/python-project-templates/base).
