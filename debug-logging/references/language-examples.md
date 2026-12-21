# Language Examples

Each section starts with how to detect what the project already does, then shows the write shape, then the fallback when nothing exists. Copy the project's shape over the example's - these are illustrations of the mechanism, not house rules.

Contents

- [Python](#python)
- [JavaScript and TypeScript](#javascript-and-typescript)
- [Java](#java)
- [C](#c)
- [C++](#c)
- [Go](#go)
- [Rust](#rust)
- [When there is no logging capability](#when-there-is-no-logging-capability)

## Python

**Detect:** `import logging`, `logging.getLogger`, `basicConfig`, `dictConfig`, `loguru`, `structlog`. The effective level lives in `logging.getLogger().level`, a logging config file, or an environment variable read at startup.

**Write:**

```python
logger.debug("mqtt publish failed topic=%s attempt=%d/%d code=%s",
             topic, attempt, max_attempts, err.code)
```

- Parameterized `%s` arguments, not f-strings. An f-string formats even when debug is filtered off, and formats secrets before any handler can redact them.
- `logger = logging.getLogger(__name__)` once at module scope. Per-call loggers repeat the lookup and break level configuration by name.

**No logging present:** report, then propose `logging` with `basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))`. `logging.disable(logging.DEBUG)` is the release switch. A second option is `loguru` only if the project already depends on it.

## JavaScript and TypeScript

**Detect:** `pino`, `winston`, `bunyan`, `roarr`, or bare `console`. Check how the level is configured - `pino({ level: process.env.LOG_LEVEL })`, a logger module, or a framework config.

**Write (pino, structured):**

```js
logger.debug({ topic, attempt, maxAttempts, code }, "mqtt publish failed");
```

The object carries fields; the string carries the event name. Field names must match neighbors so queries keep working. Never interpolate the fields into the string when the logger accepts an object.

**Write (winston, prose-shaped):**

```js
logger.debug(`mqtt publish failed topic=${topic} attempt=${attempt}/${maxAttempts} code=${code}`);
```

Only use this shape when surrounding winston calls are already written this way.

**Gotcha:** `console.debug` exists but is not filtered in Node or the browser by default, and bundlers only strip it with an explicit plugin. Treat `console` as a single-level mechanism, not as a level scheme.

**No logging present:** report, then propose a small module that owns one pino instance, or `console` wrapped by a level check if the project must stay dependency-free.

## Java

**Detect:** `org.slf4j.Logger`, `java.util.logging.Logger`, `log4j2`, `logback-spring.xml`, `application.properties`. SLF4J with Logback is the common pairing.

**Write:**

```java
private static final Logger log = LoggerFactory.getLogger(InventoryService.class);

log.debug("publish failed topic={} attempt={}/{} code={}", topic, attempt, maxAttempts, code);
```

- SLF4J `{}` placeholders only. String concatenation with `+` evaluates always and defeats lazy formatting.
- Guard expensive arguments: `if (log.isDebugEnabled()) { log.debug("payload={}", serialize(payload)); }`. Cheap arguments never need the guard.
- JUL equivalent is `Level.FINE`, not `DEBUG`, and the level is raised in `logging.properties`.

**No logging present:** report, then propose SLF4J plus the project's existing binding if there is one, or JUL when no dependency may be added.

## C

**Detect:** a project logging macro (`LOG_DEBUG`, `LOGD`, `ESP_LOGD`), a log level enum, and a compile-time define (`DEBUG`, `LOG_LEVEL_DEBUG`, `NDEBUG`). Embedded projects frequently have all three.

**Write:**

```c
#if LOG_LEVEL >= LOG_LEVEL_DEBUG
    LOG_DEBUG("mqtt publish failed topic=%s attempt=%u/%u code=%d",
              topic, attempt, max_attempts, code);
#endif
```

Or the project's own gated macro when one exists - the guard belongs inside the macro, not at every call site.

- `%s` with a possibly-NULL pointer is undefined behavior. Guard or pass a literal.
- Never log from an interrupt context unless the logging call is documented ISR-safe, and never format floats or large strings there.
- `printf` in an embedded target usually pulls in a formatting heap and a blocking UART write. Use the project's macro, or propose one.

**No logging present:** report, then propose a header-only macro with a level enum, a compile-time maximum level, and a `printf`-style backend behind the level check. Get approval before adding it.

## C++

**Detect:** `spdlog`, `glog`, `boost::log`, `std::clog`, or a project macro. For spdlog, the compile-time ceiling is `SPDLOG_ACTIVE_LEVEL`, and the runtime level is `set_level`.

**Write:**

```cpp
spdlog::debug("publish failed topic={} attempt={}/{} code={}",
              topic, attempt, max_attempts, code);
```

- fmt-style `{}` placeholders. Never mix `{}` with `%s`.
- Guard construction of expensive arguments with `spdlog::should_log(spdlog::level::debug)` or the compile-time macro, especially in a realtime or callback path.

**No logging present:** report, then propose `spdlog` only if the project already uses a package manager for it, otherwise a small macro-based header consistent with the C option.

## Go

**Detect:** `log/slog` (1.21+), `log`, `zap`, `zerolog`, `logrus`. A `*slog.LevelVar` usually means the level is adjustable at runtime.

**Write:**

```go
slog.Debug("publish failed",
    "topic", topic,
    "attempt", attempt,
    "max_attempts", maxAttempts,
    "code", code,
)
```

- Key and value pairs, event name first. Keep the key names identical to neighboring calls.
- `log.Printf` is a single-level mechanism. If the project uses it, every diagnostic is always on; report that cost instead of adding a level that does not exist.

**No logging present:** report, then propose `log/slog` with `slog.HandlerOptions{Level: levelVar}` and the level set from the environment.

## Rust

**Detect:** `log` macros, `tracing`, `env_logger`, `RUST_LOG`, or a compile-time `max_level_*` feature set by `release_max_level_info`.

**Write:**

```rust
tracing::debug!(topic = %topic, attempt, max_attempts, code, "publish failed");
```

or, with `log`:

```rust
log::debug!("publish failed topic={} attempt={}/{} code={}", topic, attempt, max_attempts, code);
```

- Structured fields in `tracing` are queryable; do not fold them into the format string when the project uses `tracing`.
- `debug!` arguments are not evaluated when the level is off, so guarding is rarely needed. Check that the release build does not compile debug level out if the user expects it to be toggleable at runtime.

**No logging present:** report, then propose `tracing` when async or spans matter, otherwise `log` plus `env_logger`.

## When there is no logging capability

Stop before editing. Produce a short proposal with:

1. What is missing: no logger, no levels, or a single level with no release switch.
2. The smallest option for this environment:
   - hosted application - the language's standard logging facility, level from an environment variable;
   - embedded or realtime - a compile-time-gated macro with a level enum and the smallest available sink;
   - library - no logger of its own; accept a logger or a callback from the caller, because a library that writes to stdout steals the application's output.
3. What changes in the build and configuration files as a result.
4. What it costs: binary size, allocation, blocking writes.

Implement only after the user approves the option. Until then, no logging code is written.
