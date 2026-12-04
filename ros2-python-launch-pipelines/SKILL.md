---
name: ros2-python-launch-pipelines
description: Design, implement, refactor, and validate maintainable ROS 2 Python launch pipelines with a thin root orchestrator, explicit subsystem includes, deferred substitutions, typed parameters, declarative conditions, and explicit startup/shutdown contracts. Use whenever a user creates or reorganizes .launch.py files, splits bringup into subsystem launch files, passes arguments through includes, fixes LaunchConfiguration/PythonExpression/ParameterValue behavior, removes OpaqueFunction callbacks, or packages launch resources, even if they only request launch cleanup or a better structure. Target ROS 2 Humble behavior unless the installed environment is verified otherwise.
---

# ROS 2 Python Launch Pipelines

Build a launch pipeline as a composition of explicit interfaces, not as Python control flow that happens to start nodes. A **launch pipeline** is the root launch file, its included subsystem files, their arguments, and the process/lifecycle contracts connecting them.

## Required architecture

Use one thin root **orchestrator**: the entry point that declares the public arguments and includes subsystem launch files. Give each subsystem its own file and make its required inputs explicit in the root's `launch_arguments`.

Apply these ownership rules:

- Declare every public argument unconditionally at the top level of the root file, with one default and a useful description.
- Retrieve each value with `LaunchConfiguration("name")` without repeating its default.
- Pass only the inputs each subsystem needs through `IncludeLaunchDescription(launch_arguments=...)`.
- In project-owned subsystem files, never call `DeclareLaunchArgument`. Retrieve the root-declared values with `LaunchConfiguration("name")` and pass them directly to conditions, node arguments, and parameter dictionaries. These files are included implementation units, not standalone entry points. The declaration-without-defaults variant below is the generic alternative — use it only when the project opts into include-boundary failure and child-side `--show-args` visibility.
- Leave third-party launch files under their own contracts. Override their defaults explicitly at the include boundary instead of copying and forking them.
- Keep node ownership inside the appropriate subsystem. The root should compose behavior, not accumulate node implementation details.
- Keep persistent defaults in the project's designated defaults mechanism when one exists. The root declarations expose them; they must not become a second source of truth.

This structure makes the public interface visible to `ros2 launch --show-args` and prevents a default buried in a child file from silently overriding the root configuration.

## Working procedure

1. Read the root launch file, every owned include, relevant third-party includes, package metadata, and resource-install rules.
2. Record the existing public arguments, defaults, valid combinations, node names, parameter files, remappings, generated resources, and critical processes. Preserve external behavior unless the user requests a migration.
3. Check the active ROS distribution and installed APIs before relying on a newer documentation example. Match documentation to that distribution.
4. Draw the subsystem boundaries and argument ownership before editing. Prefer the smallest refactor that makes the contracts explicit.
5. Replace dynamic callback-driven action construction with includes, conditions, substitutions, and event handlers.
6. Add or preserve lifecycle and failure behavior deliberately.
7. Verify package installation and introspection first, then exercise valid and invalid configurations when the user has authorized execution.

Do not use `OpaqueFunction` in pipelines produced or refactored under this skill. This is a deliberate design constraint, not a claim that ROS 2 forbids or deprecates that API. Treat existing callbacks as technical debt: they hide arguments and actions from launch introspection and make ordering depend on imperative Python execution.

If a genuinely necessary operation cannot be expressed with standard actions and substitutions, explain the limitation and design a dedicated action or process with an explicit interface. Do not silently reintroduce `OpaqueFunction`.

## Root orchestrator pattern

A **substitution** is a deferred value: launch stores it now and resolves it later in a launch context. `LaunchConfiguration` is therefore not a Python string during `generate_launch_description()`.

Build the description incrementally so declarations, configuration objects, includes, and registration order remain easy to inspect:

```python
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    ld = LaunchDescription()

    use_sim_time = LaunchConfiguration("use_sim_time")
    mode = LaunchConfiguration("mode")
    params_file = LaunchConfiguration("params_file")
    visualization = LaunchConfiguration("visualization")

    use_sim_time_arg = DeclareLaunchArgument(
        "use_sim_time",
        default_value="false",
        description="Use the simulation clock",
        choices=["true", "false"],
    )
    ld.add_action(use_sim_time_arg)

    mode_arg = DeclareLaunchArgument(
        "mode",
        default_value="mapping",
        description="Select the runtime mode",
        choices=["mapping", "localization"],
    )
    ld.add_action(mode_arg)

    params_file_arg = DeclareLaunchArgument(
        "params_file",
        default_value=PathJoinSubstitution([
            FindPackageShare("example_bringup"),
            "config",
            "defaults.yaml",
        ]),
        description="Parameter file for the selected pipeline",
    )
    ld.add_action(params_file_arg)

    visualization_arg = DeclareLaunchArgument(
        "visualization",
        default_value="false",
        description="Start the visualization subsystem",
        choices=["true", "false"],
    )
    ld.add_action(visualization_arg)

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

    visualization_include = IncludeLaunchDescription(
        PathJoinSubstitution([
            FindPackageShare("example_bringup"),
            "launch",
            "visualization.launch.py",
        ]),
        condition=IfCondition(visualization),
        launch_arguments={"use_sim_time": use_sim_time}.items(),
    )
    ld.add_action(visualization_include)

    return ld
```

