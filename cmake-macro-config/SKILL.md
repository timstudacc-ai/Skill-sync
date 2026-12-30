---
name: cmake-macro-config
description: >-
  Configures compile-time C/C++ macros through CMake cache variables supplied by
  configure presets: PRJ_STRING_MACROS and PRJ_VALUE_MACROS inventories in the
  root CMakeLists.txt, a git-ignored CMakePresets.json holding real values, and a
  tracked CMakePresets_example.json holding placeholder values. Use this skill
  whenever the user wants to create, add, change, or document compile-time macro
  configuration in a CMake project; set up CMakePresets.json and an example
  template; make build values configurable per developer or machine; or keep
  Wi-Fi credentials, broker addresses, and other local values out of version
  control. Trigger even when the user only says "configure project macros", "add
  a build macro", "put these defines in CMake", or "make this value a CMake
  cache variable".
---

# CMake Macro Configuration

Store compile-time macros as CMake cache variables, with one local preset file holding real values and one tracked example template holding placeholders.

## The model

Four files, each with one job:

| File | Tracked? | Job |
| --- | --- | --- |
| `CMakeLists.txt` (root) | yes | Declares macro names and turns cache values into compiler `-D` flags |
| `CMakePresets.json` | no (git-ignored) | Holds real values for the current developer or machine |
| `CMakePresets_example.json` | yes | Same preset structure, every macro value replaced by a `<MACRO_NAME>` placeholder |
| `.gitignore` | yes | Keeps `CMakePresets.json` out of version control |

Why this split:

- Values that differ per developer, board, or machine cannot live in a tracked header or tracked build file without either dirtying the working tree or committing secrets.
- Values in a tracked header are invisible to CMake, so changing them does not trigger a reconfigure and editors cannot resolve them from `compile_commands.json`.
- The example template lets a fresh clone fail at configure time with a message naming the file to copy and fill in, instead of failing later in C code with an undefined identifier.
- A git-ignored local preset keeps credentials and machine addresses out of the repository.

## When the pattern fits

Use it for values that are compile-time constants but vary by build, board, environment, or developer: buffer sizes, timeouts, topic names, JSON key names, Wi-Fi SSID and password, broker address and port, feature switches.

Do not use it for values fixed for all builds (put them in source) or values that must change at runtime (read them from flash, EEPROM, or runtime config).

## Workflow

### 1. Inventory the macros

Collect every macro the project needs at compile time and classify each by how C code uses it:

| Kind | Test | CMake list | Emitted as |
| --- | --- | --- | --- |
| String | Used where a string literal is required (`strcmp`, format string, char array) | `PRJ_STRING_MACROS` | `-DNAME=\"value\"` |
| Value | Numeric with optional suffix (`8U`, `5000`), enum or token (`STDIN`, `1`, `true`) | `PRJ_VALUE_MACROS` | `-DNAME=value` |

Pick a primary name for each macro; if the same name is needed in several places it is still one cache variable. If two definitions of the same name require different values, stop and ask which one wins; silently picking one changes build behavior.

### 2. Declare inventories in root `CMakeLists.txt`

Add the inventories and loops next to the existing `target_compile_definitions` block. Replace the example names with the real inventory.

```cmake
set(PRJ_STRING_MACROS
    TOPIC_NAME
    PRV_SSID
)

set(PRJ_VALUE_MACROS
    APP_MSG_COUNT
    SENSOR_POLL_PERIOD_S
)

foreach(_macro IN LISTS PRJ_VALUE_MACROS)
    if(NOT DEFINED ${_macro})
        message(FATAL_ERROR "CMake cache variable ${_macro} is not set. Copy CMakePresets_example.json to CMakePresets.json and fill in the values.")
    endif()
    if("${${_macro}}" MATCHES "^<.*>$")
        message(FATAL_ERROR "CMake cache variable ${_macro} still contains the placeholder ${${_macro}}.")
    endif()
    target_compile_definitions(${CMAKE_PROJECT_NAME} PRIVATE "${_macro}=${${_macro}}")
endforeach()

foreach(_macro IN LISTS PRJ_STRING_MACROS)
    if(NOT DEFINED ${_macro})
        message(FATAL_ERROR "CMake cache variable ${_macro} is not set. Copy CMakePresets_example.json to CMakePresets.json and fill in the values.")
    endif()
    if("${${_macro}}" MATCHES "^<.*>$")
        message(FATAL_ERROR "CMake cache variable ${_macro} still contains the placeholder ${${_macro}}.")
    endif()
    target_compile_definitions(${CMAKE_PROJECT_NAME} PRIVATE "${_macro}=\"${${_macro}}\"")
endforeach()
```

Why two loops and fail-fast checks:

- One list cannot quote uniformly. Quoting a numeric macro turns it into a string literal where C expects an integer; not quoting a string macro turns the value into an identifier instead of text.
- `NOT DEFINED` catches a fresh clone that has no `CMakePresets.json`. The placeholder check catches a copied template that was not edited. Both fail at configure time, before compilation, with the offending macro named.
- Keep existing configuration-dependent definitions (`$<$<CONFIG:Debug>:DEBUG>`, `$<$<CONFIG:TEST>:USE_TESTS>`, and similar) unchanged. They express build configuration, not project values.

