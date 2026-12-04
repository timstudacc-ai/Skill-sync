# Nodes and graph introspection

Answers: **does the node exist in the graph, with which interfaces, and why might a live
process be invisible?** Read this when nodes are missing, endpoints look wrong, or lists
contradict reality.

## Listing and inspecting nodes

```bash
ros2 node list                     # nodes visible through the daemon cache
ros2 node list -a                  # include hidden/internal nodes
ros2 node list -c                  # just a count — quick "is anything there" check
ros2 node list --no-daemon --spin-time 5   # bypass cache, do fresh discovery yourself
ros2 node info <node>              # its publishers, subscriptions, services, action clients/servers
ros2 node info <node> --include-hidden     # add /parameter_events, /rt/ topics etc.
```

What each result proves — and where it lies:

- `node info` lists **advertised** interfaces, not flowing data: a publisher entry proves the
  endpoint was created, not that messages are sent, matched, or delivered. Follow every "it
  advertises it" with a `ros2 topic info <t> -v` and an `echo --once` (topics reference).
- A node **alive in `ps` but absent from `node list`** means: it crashed during init before
  registering; it runs in another domain/RMW/container network; or it is a *subordinate* node
  (created under a parent via `create_sub_node()` — it shares the parent's graph identity, so
  only the parent is listed; inspect the parent's `node info` instead).
- Namespace trap: nodes launched with a namespace appear as `/ns/node`. Script against the
  **full name** from `node list`; guessing the bare name breaks `node info`/`param` calls.

## The daemon: fast cache, frequent liar

Graph commands (`node list`, `topic list`, `service list`) normally read a background daemon
that caches discovery, not the network itself. The cache goes stale whenever the daemon's view
diverges from your shell's environment: domain id changed after the daemon started, a different
RMW implementation was sourced, the container/machine restarted, endpoints lived and died
during the session. Symptoms: missing nodes/topics, ghosts that no longer exist, "Unable to
find container node" errors.

```bash
ros2 daemon status
ros2 daemon stop && ros2 daemon start    # rebuild the view (start is implicit on first use)
<command> --no-daemon --spin-time 5      # or bypass entirely — slower but direct truth
```

Rule of thumb: **a negative result from a daemon-backed command is not evidence.** Re-ask with
`--no-daemon` before concluding something is absent.

## Composed nodes (components)

Nav2 and many stacks run servers inside container processes for performance; such nodes live in
one OS process but several graph identities.

```bash
ros2 component list          # containers and which components are loaded in each
ros2 component types         # component classes registered in the current environment
ros2 component load <container> <pkg> <class> --node-name <n>   # dynamic composition test
ros2 component unload <container> <component_uid>
```

Debugging notes: a component absent from `component list` either failed its `on_configure` or
the daemon is stale; manually-composed nodes (compiled into a custom executable) never appear
here — find them via the container's `ros2 node info`. Load failures mentioning container
lookup usually mean the container started with a different environment than your shell.

## Whole-system health checks

```bash
ros2 doctor                  # quick pass/fail checks
ros2 doctor --report         # full report: platform, RMW, network, env vars, graph counts,
                             # unlinked publisher/subscriber pairs, and a QoS compatibility list
ros2 doctor --report-failed  # failures only
ros2 doctor --include-warnings
ros2 wtf                     # alias for doctor
```

`doctor --report` is the cheapest way to enumerate *all* silent QoS mismatches at once — its
mismatch list names the exact topic and node pair. Use it as a sweep before targeted probes.

## Making a node tell you more

- Raise verbosity at launch — do not hunt through log files for messages the node was told not
  to write:

  ```bash
  ros2 run <pkg> <exe> --ros-args --log-level debug
  ros2 run <pkg> <exe> --ros-args --log-level <logger_name>:=debug   # one logger only
  ```

- Find the persisted log for an already-running node: logs live under `~/.ros/log` (per-user;
  inside a container it is the container's home) — newest-numbered directory per launch.
- Crashes without a trace: run under a debugger via the run prefix —

  ```bash
  ros2 run --prefix 'gdb -ex run --args' <pkg> <exe> --ros-args -p key:=value
  ```

  A segfault then stops at `bt` (backtrace) instead of vanishing; needs a Debug/-g build for
  line numbers.
- Check whether the process even started: `pgrep -af <exe>`, then its exit: launch output and
  `ros2 launch` logs report non-zero exits; exit code `-6`/SIGABRT in composable setups often
  means an intra-process-communication QoS conflict.

## Failure-mode table

| Symptom | Cause class | Command |
| --- | --- | --- |
| Node missing, `ps` shows it alive | init crash / domain or RMW mismatch / container isolation / subordinate node | `node list --no-daemon`, compare env, `ps`, parent `node info` |
| Node missing, `ps` empty | crashed or never launched | launch/log output, gdb prefix |
| Lists contradict each other terminal to terminal | stale daemon | `daemon status/stop/start`, `--no-daemon` |
| Interface absent from `node info` | remap silently wrong or feature gated by param | compare advertised names; `param get` the gating flag |
| Hidden `/parameter_events`, `/transition_events` clutter | normal ROS 2 machinery | ignore or `-a`/`--include-hidden` deliberately |
| Everything alive, still no flow | QoS/type/name contract | topics reference, `doctor --report` |