`FindPackageShare` and `PathJoinSubstitution` keep paths valid after package installation. Avoid source-tree paths, hardcoded user directories, and paths derived from the agent's current working directory.

## Required-input subsystem pattern

Project default: the root is the only file that calls `DeclareLaunchArgument`. The subsystem retrieves each input with `LaunchConfiguration("name")` and uses it directly — plain conditions for start/do-not-start decisions, raw pass-through values in parameter dictionaries, and `ParameterValue`/`PythonExpression` only where the parameter value itself is computed or the raw text could coerce to the wrong type.

```python
from launch import LaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    ld = LaunchDescription()

    use_sim_time = LaunchConfiguration("use_sim_time")
    use_lidar = LaunchConfiguration("use_lidar")
    use_slam = LaunchConfiguration("use_slam")
    lidar_params = LaunchConfiguration("lidar_params_file")
    camera_params = LaunchConfiguration("camera_params_file")

    # Only the parameter value itself changes, so this computed bool is a
    # legitimate ParameterValue(PythonExpression(...)) case.
    publishes_tf = ParameterValue(
        PythonExpression(["'", use_slam, "'.lower() not in ('true', '1')"]),
        value_type=bool,
    )

    lidar_node = Node(
        package="example_perception",
        executable="ekf_node",
        name="ekf_node",
        parameters=[lidar_params, {"use_sim_time": use_sim_time}],
        condition=IfCondition(use_lidar),
        output="screen",
    )
    ld.add_action(lidar_node)

    camera_node = Node(
        package="example_perception",
        executable="ekf_node",
        name="ekf_node",
        parameters=[
            camera_params,
            {"use_sim_time": use_sim_time, "publish_tf": publishes_tf},
        ],
        condition=UnlessCondition(use_lidar),
        output="screen",
    )
    ld.add_action(camera_node)

    return ld
```

Because the inputs are not declared in the child, a forgotten `launch_arguments` entry surfaces at first use as `launch configuration '<name>' does not exist` instead of at the include boundary, and the child's interface is not visible to `--show-args`; the root's `launch_arguments` dict is the contract. A subsystem launched on its own fails fast, which is intended: it is not an entry point.

### Generic alternative: declaration without defaults

Declare the child interface without defaults so a missing include argument fails early. Humble's include implementation checks required declared arguments before visiting the included description.

```python
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    ld = LaunchDescription()

    use_sim_time = LaunchConfiguration("use_sim_time")
    mode = LaunchConfiguration("mode")
    params_file = LaunchConfiguration("params_file")

    use_sim_time_arg = DeclareLaunchArgument(
        "use_sim_time",
        description="Required clock policy supplied by the root orchestrator",
        choices=["true", "false"],
    )
    ld.add_action(use_sim_time_arg)

    mode_arg = DeclareLaunchArgument(
        "mode",
        description="Required runtime mode supplied by the root orchestrator",
        choices=["mapping", "localization"],
    )
    ld.add_action(mode_arg)

    params_file_arg = DeclareLaunchArgument(
        "params_file",
        description="Required parameter file supplied by the root orchestrator",
    )
    ld.add_action(params_file_arg)

    mapping_node = Node(
        package="example_perception",
        executable="mapping_node",
        name="mapping",
        condition=IfCondition(
            PythonExpression(["'", mode, "' == 'mapping'"])
        ),
        parameters=[
            params_file,
            {"use_sim_time": ParameterValue(use_sim_time, value_type=bool)},
        ],
        output="screen",
    )
    ld.add_action(mapping_node)

    localization_node = Node(
        package="example_perception",
        executable="localization_node",
        name="localization",
        condition=IfCondition(
            PythonExpression(["'", mode, "' == 'localization'"])
        ),
        parameters=[
            params_file,
            {"use_sim_time": ParameterValue(use_sim_time, value_type=bool)},
        ],
        output="screen",
    )
    ld.add_action(localization_node)

    return ld
```

Keep these declarations unconditional and describable without launching. Arguments declared inside conditions or event callbacks may be invisible to command-line introspection.

## Resolve values at the correct time

Do not branch on a substitution with ordinary Python:

```python
if LaunchConfiguration("visualization"):
    pass
```

That tests the substitution object, not the user's value. It also makes the decision too early, before launch arguments are available.

Use the launch mechanism appropriate to the decision:

| Need | Mechanism |
| --- | --- |
| Enable or disable an action | `IfCondition` or `UnlessCondition` |
| Compare strings or numbers | `PythonExpression` inside a condition or typed value |
| Pass a value to an included file | `launch_arguments={...}.items()` |
| Produce a typed node parameter, only where the value is computed or the raw text could coerce to the wrong type (e.g. `1` parsing as int, not bool) | `ParameterValue(..., value_type=...)` |
| Execute a tool to produce text, such as a robot description | `Command` substitution where appropriate |
| React to process start, exit, or another launch event | Registered event handler |

Humble's `IfCondition` accepts only `true`/`1` and `false`/`0`, case-insensitively, after substitution. Other text raises an error. Boolean `choices` on the declaration make that contract visible and reject mistakes early.

Do not call `.perform(context)` in `generate_launch_description()`; explicit context evaluation belongs inside a dedicated action's `execute()` method when no standard mechanism can express the requirement.

## Detailed guidance

Read only the reference needed for the current work:

- [references/conditionals.md](references/conditionals.md): `PythonExpression`, typed parameters, configuration choice modeling, includes, and scoped groups.
- [references/event_handling.md](references/event_handling.md): readiness, lifecycle coordination, process events, critical shutdown, timers, and respawn policy.

## Install every runtime resource

A launch file that works from a source checkout can still fail in a clean install or deployment image.

For an `ament_python` package:

- install all launch files into `share/<package>/launch`;
- install parameter files, descriptions, maps, visualization configurations, and other referenced resources under the package share directory;
- include nested resource directories in `setup.py` rather than only top-level files;
- declare `launch`, `launch_ros`, index utilities, resource processors, included packages, and executed node packages as runtime dependencies in `package.xml`;
- rebuild or reinstall when files are added or removed, including with symlink-based installs, because the install manifest must learn the new paths.

Verify third-party include paths against the installed version. An upstream example from another distribution may have different arguments, defaults, node names, or parameter semantics.

## Validate in layers

Do not claim that importing a launch file proves the system is ready. Validate separate failure classes in order.

### Interface and installation checks

When execution is authorized, use:

```bash
ros2 launch <package> <root_launch_file> --show-args
ros2 launch <package> <root_launch_file> --print-description
```

Check that:

- every public argument appears once at the root with the intended default, description, and choices;
- owned child files carry no `DeclareLaunchArgument` calls and no competing defaults (under the generic alternative, they expose required inputs without defaults instead);
- every include resolves from an installed package share;
- no action depends on callback-only declarations invisible to introspection;
- every selected configuration resolves the expected nodes and resources.

### Configuration checks

Exercise each supported mode and at least one rejected value or invalid combination. Confirm that invalid input fails before nodes start. Check resolved parameter values and types with `ros2 param get`, not only the YAML source.

### Runtime contract checks

For an authorized runtime launch, use an isolated ROS domain and verify:

- expected nodes and interfaces exist for the selected mode;
- lifecycle-managed nodes reach their intended states;
- remappings match producers and consumers;
- shared interfaces have exactly one intended owner;
- terminating a critical process produces the documented shutdown behavior;
- no readiness dependency relies on a fixed delay.

If runtime execution was not requested, limit the work to static and read-only checks and report runtime validation as not performed.

## Refactor review checklist

Before finishing, compare the new pipeline with the old behavior:

- Public arguments are root-owned, unconditional, documented, and free of duplicate defaults.
- Owned subsystem files retrieve inputs with `LaunchConfiguration` only; all include arguments are forwarded deliberately.
- Mutually exclusive options use a coherent mode; orthogonal flags have a combination table.
- No ordinary Python `if` evaluates a `LaunchConfiguration`.
- No generated or retained `OpaqueFunction` hides action construction.
- `ParameterValue` with the correct type is applied to node parameters whose value is computed at launch or whose raw launch text could coerce to the wrong type; pass-through launch arguments stay raw.
- Paths use installed package resources.
- Remapping, parameter-file, and generated-resource behavior is preserved intentionally.
- Lifecycle ownership, critical-process shutdown, and any respawn behavior are explicit.
- Package metadata installs and declares everything the launch pipeline needs.
- Introspection and configuration checks cover both successful and failing cases.
- Unrelated topic, frame, transform, node, and parameter contracts remain unchanged.

## Official Humble references

Use the documentation matching the installed distribution:

- Launch main tutorial: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Launch-Main.rst>
- Creating launch files: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Creating-Launch-Files.rst>
- Launch architecture: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Launch-system.rst>
- Substitutions: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Using-Substitutions.rst>
- Event handlers: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Using-Event-Handlers.rst>
- Large-project launch structure: <https://github.com/ros2/ros2_documentation/blob/humble/source/Tutorials/Intermediate/Launch/Using-ROS2-Launch-For-Large-Projects.rst>
- Launch service architecture: <https://github.com/ros2/launch/blob/humble/launch/doc/source/architecture.rst>
