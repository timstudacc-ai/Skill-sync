# C Coding Guidelines

## 1. Priority Rule: Match Surrounding Code

When patching or extending existing code, always match the style of the surrounding file, even when it conflicts with rules in this document.

```c
/* Surrounding file uses if (!ptr) */

/* Correct: matches surrounding file */
if (!ptr) {
    return ERR_INVALID_PARAM;
}

/* Wrong: introduces inconsistent style into an existing file */
if (ptr == NULL) {
    return ERR_INVALID_PARAM;
}
```

## 2. Formatting

Code formatting and indentation are handled automatically by `.clang-format`. Run `clang-format` before committing.

Copy `.clang-format` directly from the company repository without modifying or regenerating it.

For complex initializers or lookup tables where auto-formatting hurts readability, wrap the block with `/* clang-format off */` and `/* clang-format on */`.

```c
/* Correct */
/* clang-format off */
static const uint8_t lut[4] = {
    0x01U, 0x02U,
    0x04U, 0x08U,
};
/* clang-format on */

/* Wrong: manually fighting clang-format or editing .clang-format rules */
static const uint8_t lut[4] = { 0x01U, 0x02U, 0x04U, 0x08U };
```

## 3. File Headers and Includes

### File Header

Every `.c` and `.h` file must begin with the company copyright notice and a Doxygen `@file` comment block describing the file's purpose.

```c
/* Correct */
/** @copyright (C) 2026 Alnicko Lab OU. All rights reserved. */

/**
 * @file sensor_driver.c
 * Driver for reading temperature and pressure sensors over I2C.
 */

/* Wrong: missing copyright notice and Doxygen @file tag */
/* sensor_driver.c - sensor stuff */
```

### Header Includes

Use angle brackets (`< >`) for C Standard Library and system headers.

Use double quotes (`" "`) for project and custom headers.

Include system headers before project headers.

```c
/* Correct */
#include <stdbool.h>
#include <stdint.h>

#include "my_library.h"
#include "sensor.h"

/* Wrong: mixed order and wrong bracket types */
#include "my_library.h"
#include <stdint.h>
#include "stdbool.h"
#include <sensor.h>
```

## 4. Comments and Documentation

Use `/* ... */` for all regular comments (single-line and multi-line). Do not use `//`.

Reserve `/** ... */` strictly for Doxygen documentation (files, functions with `@param`/`@return`, structs, enums, and macros).

Use inline comments sparingly to explain why something is done, not what the code does.

```c
/* Correct */
/* Delay 5 ms to allow the ADC reference voltage to stabilize */
delay_ms(ADC_STABILIZE_MS);

/**
 * @brief Calculates the sum of two integers.
 * @param val_a First operand.
 * @param val_b Second operand.
 * @return Sum of val_a and val_b.
 */
int32_t add_values(int32_t val_a, int32_t val_b);

/* Wrong */
// Call delay_ms with 5 ms (uses // and states "what", not "why")
delay_ms(ADC_STABILIZE_MS);

/**
 * Wrong: double-asterisk used for a non-Doxygen comment
 */
```

## 5. Naming Conventions

Use `snake_case` for all functions, variables, and filenames. Never use `camelCase` or `PascalCase`.

Use `UPPER_SNAKE_CASE` for macros and enum values.

Structs and Enums:

- Named struct without typedef: no `_t` suffix.
- Anonymous typedef struct: must end with `_t`.
- Named typedef struct: no `_t` on the struct tag, must have `_t` on the typedef name.

```c
/* Correct */
void read_sensor_data(void);

struct raw_frame {
    uint8_t header;
    uint8_t payload;
};

typedef struct point {
    int32_t val_a;
    int32_t val_b;
} point_t;

typedef enum {
    SENSOR_STATE_IDLE = 0,
    SENSOR_STATE_ACTIVE,
} sensor_state_t;

/* Wrong */
void readSensorData(void); /* camelCase */

struct raw_frame_t {       /* _t not allowed without typedef */
    uint8_t header;
};

typedef struct {
    int32_t val_a;
} point;                   /* missing _t on typedef */

typedef enum {
    sensor_state_idle = 0, /* enum values must be UPPER_SNAKE_CASE */
} sensor_state_t;
```

## 6. Variables and Scope

### Global Variables

