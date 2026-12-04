# Conditions, Typed Values, and Configuration Choices

Read this reference when implementing action selection, comparing launch arguments, preserving parameter types, or refactoring ambiguous flag combinations.

## PythonExpression

`PythonExpression` concatenates its fragments, resolves all substitutions, evaluates the resulting text with Python `eval` and the math namespace, then converts the result back to a string.

Quote substituted string values so the resulting expression is valid Python:

```python
PythonExpression(["'", mode, "' == 'mapping'"])
PythonExpression(["'", enabled, "'.lower() == 'true' and ", retry_count, " > 0"])
```

Use the expression in a launch condition rather than an ordinary Python branch:

```python
mapping_node = Node(
    package="example_perception",
    executable="mapping_node",
    name="mapping",
    condition=IfCondition(
        PythonExpression(["'", mode, "' == 'mapping'"])
    ),
    output="screen",
)
ld.add_action(mapping_node)
```

Keep expressions small and side-effect free. They are selectors, not a general configuration language. `IfCondition` accepts the expression's returned `True` or `False` text, but a non-string node parameter still needs explicit conversion.

## Preserve ROS parameter types

Launch arguments arrive as strings. A parameter expecting a boolean, number, or list needs explicit type conversion so it does not reach the node with a different ROS type.

For the verified Humble API, `ParameterValue` accepts these `value_type` forms:

- `bool`, `int`, `float`, `str`
- `List[bool]`, `List[int]`, `List[float]`, `List[str]` from `typing`
- `None`, which applies YAML-style inference and then requires a supported result

Wrap parameters whose value is computed at launch time, or whose raw text could coerce to the wrong parameter type:

```python
parameters=[
    params_file,
    {
        "use_sim_time": use_sim_time,
        "publish_tf": ParameterValue(
            PythonExpression(["'", owns_tf, "'.lower() not in ('true', '1')"]),
            value_type=bool,
        ),
        "retry_count": ParameterValue(retry_count, value_type=int),
        "gain": ParameterValue(gain, value_type=float),
        "frame_id": frame_id,
    },
]
```

Pass-through launch arguments stay raw. `use_sim_time` above resolves through YAML-style inference: `true`/`True` become bool, while `1` becomes int and mismatches a bool-declared parameter. Wrap a pass-through value with `ParameterValue` only when that edge case must be covered. Plain Python literals already have a type and do not need wrapping. `ParameterValue` belongs in node parameter dictionaries, not in executable argument lists. A `PythonExpression` used for a non-string parameter always needs `ParameterValue` because the expression itself returns text.

## Model configuration choices without ambiguity

Prefer one enumerated `mode` argument when sensor, localization, or mapping choices are mutually exclusive. Independent booleans are appropriate only when the corresponding subsystems are genuinely independent and every combination has defined ownership.

For each mode or flag combination, define:

- which nodes and includes are active;
- which parameter profile each receives;
- which topics, services, and transforms each owns;
- which external processes must already be running;
- which combinations are invalid and why.

`DeclareLaunchArgument(..., choices=[...])` validates one argument. `IfCondition` selects actions; it does not reject an invalid combination.

Prefer redesigning mutually exclusive flags into a mode. If a cross-argument constraint remains, enforce it before starting processes with a small package-owned `Action` that raises a descriptive exception. Humble does not provide `launch.actions.RaiseError`; logging an error and continuing, or shutting down with an apparently successful status, is not equivalent to validation.

## Includes and scoped groups

Pass each include only the arguments its subsystem needs:

```python
perception_include = IncludeLaunchDescription(
    PathJoinSubstitution([
        FindPackageShare("example_bringup"),
        "launch",
        "perception.launch.py",
    ]),
    launch_arguments={
        "use_sim_time": use_sim_time,
        "mode": mode,
        "params_file": params_file,
    }.items(),
)
ld.add_action(perception_include)
```

Use `GroupAction` to keep related actions and environment changes together. In Humble, `GroupAction(scoped=True, forwarding=True)` is the default: nested launch-configuration and environment changes are contained while existing values remain visible.

Use `ParameterFile`, `RewrittenYaml`, or equivalent package utilities only when installed substitution support is actually needed. Do not create temporary parameter files through hidden Python callbacks when a supported declarative mechanism can represent the transformation.

## Condition review

Check that:

- conditions are attached to launch actions, not implemented as eager Python branches;
- string substitutions inside `PythonExpression` are quoted correctly;
- boolean arguments accept only the documented values;
- each valid mode enables exactly the intended actions;
- invalid combinations fail explicitly rather than merely disabling every action;
- launch-argument-backed parameters that are computed or type-ambiguous carry an explicit `ParameterValue` type, while pass-through values stay raw.
