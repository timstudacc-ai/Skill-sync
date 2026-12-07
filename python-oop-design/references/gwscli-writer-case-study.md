# Case study: Google Docs writer

This case study shows the same requirements expressed as three weak architectures and one
composition-based architecture. It is evidence for the rules in `SKILL.md`, not a
step-by-step refactoring recipe.

## Context

The writer lets a caller build formatted content in memory and write it to an existing
Google Doc through the `gwscli` command-line wrapper. The public job is small:

- Open a document by ID.
- Add headings, paragraphs, captions, lists, tables, and page breaks.
- Save everything.
- Verify the saved result.

The implementation talks to a remote API whose character indices change after every
insert. That constraint matters for state ownership: anything that changes between calls
must be passed per call, not stored on a long-lived object.

## Requirements as use cases

| Use case | Input | State touched | Change driver |
| --- | --- | --- | --- |
| Open | Document ID, optional marker | Session identity, snapshot | Connection or lookup protocol |
| Add heading | Text, level | `blocks` store | Heading validation or block shape |
| Add paragraph | Text, formatting flags | `blocks` store | Paragraph validation or style options |
| Add table | Columns, rows, headers | `blocks` store | Table validation or block shape |
| Save | None | Remote document | Docs API request schema |
| Verify | None | Read-back document | Integrity checks |

The first four use cases change when authoring rules change. Save changes when the API
request shape changes. Verify changes when the definition of a correct document changes.
Those are three different reasons, so they are three different owners.

## Wrong architecture 1: pointer-style free functions

```python
def new_document(doc_id, *, start_marker=None, tab_id=None):
    ...

def add_heading(document: Any, text: str, level: int = 1) -> Any:
    _require_session(document)
    document.blocks.append({"type": "heading", "text": text, "level": level})
    return document

def save(document: Any) -> None:
    ...

session = new_document(doc_id)
add_heading(session, "1. Introduction")
save(session)
```

Why it fails:

- `document: Any` is not a contract. Type checkers and readers learn nothing.
- Any module can mutate `blocks` directly, so validation is optional in practice.
- There is no owner for the legal call order. `save()` can run before any content exists.
- The pattern is a C struct passed to free functions. Python supports methods precisely so
  behavior can live with the state it protects.
- A test that checks heading validation still has to construct a full session dictionary.

The user's objection was direct: the structure mirrored a C coding background, where a
method takes a pointer to the class. That is the wrong mental model for Python OOP.

## Wrong architecture 2: one god class

```python
class DocumentSession:
    def open(self, doc_id): ...
    def add_heading(self, text, level=1): ...
    def add_paragraph(self, text, **style): ...
    def add_table(self, columns, rows): ...
    def compile_structure(self, elements, marker): ...
    def compile_formatting(self, elements, marker): ...
    def save(self): ...
    def verify(self): ...
```

This is the natural next step after moving the free functions onto the session, and it is
still wrong. One class now changes when:

- The connection protocol changes (`open`, `save`).
- A block type or validation rule changes (`add_*`).
- The Docs API request schema changes (`compile_*`).
- The definition of a valid document changes (`verify`).

Four change drivers, one file. Every feature edits the same class, tests for one validation
rule construct the whole session, and the renderer's internals leak into callers. The class
description needs "and" several times, which is the one-sentence test failing.

The user caught this after the first OOP pass: the session should only create the session
and save the document, not add tables or edit content.

## Wrong architecture 3: inheritance as a folder

The user proposed a `Document_IO` base class with `paragraphs_IO`, `tables_io`, and
`lists_io` children. The instinct to separate authoring was correct; the shape was not.

```python
class DocumentIO:
    def add_heading(self, text): ...

class ParagraphIO(DocumentIO):
    def add_paragraph(self, text): ...

class TableIO(DocumentIO):
    def add_table(self, columns, rows): ...
```

Why it fails:

- The base class shares no implementation. It exists only to hold a name.
- Each child adds one method, so the hierarchy fragments behavior without giving any class
  a real job.
- The `IO` suffix claims input/output that never happens; these methods validate arguments
  and append dictionaries to a list.
- Nothing about `ParagraphIO` is a special case of `DocumentIO` in the "is a" sense. It is
  a service the design uses.

The corrected shape was one flat `DocumentBuilder` with grouped methods, plus stateless
writers only where per-block compilation became substantial. Splitting is justified by a
distinct change driver, not by the desire for more classes.