Avoid global variables. The only standard exception is RTOS primitives (semaphores, event groups, mutexes, queues).

Prefer the object pattern (pass a pointer to a local state struct).

Singleton pattern (static file-scope state): Use only for genuinely global state (e.g., single onboard peripheral). Stop and ask the user before introducing a singleton.

Never initialize global or static variables at declaration. Use an explicit init function instead.

```c
/* Correct: object pattern */
void update_counter(my_state_t *state) {
    if (state == NULL) {
        return;
    }
    state->counter += 1U;
}

/* Correct: uninitialized static with explicit init function */
static my_singleton_t my_singleton;

void my_singleton_init(void) {
    if (my_singleton.state != SINGLETON_INIT) {
        memset(&my_singleton, 0, sizeof(my_singleton));
        my_singleton.state = SINGLETON_INIT;
    }
}

/* Wrong: mutable global variable initialized at declaration */
uint32_t g_counter = 0U;

void update_counter(void) {
    g_counter += 1U;
}
```

### Local Variables

Declare at the top of the block before the first executable statement, ordered by:

1. Custom structs, enums, and their pointers
2. Integer types, wider unsigned types first (`uint32_t`, `int32_t`, `uint16_t`, `int16_t`, `char`)
3. Floating-point types (`double`, `float`)

Always initialize local variables on declaration.

Keep variable scope minimal. Declaring at the top of an `if` block is allowed.

```c
/* Correct */
void process_sample(void) {
    my_struct_t sample = { 0 };
    uint32_t raw_u32 = 0U;
    int32_t scaled_i32 = 0;
    uint16_t flags_u16 = 0U;
    double avg_dbl = 0.0;
    float gain_flt = 1.0f;

    raw_u32 = read_adc();
    if (raw_u32 > 0U) {
        int32_t temp_val = 0;
        temp_val = (int32_t)raw_u32;
        scaled_i32 = temp_val;
    }
    /* ... */
}

/* Wrong: uninitialized, wrong order, declared after executable statement */
void process_sample(void) {
    float gain_flt;
    uint32_t raw_u32 = read_adc();
    int32_t scaled_i32;
    if (raw_u32 > 0U) {
        scaled_i32 = (int32_t)raw_u32;
        int32_t temp_val = 0; /* Declared after executable statement */
    }
}
```

Avoid function calls in multi-variable declarations:

```c
/* Correct */
int32_t var_value = 0;
int32_t result = 0;
result = sum(1, 2);

/* Wrong */
int32_t var_value = 0, result = sum(1, 2);
```

Use fixed-width types (`<stdint.h>`), `size_t` for lengths, and `bool` (`<stdbool.h>`) for flags:

```c
/* Correct */
uint32_t timeout_ms = 100U;
size_t buffer_len = 64U;
bool is_ready = true;

/* Wrong */
int timeout_ms = 100;     /* platform-dependent width */
uint8_t buffer_len = 64U; /* use size_t for lengths */
uint8_t is_ready = 1U;    /* use bool with true/false */
```

Declare descriptive loop counters inside the `for` header:

```c
/* Correct */
for (size_t row = 0U; row < MAX_ROWS; row++) {
    for (size_t col = 0U; col < MAX_COLS; col++) {
        /* ... */
    }
}

/* Wrong: non-descriptive name declared outside the loop */
int i = 0;
for (i = 0; i < MAX_ROWS; i++) {
    /* ... */
}
```

## 7. const Hygiene

Mark pointer parameters `const` whenever the function does not modify the pointed-to data.

Use `const` on pointer variables themselves (`void *const`) when reassignment is not intended.

Using `const` on scalar value parameters (`const size_t length`) is advised when the parameter should not be modified.

```c
/* Correct */
err_code_t calc_crc(const uint8_t *const data, const size_t length) {
    /* data cannot be modified or reassigned; length cannot be modified */
    return ERR_SUCCESS;
}

/* Wrong: read-only buffer passed as mutable pointer */
err_code_t calc_crc(uint8_t *data, size_t length) {
    return ERR_SUCCESS;
}
```

## 8. Functions

Place public declarations in `.h` files and `static` helper declarations at the top of `.c` files.

Zero-parameter functions must use `(void)`, never `()`.