Rules for the edit:

- Modify the root `CMakeLists.txt` (or another user-owned CMake file). In STM32CubeMX projects, `cmake/stm32cubemx/CMakeLists.txt` is overwritten on `.ioc` regeneration and `cmake/gcc-arm-none-eabi.cmake` belongs to the toolchain; user configuration does not belong there.
- Target name is `${CMAKE_PROJECT_NAME}`; match the target used by surrounding commands.
- If a preset uses a non-standard build type such as `TEST`, CMake does not know it by default and uses empty flags. Define its flags with a cache variable such as `CMAKE_C_FLAGS_TEST` (for example `-O0 -g3`) and keep it in the preset file.
- Never define a bare `TEST` macro in STM32U5 projects: `stm32u585xx.h` declares a field named `TEST`, and the macro rewrites it. Use `USE_TESTS` instead.

### 3. Create local `CMakePresets.json`

Put shared settings and every macro in the `cacheVariables` of a hidden `default` configure preset. Visible presets inherit it and add only their `CMAKE_BUILD_TYPE`.

```json
{
    "version": 3,
    "configurePresets": [
        {
            "name": "default",
            "hidden": true,
            "generator": "Ninja",
            "binaryDir": "${sourceDir}/build/${presetName}",
            "toolchainFile": "${sourceDir}/cmake/gcc-arm-none-eabi.cmake",
            "cacheVariables": {
                "TOPIC_NAME": "RESPONSE/",
                "APP_MSG_COUNT": "8U"
            }
        },
        {
            "name": "Debug",
            "inherits": "default",
            "cacheVariables": { "CMAKE_BUILD_TYPE": "Debug" }
        },
        {
            "name": "Release",
            "inherits": "default",
            "cacheVariables": { "CMAKE_BUILD_TYPE": "Release" }
        },
        {
            "name": "TEST",
            "inherits": "default",
            "cacheVariables": {
                "CMAKE_BUILD_TYPE": "TEST",
                "CMAKE_C_FLAGS_TEST": "-O0 -g3"
            }
        }
    ],
    "buildPresets": [
        { "name": "Debug", "configurePreset": "Debug" },
        { "name": "Release", "configurePreset": "Release" },
        { "name": "TEST", "configurePreset": "TEST" }
    ]
}
```

- Store string macro values raw in JSON (`"RESPONSE/"`, not `"\"RESPONSE/\""`). CMake adds the quotes and escaping when generating the compiler command line.
- Keep generator, `binaryDir`, `toolchainFile`, and existing flags as the project already uses them; do not invent different ones when adding macros to an existing project.
- Every JSON value is a string. `"8U"` stays a string because the `U` suffix is part of the C token.
- Avoid semicolons in string macro values: CMake treats `;` as a list separator.
- Editing `cacheVariables` requires re-running configure before building. When a macro is removed from the preset, its old value can stay cached in `build/<preset>/CMakeCache.txt`; delete that cache file (or the build directory) or configure with `--fresh` when the macro inventory changes.

### 4. Create tracked `CMakePresets_example.json`

Copy the local file and replace every macro value with `<MACRO_NAME>`, using the macro's own name in angle brackets. Keep everything else identical: preset names, inheritance, build types, generator, `binaryDir`, toolchain path. The example file must never contain real credentials or real machine addresses.

### 5. Ignore the local file

Add `CMakePresets.json` to `.gitignore` and leave `CMakePresets_example.json` tracked. When git is available, confirm with `git check-ignore -v CMakePresets.json`.

### 6. Validate

Run the bundled checker from the project root:

```bash
python3 <skill-dir>/scripts/validate_macro_config.py .
```

It parses `PRJ_STRING_MACROS` and `PRJ_VALUE_MACROS` from the root `CMakeLists.txt`, resolves preset inheritance, and reports:

- macros missing from any visible configure preset;
- macros listed in both inventories;
- local preset values that are empty or still match `<...>`;
- example preset macro keys that differ from the inventories or values that are not placeholders;
- `CMakePresets.json` missing from `.gitignore`.

Fix every error before finishing. Validate JSON syntax with `python3 -m json.tool CMakePresets.json > /dev/null` and the same for the example file. Do not run a build or compile unless the user asked for it; if you did not run configure, say that build-time verification is still pending.

### 7. Report

Summarize with a mapping table (macro name, kind, where it is used), the files changed, the copy-and-fill step a new developer must perform, and any remaining manual step. Flag any credentials present in tracked files; values already committed remain in git history and should be rotated.

## Adding or changing macros later

Add a macro to exactly three places: its inventory list in `CMakeLists.txt`, the `default` preset in `CMakePresets.json`, and the `default` preset in `CMakePresets_example.json` with a placeholder value. The validator catches a missed file. Change a value only in the local `CMakePresets.json` and re-run configure. A source `#define` with the same name overrides the compiler flag, so never keep both.
