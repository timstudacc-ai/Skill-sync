# Python Coding Guidelines (PEP 8)

## 1. Priority Rule: Match Surrounding Code

When patching or extending existing code, always match the style of the surrounding module or function, even when it conflicts with rules in this document. Never break backwards compatibility solely to comply with PEP 8.

```python
# Surrounding file uses camelCase for legacy API compatibility

# Correct: matches surrounding file
def getSensorValue(sensorId):
    return read_raw(sensorId)

# Wrong: introduces inconsistent style or breaks callers
def get_sensor_value(sensor_id):
    return read_raw(sensor_id)
```

## 2. Code Layout and Indentation

Use 4 spaces per indentation level. Never mix tabs and spaces; use tabs only when matching existing tab-indented files.

Limit code lines to 79 characters (or up to 99 characters only if the project explicitly agrees). Wrap comments and docstrings at 72 characters.

Wrap long expressions using implicit continuation inside `()`, `[]`, or `{}` instead of backslashes (`\`). Align wrapped elements vertically with the opening delimiter or use a hanging indent with no arguments on the first line.

Break lines **before** binary operators (Knuth style).

For multiline `if` conditions where the continuation line aligns with the 4-space nested body, visually distinguish them using extra indentation on the continuation line, a comment before the body, or consistent local style.

Align closing `)`, `]`, or `}` on multiline constructs either under the first non-whitespace character of the last line or under the first character of the line that starts the construct.

Surround top-level function and class definitions with 2 blank lines, and method definitions inside classes with 1 blank line. Control-L (`^L`) form-feed characters may be used to separate related pages in a file, though note that some editors and web viewers display them as a glyph instead of a page break.

```python
# Correct: hanging indent, implicit continuation, break before binary operators
def calculate_income(
    gross_wages,
    taxable_interest,
    dividends,
    qualified_dividends,
):
    income = (
        gross_wages
        + taxable_interest
        + (dividends - qualified_dividends)
    )
    return income


# Correct: multiline if-statement with extra continuation indent
if (
    this_is_one_thing
    and that_is_another_thing
):
    do_something()

# Correct: closing bracket aligned with start of construct or last item
items_aligned_start = [
    1, 2, 3,
    4, 5, 6,
]
items_aligned_content = [
    1, 2, 3,
    4, 5, 6,
    ]


class SensorReader:
    def read(self):
        return 0

    def reset(self):
        pass


# Wrong: arguments on first line with hanging indent, break after operator,
# and wrong blank line count
def calculate_income(gross_wages,
    taxable_interest):
    income = (gross_wages +
              taxable_interest)
    return income
class SensorReader:
    def read(self):
        return 0


    def reset(self):
        pass
```

## 3. Source Encoding, Module Dunders, and Imports

### Encoding and Non-ASCII Data

Use UTF-8 encoding without an encoding declaration. Keep all identifiers ASCII-only and in English.

Use non-ASCII characters sparingly (preferably only for place names and human names). When using non-ASCII characters as data, avoid noisy Unicode characters (such as combining-mark "Zalgo" text) and byte order marks (BOMs).

### Module Dunders

Place module-level dunders (`__all__`, `__version__`, `__author__`) after the module docstring and before any imports—except `from __future__` imports, which must come first.

### Imports

Put each `import` on its own line. Multiple names from one module are allowed with `from ... import ...`.

Place imports at the top of the file, grouped in this order with 1 blank line between groups:

1. Standard library imports
2. Related third-party imports
3. Local application or library imports

Prefer absolute imports over relative imports.

Importing a class directly (`from myclass import MyClass`) is acceptable. If doing so causes local name clashes, import the module explicitly (`import myclass`) and qualify references (`myclass.MyClass`).

Avoid wildcard imports (`from module import *`). The only defensible exception is republishing an internal interface as part of a public API (for example, overriding a pure-Python implementation with an optional accelerator module), while still adhering to public/internal interface rules.

```python
# Correct
"""Sensor acquisition module."""

from __future__ import annotations

__all__ = ["SensorClient"]
__version__ = "1.0.0"