## Correct architecture: owner plus composed services

```python
class DocumentSession:
    def __init__(self, doc_id):
        self.doc_id = doc_id
        self.blocks = []
        self.renderer = DocumentRenderer(self)
        self.builder = DocumentBuilder(self)

    @classmethod
    def open(cls, doc_id, *, start_marker=None, tab_id=None):
        ...

    def save(self):
        ...

    def verify(self):
        ...


class DocumentBuilder:
    def __init__(self, session):
        self._session = session
        self._lists = ListWriter()

    def add_heading(self, text, level=1):
        ...
        self._session.blocks.append({"type": "heading", "text": text, "level": level})
        return self._session

    def add_bullet_list(self, items):
        normalized = self._lists.normalize_items(items, ordered=False)
        self._session.blocks.append({"type": "bullet_list", "items": normalized})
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


class ListWriter:
    def normalize_items(self, items, *, ordered):
        ...

    def structure_insert(self, block, index):
        ...

    def compile_styles(self, block, ranges):
        ...


class TableWriter:
    def structure_insert(self, block, index):
        ...

    def compile_fill(self, block, *, tab_id, usable_width_pt):
        ...


class DocumentVerifier:
    def __init__(self, session):
        self._session = session

    def run(self):
        ...
```

Usage:

```python
session = DocumentSession.open(doc_id)
session.builder.add_heading("1. Review", level=1)
session.builder.add_paragraph("Body", alignment="JUSTIFIED")
session.builder.add_bullet_list(["First", "Second"])
session.save()
session.verify()
```

### Responsibility table

| Class | Owns | Holds session? | Changes when |
| --- | --- | --- | --- |
| `DocumentSession` | Identity, block store, lifecycle, save orchestration | — | Connection or save protocol changes |
| `DocumentBuilder` | Argument validation and block assembly | Yes, to append blocks | A block type or validation rule changes |
| `DocumentRenderer` | Translation from blocks to API requests | Yes, for stable config | The API request schema changes |
| `ParagraphWriter` | Heading and paragraph request compilation | No | Paragraph or heading shape changes |
| `ListWriter` | Bullet and numbered list compilation | No | List shape changes |
| `TableWriter` | Table and glossary request compilation | No | Table shape changes |
| `DocumentVerifier` | Read-back integrity checks | Yes, read-only | A check or check key changes |

### Why this shape works

- **One change driver per class.** API schema changes touch the renderer and writers;
  validation changes touch the builder; connection changes touch the session; check
  changes touch the verifier.
- **The owner is the only public object.** Callers use `session.builder` and `session.save`.
  They never call `session.renderer`, so the request-compilation layout can change freely.
- **The builder owns authoring, not the session.** This removes the god-class problem
  without creating a parallel hierarchy.
- **Writers are stateless.** They turn one block into requests and hold nothing, so a call
  cannot inherit state from a previous call.
- **No reach-through.** The builder has its own `ListWriter` for normalization instead of
  borrowing `session.renderer.lists`. Authoring no longer depends on rendering internals.
- **The graph is acyclic.** Session holds builder and renderer; renderer holds writers;
  writers hold nothing.

## State freshness: why changing data is not stored on collaborators

The writer talks to an API where every insertion shifts the indices of later elements. A
renderer that cached a cursor between calls would style the wrong paragraphs on the second
call. The design therefore passes the read-back elements and marker position as method
arguments:

```python
def save(self):
    elements, marker = self._read()
    self._run_update(self.renderer.compile_delete(elements, marker))

    elements, marker = self._read()
    self._run_update(self.renderer.compile_insert(marker["index"]))

    elements, marker = self._read()
    style_requests, table_fill = self.renderer.compile_formatting(elements, marker)
    ...
```

This is the same principle as class ownership: the object that owns the state derives it
from the live source, and everything that changes between calls stays local to the call.

## Outcome

The final layout is `reading_docs`, `building_docs`, `writing_docs`, `rendering_docs`,
`verification_docs`, and `writer_common`. The public usage is one session, builder calls
for content, `save()` for writing, and `verify()` for checks. The offline suite passed
49/49, and a live run wrote successfully with all 13 read-back checks true while the front
matter stayed intact.

The useful lesson is not "split everything". It is that each class has one job, each
collaborator holds only the state it needs, and the public surface hides the internal
graph.
