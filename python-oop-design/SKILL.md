---
name: python-oop-design
description: >-
  Provides general guidelines for writing Python object-oriented architecture around
  one-responsibility classes and composition. Use whenever the user asks how to design
  classes or modules, how to structure a Python feature, whether a class should exist,
  how to divide responsibilities, when to use composition instead of inheritance, or how
  to review an OOP design. Also use when a class is described with "and", when a
  Manager/Helper/Util class appears, when free functions pass a session object into
  everything, or when a design needs a clear owner for state — even if the user never
  says "OOP", "SOLID", or "composition".
version: 1.0.0
category: software_engineering
---

# Python OOP Architecture: One Responsibility per Class, Composition over God Classes

Use this skill when designing a Python class graph from scratch, choosing where a piece
of behavior belongs, or judging whether an existing design has the right boundaries.

Two rules carry most of the weight:

1. **One class, one reason to change.** A class owns one job and the state that job needs.
2. **Compose, do not inherit, for services.** An object holds the collaborators it needs
   as parts. Inheritance is reserved for a true "is a" relationship with shared behavior.

Everything below explains how to apply those rules, how to recognize when they are being
violated, and why the common alternatives fail.

## 1. Design from behavior, not from nouns

Do not start by listing nouns in the domain and making a class for each. Start with the
things the system must do.

Write the use cases as short sentences:

- "Open an existing document by ID."
- "Add a heading with a level."
- "Add a table with columns and rows."
- "Save all accumulated blocks."
- "Verify the saved document."

For each sentence, record:

| Question | Why it matters |
| --- | --- |
| What input does it need? | Defines the method signature and the data it must receive per call. |
| What state does it read or write? | Reveals which object should own the behavior. |
| What external system does it touch? | Separates policy from I/O. |
| What future change would alter it? | Gives the real change driver, not a guessed one. |

Group the use cases by the state they touch and the change that would force them to
change. Each group is a candidate class. A group that changes for two unrelated reasons
is two classes.

### The tests for one responsibility

- **One-sentence test:** describe the class without using "and". If you need "and", it has
  at least two jobs.
- **Field-cohesion test:** list the fields each method touches. Methods that use disjoint
  field sets usually belong to different classes.
- **Change-driver test:** name the future change that would edit each method. Methods with
  different answers belong apart.
- **Constructor test:** a constructor taking collaborators from unrelated domains is a
  warning that the class spans several jobs.
- **Test-setup test:** if checking one rule requires building most of the object and
  several mocks, the rule lives too deep inside a larger class.

## 2. Give each class a distinct purpose

Splitting is not the goal by itself. A design with ten one-method classes can be as bad as
one god class: it fragments behavior without giving any class a real reason to exist.
Every class should have a distinct job, a distinct change driver, and a name that states
that job.

| Role | Purpose | Holds the owner? | Examples |
| --- | --- | --- | --- |
| Owner | Identity, lifecycle, invariants, the main state store | — | `DocumentSession`, `Order` |
| Authoring service | Validates input and mutates the owner's store | Yes, because it mutates owner state | `DocumentBuilder` |
| Compiler / renderer | Transforms owner state into external request objects | Yes, for stable configuration | `DocumentRenderer` |
| Feature service | Per-item logic with no owner state | No | `ParagraphWriter`, `TableWriter` |
| Verifier | Read-only checks over owner state | Yes, read-only | `DocumentVerifier` |
| Gateway / client | External I/O | No, or narrow config only | `DocsClient` |
| Policy / strategy | A swappable decision or algorithm | No, receives inputs | `RetryPolicy`, `PricingRule` |
| Value object | Immutable data with validation | No | `Money`, `DateRange` |

These are roles, not a required file layout. Small projects may need only an owner and one
service. Large projects may combine several roles in one package. What matters is that two
classes never own the same job, and one class never owns two unrelated jobs.

## 3. Apply the composition rules

**Keep lifecycle and state in the owner.** The owner holds identity, the main store, and
the operations that protect invariants. It delegates other work instead of implementing it.

**Give services only the reference they need.** A builder that appends to `owner.blocks`
needs the owner. A writer that turns one block into request dictionaries needs only the
block. Passing the whole owner to a service that uses two fields creates accidental
coupling and makes the service harder to test.

**Hold a back-reference only for stable state.** A collaborator may hold the owner when it
needs configuration that does not change during a call, such as `blocks`, `tab_id`, or
`usable_width_pt`. It must not hold data that changes between calls.

**Pass changing data per call.** Indices, cursors, snapshots, timestamps, and revision IDs
change between calls. Store them on a long-lived collaborator and the next call silently
uses stale values. This is the same failure as predicting a server-assigned offset: the
world moved and the object did not notice.