import os
import sys
from subprocess import PIPE, Popen

import numpy as np

from mypkg.drivers import i2c
from mypkg.client import SensorClient

# Correct: module-qualified import to avoid local name clash
import mypkg.legacy_client
legacy = mypkg.legacy_client.SensorClient()

# Wrong: multi-module import, wrong order, unnecessary wildcard import,
# misplaced dunder
import sys, os
from mypkg.drivers import *
import numpy as np
__version__ = "1.0.0"
```

## 4. String Quotes and Trailing Commas

Pick either single (`'...'`) or double (`"..."`) quotes and use them consistently. Switch outer quote types to avoid backslash escapes inside strings. Always use triple double quotes (`"""..."""`) for docstrings.

Always include a trailing comma for single-element tuples (prefer parentheses around them). Use trailing commas on multiline lists, dicts, and argument lists when elements are expected to grow.

```python
# Correct
MESSAGE = "It's ready."
SINGLE_TUPLE = ("sensor.cfg",)
SUPPORTED_MODES = [
    "idle",
    "active",
]

# Wrong: unnecessary escaping, missing tuple comma, inline trailing comma
MESSAGE = 'It\'s ready.'
SINGLE_TUPLE = ("sensor.cfg")
SUPPORTED_MODES = ["idle", "active",]
```

## 5. Whitespace in Expressions and Statements

Avoid extraneous whitespace:

- Immediately inside `()`, `[]`, or `{}`.
- Immediately before `,`, `;`, or `:`.
- Immediately before the `(` of a function call or the `[` of an index/slice.
- Around `=` for keyword arguments or default parameter values (when unannotated).
- Multiple spaces around operators solely to align assignments.
- Trailing whitespace at the end of any line.

In slices, treat `:` as a binary operator with equal spacing on both sides (or omit spaces for simple slices).

Surround binary operators (`=`, `+=`, `==`, `!=`, `<`, `>`, `in`, `is`, `and`, `or`) with a single space on each side. When mixing operators of different precedence, you may omit spaces around the highest-precedence operators.

Do not put compound statements (`if`, `for`, `while`, `;`) on a single line.

```python
# Correct
spam(ham[1], {eggs: 2})
x = 1
y = 2
long_variable = 3
hypot2 = x*x + y*y
subset = items[lower + offset : upper + offset]


def connect(host, port=8080):
    if host == "localhost":
        start_local()


# Wrong: extraneous spaces, aligned equals, spaces around default '=',
# and single-line compound statements
spam( ham[ 1 ], { eggs: 2 } )
x             = 1
y             = 2
long_variable = 3
subset = items[lower + offset: upper + offset]


def connect(host, port = 8080):
    if host == "localhost": start_local()
```

## 6. Comments and Docstrings

Keep comments synchronized with code changes. Write comments in English unless you are 120% certain the code will never be read by people who do not speak your language.

Write comments as complete sentences with a capitalized first word (unless starting with a lowercase identifier). Use two spaces after a sentence-ending period in multi-sentence comments (except after the final sentence).

Use block comments (`# ` followed by a single space) indented to the same level as the code they describe. Separate paragraphs inside block comments with a line containing a single `#`.

Use inline comments sparingly, separated by at least 2 spaces from the statement. Explain **why** something is done, never **what** the code does.

Write PEP 257 docstrings (`"""..."""`) for all public modules, functions, classes, and methods. Close multiline docstrings with `"""` on its own line; keep one-line docstrings on a single line.

```python
# Correct
def read_adc(channel):
    """Return the calibrated voltage reading for the given ADC channel."""
    # Wait 5 ms for the reference voltage to settle after a mux switch.  A
    # shorter delay produces noisy initial samples on cold starts.
    #
    # See hardware datasheet section 4.2 for settling curve details.
    delay_ms(5)
    raw = sample(channel)
    return raw * SCALE_FACTOR  # Compensate for 2:1 resistor divider.


# Wrong: states "what" instead of "why", single space before inline comment,
# non-standard docstring quotes
def read_adc(channel):
    '''Return reading'''
    delay_ms(5) # Sleep 5 ms
    raw = sample(channel)
    return raw * SCALE_FACTOR # Multiply by scale factor
```

## 7. Naming Conventions

### Names to Avoid

Never use the characters `'l'` (lowercase L), `'O'` (uppercase O), or `'I'` (uppercase I) as single-character variable names—they are indistinguishable from `1` and `0` in many fonts. Use `'L'` if needed, or choose a descriptive name.

```python
# Correct
for line_idx, line in enumerate(lines):
    total_offset = offset_count + 1

# Wrong: ambiguous single-character names
for l, O in enumerate(lines):
    I = O + 1
```

### Standard Identifier Styles

| Construct | Convention | Example |
|---|---|---|
| Packages | short, all-lowercase (avoid underscores) | `mypkg` |
| Modules | short, `snake_case` | `sensor_driver.py` |
| Classes | `CapWords` | `SensorDriver` |
| Exceptions | `CapWords` + `Error` suffix (for errors) | `SensorTimeoutError` |
| Type Variables | `CapWords`, short (`_co`/`_contra` for variance) | `T`, `AnyStr`, `VT_co` |
| Functions & Methods | `snake_case` | `read_sensor_data` |
| Variables & Module Globals | `snake_case` | `sample_count` |
| Constants | `UPPER_SNAKE_CASE` | `MAX_RETRY_COUNT` |
| Instance method 1st arg | `self` | `def read(self):` |
| Class method 1st arg | `cls` | `def from_cfg(cls, cfg):` |

Module-level globals intended for use inside one module follow `snake_case`. Modules designed for `from M import *` must use `__all__` to prevent exporting globals, or prefix internal globals with a single leading underscore (`_`).

### Underscore Conventions and Keyword Collisions

- Prefer a synonym or alternative spelling over appending a trailing underscore when avoiding Python keyword collisions (e.g., `kind` or `cls_name` instead of `class_`). Use `single_trailing_` only when no clear synonym exists.
- `_single_leading`: Weak internal-use indicator (not imported by `from M import *`).
- `__double_leading`: Triggers class attribute name mangling (`_ClassName__attr`). Use only to avoid name conflicts in classes designed for subclassing.
- `__double_leading_and_trailing__`: Reserved for Python "magic" objects/attributes (`__init__`, `__file__`). Never invent custom dunder names.

### Designing for Inheritance

Always decide explicitly whether class methods and instance variables should be public or non-public. When in doubt, make them non-public (single leading `_`).

Public attributes must have no leading underscores. If a public attribute name collides with a reserved keyword, append a single trailing underscore (`class_`).

For simple public data attributes, expose the attribute directly rather than writing `get_`/`set_` accessor methods. If functional behavior is needed later, convert the attribute into a `@property`—keep property implementations fast and free of unexpected side effects.

If a class is intended to be subclassed and has attributes subclasses should not use, consider double leading underscores (`__attr`) to avoid subclass name clashes.

```python
# Correct
MAX_RETRIES = 3
_default_timeout = 1.0


class PacketError(Exception):
    pass


class PacketParser:
    def __init__(self, packet_kind):
        self.packet_kind = packet_kind  # Public data attribute (no getter/setter)
        self._buffer = []               # Non-public internal attribute
        self.__internal_state = 0       # Mangled to prevent subclass clash

    @property
    def buffer_size(self):
        return len(self._buffer)

    @classmethod
    def from_bytes(cls, data):
        return cls(packet_kind="raw")


# Wrong: camelCase, invented dunder, unnecessary getter/setter, non-standard self
maxRetries = 3


class packet_fault(Exception):
    pass


class packetParser:
    def __my_custom_dunder__(this, class_):
        this._packet_kind = class_

    def get_packet_kind(this):
        return this._packet_kind
```

## 8. Public and Internal Interfaces

Explicitly declare a module's public API with `__all__`. Set `__all__ = []` for modules with no public API.

Prefix internal modules, packages, attributes, and helper functions with a single leading underscore (`_`). Treat imported names as implementation details unless explicitly exported in `__all__`.

```python
# Correct
__all__ = ["connect", "SensorError"]


def connect():
    return _open_bus()


def _open_bus():
    return True
```

## 9. Control Flow, Comparisons, and String Operations

Compare singletons like `None` using `is` or `is not`—never `==` or `!=`. Prefer `if x is not None:` over `if not x is None:`.

Never compare booleans to `True` or `False` using `==` or `is`.

Rely on truthiness for empty sequences (`if not seq:` / `if seq:`), not `len(seq) == 0`.

Use `isinstance(obj, cls)` instead of `type(obj) is cls`.

Use `.startswith()` and `.endswith()` instead of string slicing for prefix/suffix checks.

Do not rely on CPython's in-place string concatenation optimization (`a += b` in loops). Use `"".join(...)` in performance-sensitive code to guarantee linear-time performance across all Python implementations.

```python
# Correct
if result is not None:
    process(result)

if is_ready and items:
    send(items)

if isinstance(value, int):
    handle_int(value)

if filename.startswith("log_"):
    archive(filename)

payload = "".join(chunks)

# Wrong
if result != None:
    process(result)

if is_ready == True and len(items) > 0:
    send(items)

if type(value) is int:
    handle_int(value)

if filename[:4] == "log_":
    archive(filename)

payload = ""
for chunk in chunks:
    payload += chunk
```

## 10. Functions, Lambdas, and Return Statements

Always use `def` instead of binding a `lambda` expression directly to an identifier.

Be consistent in `return` statements: either all return paths in a function explicitly return a value (using `return None` when appropriate), or none do.

```python
# Correct
def double(val):
    return 2 * val


def find_item(items, target):
    for item in items:
        if item == target:
            return item
    return None


# Wrong: assigned lambda, inconsistent implicit/explicit return
double = lambda val: 2 * val


def find_item(items, target):
    for item in items:
        if item == target:
            return item
    return
```

## 11. Exception Handling and Context Managers

Derive custom exceptions from `Exception`, not `BaseException`.

Catch specific exceptions rather than using bare `except:`. Restrict bare `except:` strictly to two cases:

1. Printing or logging the traceback so the user is aware an error occurred.
2. Performing cleanup work and immediately re-raising the exception with a bare `raise` (though catching `Exception` is still usually preferable).

Keep `try` blocks minimal—only wrap the code expected to raise the exception.

Use exception chaining (`raise NewError(...) from err`, or `from None` to suppress) when raising a new exception inside an `except` handler to preserve or explicitly control tracebacks.

Use `with` statements (context managers) to ensure resources are released cleanly. Invoke context managers through separate functions or methods whenever they do something other than acquire and release resources—do not hide unrelated side effects inside `__enter__` / `__exit__`.

```python
# Correct
try:
    value = collection[key]
except KeyError as err:
    raise ConfigLookupError(f"Missing key: {key}") from err
else:
    return process(value)

with open(path, encoding="utf-8") as cfg_file:
    data = cfg_file.read()

with conn.begin_transaction():
    do_stuff_in_transaction(conn)

# Wrong: bare except, overly broad try block, unclosed resource,
# hidden transaction side effect in context manager
try:
    return process(collection[key])
except:
    raise ConfigLookupError("Lookup failed")

cfg_file = open(path)
data = cfg_file.read()
cfg_file.close()

with conn:
    do_stuff_in_transaction(conn)
```

## 12. Type Annotations

Follow PEP 484 for function annotations and PEP 526 for variable annotations. Avoid experimental or non-type uses of annotations in shared or standard-library-style code.

Follow normal colon spacing (`param: type`) and put spaces around `->`.

When combining a parameter annotation with a default value, put spaces around `=`.

For variable annotations, place no space before `:`, a single space after `:`, and single spaces around `=`.

```python
# Correct
count: int = 0
timeout: float


def fetch(url: str, retries: int = 3) -> bytes:
    return b""


# Wrong: missing spaces around '=' with annotation, wrong colon/arrow spacing
count : int=0


def fetch(url:str, retries: int=3)->bytes:
    return b""
```