Annotate functions returning error/status codes with `__attribute__((warn_unused_result))`.

```c
/* Correct */
static err_code_t helper_init(void) __attribute__((warn_unused_result));

static err_code_t helper_init(void) {
    return ERR_SUCCESS;
}

/* Wrong: empty parentheses, missing prototype, missing warn_unused_result */
static err_code_t helper_init() {
    return ERR_SUCCESS;
}
```

## 9. Structs and Initializers

Declare each struct member on its own line.

Use C99 designated initializers when initializing structs on declaration.

```c
/* Correct */
typedef struct {
    int32_t val_a;
    int32_t val_b;
} point_t;

point_t point = {
    .val_a = 4,
    .val_b = 5,
};

/* Wrong: multiple members on one line and positional initializer */
typedef struct {
    int32_t val_a, val_b;
} point_t;

point_t point = { 4, 5 };
```

## 10. Control Flow

### Conditional Statements

Booleans: Never compare against `true`/`false` or `1`/`0`.

Non-boolean integers: Use explicit comparisons against `0` or `1`.

Pointers: Always compare explicitly against `NULL`, and check before dereferencing.

Braces: Always use `{}` even for single-line blocks.

```c
/* Correct */
if (is_ready()) {
    start_transfer();
}

if (sent_bytes == 0) {
    return ERR_IO;
}

if (ptr == NULL) {
    return ERR_INVALID_PARAM;
}
*ptr = 10;

/* Wrong */
if (is_ready() == true)
    start_transfer();

if (!sent_bytes) return ERR_IO;

if (!ptr) {
    return ERR_INVALID_PARAM;
}
```

### Loops

Prefer `for` loops over `while` loops that manually increment a counter.

Mandatory timeouts: Every polling or waiting loop must enforce a timeout and return an error if it expires.

```c
/* Correct */
for (size_t idx = 0U; idx < MAX_ITEMS; idx++) {
    process_item(idx);
}

uint32_t elapsed_ms = 0U;
while (!hw_is_ready()) {
    if (elapsed_ms >= HW_TIMEOUT_MS) {
        return ERR_TIMEOUT;
    }
    delay_ms(1U);
    elapsed_ms += 1U;
}

/* Wrong: manual counter in while loop, and unbounded wait loop */
size_t idx = 0U;
while (idx < MAX_ITEMS) {
    process_item(idx);
    idx++;
}

while (!hw_is_ready()) {
    /* Hangs forever if hardware fails */
}
```

### Ternary Operator

Use `?:` only for assignments, function arguments, or switch expressions—never to dispatch `void` function calls.

```c
/* Correct */
int32_t limit = is_high_power ? POWER_HIGH : POWER_LOW;

if (is_high_power) {
    enable_boost();
} else {
    disable_boost();
}

/* Wrong */
is_high_power ? enable_boost() : disable_boost();
```

### switch Statements

Always include a `default` branch with `assert(0);`. Never use `default` for valid business cases.

Wrap any `case` that declares local variables in `{}`.

```c
/* Correct */
switch (mode) {
case MODE_ACTIVE: {
    int32_t gain = 5;
    apply_gain(gain);
    break;
}
default:
    assert(0);
    break;
}

/* Wrong: missing default, unbraced local variable in case */
switch (mode) {
case MODE_ACTIVE:
    int32_t gain = 5;
    apply_gain(gain);
    break;
}
```

## 11. Macros and Preprocessor

No magic numbers: Replace numeric literals with descriptive `UPPER_SNAKE_CASE` macros or enum constants.

Prefer `static inline` over function-like macros (keep inline helpers free of loops, static vars, recursion, switch, or `goto`).

No executable statements in macros and parenthesize all parameters and the full expression when a macro is unavoidable.

Use `#if defined()` / `#if !defined()` instead of `#ifdef` / `#ifndef`, and document `#else` / `#endif`.

```c
/* Correct */
#define MAX_RETRY_COUNT 3U
#define SUM(val_a, val_b) ((val_a) + (val_b))

static inline int32_t min_i32(int32_t val_a, int32_t val_b) {
    return (val_a < val_b) ? val_a : val_b;
}

#if defined(FEATURE_DMA)
/* DMA path */
#else /* defined(FEATURE_DMA) */
/* Polling path */
#endif /* !defined(FEATURE_DMA) */

/* Wrong */
if (retries > 3) { /* Magic number */ }

#define SUM(val_a, val_b) val_a + val_b /* Missing parentheses */

#define LOG_TWICE(x) { log_a(x); log_b(x); } /* Evaluates x twice */

#ifdef FEATURE_DMA
/* DMA path */
#else
/* Polling path */
#endif /* Undocumented #else and #endif */
```

