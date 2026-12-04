# Event Handling, Readiness, and Failure Policy

Read this reference when startup order, lifecycle transitions, process completion, critical shutdown, timers, or respawn behavior matters.

## Distinguish process start from ROS readiness

Process start is not ROS readiness. A process can exist before its parameters, services, topics, transforms, or lifecycle state are usable.

A **lifecycle node** is a ROS node with explicit configure and activate states. Let its lifecycle manager coordinate those states instead of guessing with delays.

| Real requirement | Preferred mechanism |
| --- | --- |
| Configure and activate managed navigation nodes | The stack's lifecycle manager and its documented autostart contract |
| Start work after a one-shot process finishes | `OnProcessExit` for that exact process action |
| React specifically to process creation | `OnProcessStart`, without treating it as readiness |
| Stop the system when a critical process exits | `OnProcessExit` plus `EmitEvent(Shutdown(...))` |
| Wait for a genuine timing requirement | `TimerAction`, with the timing reason documented |
| Recover from a known transient crash | Opt-in respawn policy with a stated failure rationale |

`OnProcessStart` proves only that the process started. `OnProcessExit` proves that it ended; use it for real process-completion dependencies, not as a substitute for a node-level readiness protocol.

## Critical-process shutdown

Register shutdown against the same action instance used to start the critical process:

```python
from launch import LaunchDescription
from launch.actions import EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch_ros.actions import Node


def generate_launch_description():
    ld = LaunchDescription()

    critical_node = Node(
        package="example_control",
        executable="controller",
        name="controller",
        output="screen",
    )
    ld.add_action(critical_node)

    shutdown_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=critical_node,
            on_exit=EmitEvent(
                event=Shutdown(reason="Critical controller exited")
            ),
        )
    )
    ld.add_action(shutdown_handler)

    return ld
```

Use stable, unique node action names so event targets and lifecycle configuration remain unambiguous.

## Timers and respawn

Do not use arbitrary sleeps as proof that another ROS node is ready. A `TimerAction` is appropriate for an actual timing requirement, but it cannot establish that a service, transform, topic, or lifecycle state is available.

Keep respawn disabled by default. Enable it only for a documented transient failure mode, with a deliberate delay and an explanation of how repeated failures will be detected. Do not combine automatic respawn with shutdown-on-exit without defining which policy wins; otherwise the first process exit may either trigger an unwanted shutdown or conceal a crash loop.

## Event review

Check that:

- every startup edge represents a real dependency rather than an assumed delay;
- managed nodes use their lifecycle manager;
- every event handler targets the intended action instance;
- each critical process has an explicit shutdown policy;
- respawn and shutdown policies do not contradict each other;
- readiness is verified through ROS interfaces or lifecycle state when execution is authorized.