**Build collaborators after the owner is initialized.** Pass `self` only after every field
the collaborator reads exists. A collaborator that receives a half-built owner fails in
ways that depend on construction order.

**Keep the dependency graph acyclic.** `Owner -> Collaborator -> Owner` is legal in Python
because references are not ownership pointers, but it makes mutation order unpredictable
and turns a package split into a circular import. Prefer one direction. If a cycle seems
necessary, check whether the collaborator really needs the owner or only a narrow value
from it.

**Default-construct, optionally inject.** Let the owner create its normal collaborators so
callers stay simple, and allow constructor overrides for tests. A dependency injection
framework is unnecessary for a small graph.

**Expose the owner, not its parts.** The public API should be `owner.act()`, not
`owner.renderer.lists.act()`. Reach-through couples callers to an internal layout that
should be free to change.

## 4. Choose composition or inheritance deliberately

Use **composition** when an object uses another object's behavior as a part of its job.
The owner delegates; the collaborator stays replaceable and independently testable.

Use **inheritance** only when all three are true:

1. The child is genuinely a special case of the parent ("is a", not "uses a").
2. The parent provides shared implementation or a real contract the child refines.
3. Substituting the child for the parent is safe everywhere the parent is accepted.

If a base class exists only to share a name or a namespace, it is not a base class. If
each subclass adds one method and shares no behavior, the hierarchy is a folder. Flatten
it into one class with grouped methods or into stateless services.

Composition also gives you substitution without a class tree: a policy object, a client,
or a writer can be replaced by another object with the same small interface, which is
easier to test and avoids fragile parent-child coupling.

## 5. Name by role, not by vague suffix

Names are part of the design because they state the boundary. Prefer names that say what
the object does:

| Weak name | Problem | Better name |
| --- | --- | --- |
| `DocumentManager` | "Manager" hides the job | `DocumentSession` |
| `DocumentHelper` | "Helper" is not a responsibility | `DocumentBuilder` |
| `Utils` | A namespace pretending to be a class | A named pure function or `writer_common` module |
| `ParagraphIO` | Claims I/O that does not happen | `ParagraphWriter` |
| `BaseHandler` | Inheritance for its own sake | A `Protocol` plus concrete services |
| `DataProcessor` | Too broad to review | `ReportFormatter`, `CsvImporter` |

Suffixes that usually describe a real job: `Builder`, `Renderer`, `Verifier`, `Client`,
`Repository`, `Policy`, `Parser`, `Writer`. Avoid `Manager`, `Helper`, `Util`, and `IO`
unless the object genuinely manages a lifecycle, helps nothing in particular, or performs
I/O.

## 6. Design the public surface before the internals

Write the intended usage as a short snippet first:

```python
session = DocumentSession.open(doc_id)
session.builder.add_heading("1. Review", level=1)
session.builder.add_paragraph("Body", alignment="JUSTIFIED")
session.save()
session.verify()
```

If the snippet reads badly, the graph is wrong. Common symptoms:

- The caller constructs three collaborators just to do one job: the owner should compose
  them.
- The caller calls a collaborator's collaborator: the owner should expose the operation.
- The caller passes the same context object into every call: a method or a builder is
  missing.
- The caller must know the order of internal phases: the owner should orchestrate them.

Keep internal collaborators out of the public surface. Callers should be able to use the
owner without knowing how it is assembled.

## 7. Wrong and correct architectures

### Wrong: pointer-style free functions

```python
def add_heading(document: Any, text: str) -> Any:
    _require_session(document)
    document.blocks.append({"type": "heading", "text": text})
    return document

session = new_document(doc_id)
add_heading(session, "Title")
save(session)
```

This copies a C pattern: a data struct passed to free functions that mutate it. The `Any`
annotation hides the contract, any module can mutate the session, validation has no owner,
and nothing prevents calling `save` before any content exists. The behavior belongs on the
object that owns the state.

### Wrong: one god class

```python
class DocumentSession:
    def open(self, doc_id): ...
    def add_heading(self, text): ...
    def add_table(self, rows, columns): ...
    def compile_structure(self, elements, marker): ...
    def compile_formatting(self, elements, marker): ...
    def save(self): ...
    def verify(self): ...
```

Lifecycle, authoring, request compilation, and verification change for different reasons,
so every feature edits the same class. Testing one validation rule needs the whole object,
and the class's internals leak into callers. This is the failure the one-sentence test is
designed to catch: the class needs "and" several times.

### Wrong: inheritance as a folder

```python
class DocumentIO:
    def add_heading(self, text): ...

class ParagraphIO(DocumentIO):
    def add_paragraph(self, text): ...

class TableIO(DocumentIO):
    def add_table(self, rows, columns): ...
```