## 12. Memory and Buffer Safety

Dynamic memory allocation: Avoid `malloc`/`calloc`/`realloc`/`free` in embedded code. If unavoidable, get explicit user approval first.

Bounds checking: Always verify buffer capacity before writing; return an error if the destination is too small.

```c
/* Correct */
err_code_t copy_payload(uint8_t *dst, size_t dst_size, const uint8_t *src, size_t src_len) {
    if ((dst == NULL) || (src == NULL)) {
        return ERR_INVALID_PARAM;
    }
    if (src_len > dst_size) {
        return ERR_BUFFER_TOO_SMALL;
    }
    memcpy(dst, src, src_len);
    return ERR_SUCCESS;
}

/* Wrong: unapproved heap allocation and unchecked buffer write */
uint8_t *buf = (uint8_t *)malloc(src_len);
memcpy(dst, src, src_len);
```

## 13. Error Handling

Always check return values from function calls.

Use typed error enums instead of raw `-1`.

Use `goto cleanup;` when releasing resources on error.

Sanity checks: Validate physically or logically impossible runtime inputs.

```c
/* Correct */
typedef enum {
    ERR_SUCCESS = 0,
    ERR_INVALID_PARAM = -1,
    ERR_OUT_OF_MEMORY = -2,
    ERR_TIMEOUT = -3,
    ERR_BUFFER_TOO_SMALL = -4,
    ERR_SENSOR_FAULT = -5,
} err_code_t;

err_code_t read_pressure(float *out_pressure) {
    err_code_t retval = ERR_SUCCESS;
    float pressure = 0.0f;

    if (out_pressure == NULL) {
        return ERR_INVALID_PARAM;
    }

    retval = lock_bus();
    if (retval != ERR_SUCCESS) {
        return retval;
    }

    retval = sensor_get_raw(&pressure);
    if (retval != ERR_SUCCESS) {
        goto cleanup;
    }

    if (pressure < 0.0f) {
        retval = ERR_SENSOR_FAULT; /* Sanity check: negative pressure is impossible */
        goto cleanup;
    }

    *out_pressure = pressure;

cleanup:
    unlock_bus();
    return retval;
}

/* Wrong: raw -1 return, ignored error, unreachable goto */
int read_pressure(float *out_pressure) {
    if (out_pressure == NULL) {
        return -1;
        goto cleanup; /* Unreachable */
    }
    lock_bus(); /* Ignored return value */
    sensor_get_raw(out_pressure);
cleanup:
    unlock_bus();
    return 0;
}
```

## 14. Assertions

When to use `assert()`: Internal invariants impossible in bug-free code (internal `NULL` pointers, unexpected RTOS API failures).

Assert handler behavior: Debug builds halt in `while (1)`. Release builds enter a Fail-Safe state, log post-mortem diagnostics, and reset.

Prohibited uses: Never place side effects inside `assert(...)`, and never use `assert()` for recoverable runtime errors, boot chains, or external Flash/EEPROM data.

Compile-time checks: Use `static_assert()` for struct sizes, memory layouts, and array-to-enum synchronization.

```c
/* Correct */
static_assert(sizeof(packet_hdr_t) == 8U, "packet_hdr_t must be 8 bytes");

static void internal_process(const ctx_t *ctx) {
    assert(ctx != NULL); /* Internal invariant */
    /* ... */
}

err_code_t load_config_from_flash(config_t *cfg) {
    if (crc_is_valid(cfg) == false) {
        return ERR_CORRUPT_DATA; /* Runtime error, not assert */
    }
    return ERR_SUCCESS;
}

/* Wrong: side effect inside assert, and assert on external Flash data */
assert(hw_init() == ERR_SUCCESS); /* Stripped out in Release builds! */

void load_config_from_flash(config_t *cfg) {
    assert(crc_is_valid(cfg)); /* Flash corruption is a runtime error */
}
```