The base class shares no implementation, each child adds one method, and the `IO` suffix
claims I/O that never happens. This is not a class hierarchy; it is a namespace with extra
steps. Use one builder with grouped methods, or compose stateless feature services when
the logic grows.

### Wrong: reach-through and shared mutable state

```python
class DocumentBuilder:
    def add_bullet_list(self, items):
        self._session.renderer.lists.normalize_items(items)
```

Authoring now depends on rendering's internal parts. Renaming or splitting `ListWriter`
breaks authoring, and a normalization change can affect compilation mid-save. Give the
builder its own stateless `ListWriter`, or move normalization into a shared pure function.

### Correct: owner plus composed services

```python
class DocumentSession:
    def __init__(self, doc_id):
        self.doc_id = doc_id
        self.blocks = []
        self.renderer = DocumentRenderer(self)
        self.builder = DocumentBuilder(self)

    @classmethod
    def open(cls, doc_id):
        ...

    def save(self):
        ...

    def verify(self):
        ...


class DocumentBuilder:
    def __init__(self, session):
        self._session = session

    def add_heading(self, text, level=1):
        ...
        self._session.blocks.append({"type": "heading", "text": text, "level": level})
        return self._session


class DocumentRenderer:
    def __init__(self, session):
        self._session = session
        self.paragraphs = ParagraphWriter()
        self.lists = ListWriter()
        self.tables = TableWriter()

    def compile_delete(self, elements, marker):
        ...

    def compile_insert(self, marker_index):
        ...

    def compile_formatting(self, elements, marker):
        ...


class ParagraphWriter:
    def structure_insert(self, block, index):
        ...

    def compile_style(self, block, start, end):
        ...
```

Why this shape works:

- `DocumentSession` owns identity, the block store, lifecycle, and orchestration. It is the
  only object the caller needs.
- `DocumentBuilder` owns input validation and block assembly. It holds the session because
  it appends to the session's store.
- `DocumentRenderer` owns the translation from blocks to Docs API requests. It holds the
  session for stable configuration only.
- `ParagraphWriter`, `ListWriter`, and `TableWriter` own one block family each and hold no
  state, so they are trivially testable and cannot drift between calls.
- `DocumentVerifier` owns read-back checks and nothing else.

Each class changes for one reason. None of them is a renamed utility bucket. The graph is
acyclic: session holds builder and renderer, renderer holds writers, writers hold nothing.

## 8. Worked example: Google Docs writer

The detailed before/after code and the rejected alternatives are in
[references/gwscli-writer-case-study.md](references/gwscli-writer-case-study.md).

The design started as free functions taking `document: Any`, then grew into a
`DocumentSession` that also authored content, compiled requests, and verified results. The
collaborators were eventually separated by change driver:

| Class | Owns | Changes when |
| --- | --- | --- |
| `DocumentSession` | Identity, block store, lifecycle, save orchestration | The connection or save protocol changes |
| `DocumentBuilder` | Argument validation and block assembly | A block type or validation rule changes |
| `DocumentRenderer` | Docs API request shape | The API request schema changes |
| `ParagraphWriter` / `ListWriter` / `TableWriter` | Per-family request compilation | One block family changes |
| `DocumentVerifier` | Read-back integrity checks | A check or check key changes |

The renderer and verifier hold the session for stable state. The writers are stateless.
Changing indices are method arguments, not instance fields, because every insert shifts
them. The public usage stays on the session and its builder; callers never touch the
renderer.

## 9. Design checklist

- Can you state each class's responsibility in one sentence without "and"?
- Does each method touch a coherent subset of the class's fields?
- Does every class have a distinct purpose, rather than existing to make the split look
  finer?
- Is every collaborator either stateless or narrowly scoped?
- Does any collaborator hold the owner without needing stable owner state?
- Are changing indices, cursors, and revisions method arguments rather than instance state?
- Is inheritance used only for a true is-a relationship with shared behavior?
- Does the public API expose only the owner, never `owner.renderer...`?
- Can each collaborator be tested without building the whole owner?
- Are package imports acyclic after the design is drawn?
- Does the usage snippet read like the caller's job, not like the internal wiring?

## Output contract

When the user asks for a design or a review, return:

1. A responsibility table with `Class`, `Owns`, `Changes when`.
2. A composition diagram in a `mermaid` `classDiagram` block.
3. The intended public usage in a short code block.
4. Rejected alternatives, each with the concrete failure it causes.
5. Open risks: cycles, stale state, exposed internals, or ambiguous ownership.

Keep the answer proportional. A five-class design does not need a twenty-page document,
but it does need the responsibility boundaries and the reason each boundary exists.
