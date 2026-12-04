---
name: ros2-debugger
description: >
  Systematic runtime debugging of ROS 2 systems (Nav2, robot_localization, sensors, simulation)
  primarily through ros2 CLI commands. Use whenever a running stack misbehaves: topic exists but
  no data flows, QoS mismatch, two nodes publishing conflicting data on one topic, conflicting
  message types on one topic (e.g. /cmd_vel Twist vs TwistStamped), TF lookup or extrapolation
  errors, duplicate TF broadcasters, robot pose oscillation or jumps, nodes missing from the
  graph, lifecycle servers stuck in Unconfigured/Inactive, actions that never start, parameters
  that look wrong at runtime, discovery failures across containers/hosts, or when offline rosbag
  replay diagnosis is needed. Trigger on phrases like "no data", "nothing publishing",
  "node not found", "frame not found", "extrapolation", "tf is broken", "callback never runs",
  "rviz shows nothing", "ekf oscillating", "nav2 stuck", "why is the robot drifting",
  "debug this node/topic/tf", even when the user only says "debug".
---

# ROS 2 Runtime Debugger

Debug what is *actually* running, not what the files claim should run. The ROS 2 graph is the
truth: `ros2` CLI reads the live discovery graph, so every conclusion should end with a command
that proves it. Keep this file as the triage layer; run the deeper probe from the matching
reference file.

| Layer | Reference | Covers |
| --- | --- | --- |
| Data flow | `references/topics.md` | list/info/echo/hz/bw/delay/pub, QoS, duplicate-writer races, type conflicts |
| TF tree | `references/tf.md` | view_frames, tf2_echo, tf2_monitor, error-message table |
| Nodes & graph | `references/nodes.md` | node list/info, daemon, components, doctor, gdb prefix |
| Bringup & config | `references/lifecycle-and-parameters.md` | lifecycle states, managed servers, param dump, EKF fusion audit |
| Transport env | `references/environment-and-discovery.md` | domain id, discovery range, containers, cross-host tests |
| Offline replay | `references/rosbag-diagnosis.md` | record/info/play as a deterministic debug loop |
| Regression history | `references/regression-bisect.md` | culprit-commit search: bisect gates vs review-first |

## Step 0 — always before investigating

1. **Kill stale processes from previous runs first.** A simulator, visualizer, or launch
   process left over from a crashed session keeps broadcasting old transforms, old sensor
   stamps, and old clock, which fakes every downstream symptom ("stale TF data", phantom
   duplicate publishers, frozen rates). This is the most common false lead when debugging.

   ```bash
   pgrep -af 'gzserver|gzclient|rviz2|ros2 launch'
   kill -INT <pids>   # then -9 if they ignore it
   ```

   Relaunch, and only if the problem survives the restart does the real investigation start.

2. **Make sure every shell is on the same graph.** `ROS_DOMAIN_ID` (a port offset that isolates
   whole ROS networks from each other) and `ROS_AUTOMATIC_DISCOVERY_RANGE` (how far DDS looks
   for peers) must match in every terminal, container, and machine involved. A foreign ROS 2
   peer on the same LAN with the same domain id hijacks the stack — check environment equality
   before blaming code.

3. **Trust the graph, not the files.** A YAML parameter file, a launch file, and a config edit
   under `--symlink-install` are all just *intent*. The live values are what `ros2 param get`
   and `ros2 param dump` report. Launch-file overrides beat YAML file values, and config edits
   apply only after the node restarts. When behavior contradicts a file, verify the running
   value first (see `lifecycle-and-parameters.md`).

4. **CLI flags are version-dependent.** Different ROS 2 releases (and different machines in a
   fleet) expose different verbs and flags — Humble, Iron, Jazzy, Foxy all differ. Never assume
   a flag exists: confirm with `ros2 <command> --help` inside the environment where the command
   will actually run, or fall back to the portable forms marked in the references.

5. **Agents stay on CLI.** `rqt_graph`, `rqt_console`, and the RViz TF display are human GUI
   tools — suggest them to the user, but gather your own evidence with `ros2` commands.

## Fast snapshot

For "something is wrong and I don't know what yet", collect the whole graph state in one read-
only pass (safe while the stack is running):

```bash
bash scripts/ros2_graph_snapshot.sh
```

Run it in each relevant environment (container, host, remote board — e.g. copy it in with
`docker cp` / `scp`, source the workspace, then execute). It writes environment, nodes, topics
with types, lifecycle states, action/service lists, publisher/QoS details for key topics,
parameter dumps, and a TF graph PDF into `/tmp/ros2_snapshot_<timestamp>/`. Read the summary
file, then jump to the reference matching the anomaly.

## Symptom triage

| Symptom | First 2–3 probes | Then |
| --- | --- | --- |
| Topic exists, `ros2 topic echo <t>` prints nothing | `ros2 topic info <t> -v` (per-endpoint owners + QoS) → echo with matched `--qos-reliability/--qos-durability` | `topics.md` §QoS. echo's default profile is `sensor_data` (best-effort, volatile), which silently misses reliable or latched streams |
| Pose jumps / values flicker / robot teleporting | `ros2 topic info <t> -v` → publisher count > 1? → `ros2 topic info /tf -v` and `ros2 run tf2_tools view_frames` (authority per TF edge) | `topics.md` §Race detection + `tf.md` §Duplicate edges. Two writers of the same datum (e.g. SLAM and EKF both publishing `map→odom`, or two odometry sources on one topic) produce conflicting values, not a merge |
| Expected topic absent entirely | `ros2 topic list -t --include-hidden-topics` → `ros2 node info <node>` for its real (possibly unmapped) name → `ros2 daemon status` | `nodes.md` §Daemon staleness; remap contract break — topic names, including simulation bridges, must match exactly |
| One topic, two message types | `ros2 topic list -t` / `ros2 topic info <t>` show conflicting types; `ros2 topic find <suspect_type>` locates the rival publisher | `topics.md` §Type conflict. Topics are strongly typed: a `TwistStamped` publisher on a `Twist` topic is refused at match time while both endpoints still look healthy |
| Node alive in `ps` but missing from `ros2 node list` | `ros2 node list --no-daemon --spin-time 5` → compare `env | grep ROS` between the node's shell and yours → container network mode | `environment-and-discovery.md` (domain, RMW mismatch, container isolation) |
| TF error: "Lookup would require extrapolation..." | `ros2 topic hz --window 20 /tf` → `ros2 run tf2_ros tf2_monitor <src> <tgt>` → `ros2 topic echo --once /clock` | `tf.md` §Error signatures (tolerance, buffer timeout, sim clock starvation) |
| "Invalid frame ID ... frame does not exist" | `ros2 run tf2_tools view_frames --wait-time 8` → grep frame names against the intended frame list | `tf.md` — spelling, missing broadcaster, or URDF link never published |
| Bringup fails; servers stuck Unconfigured/Inactive | **Audit the config YAML first** — section names vs real node names, `ros__parameters` nesting, wrong value types, bad paths → then compare intended vs live: `ros2 lifecycle get` + `ros2 param dump <node>` diff | `lifecycle-and-parameters.md` §Failed bringup |
| Action never starts (e.g. `/navigate_to_pose` hangs) | `ros2 action info <a>` (server count) → `ros2 lifecycle get` → `ros2 topic info /bond -v` | `lifecycle-and-parameters.md` §Managed bringup |
| Suspected wrong parameter value | `ros2 param get <node> <name>` → `ros2 param dump <node>` and diff against the YAML | `lifecycle-and-parameters.md` §Parameters |
| EKF output noisy/oscillating | `ros2 param dump <ekf_node>` → inspect `*_config` masks: same data type fused from two sources, or fields the message type cannot provide | `lifecycle-and-parameters.md` §Fusion audit. No CLI command catches this — it is a config-semantics check |
| It worked at commit X, broke after recent commits | Gate 0: re-test commit X in an isolated `git worktree` — if it fails too, it is not a code regression | `regression-bisect.md` (gates, then `git bisect run` or review-first) |
| Bug is intermittent; graph state will be lost on restart | `ros2 bag record` (or `--snapshot-mode`) before touching anything | `rosbag-diagnosis.md` |
| Cross-machine: host sees nothing of a remote board (or vice versa) | `ros2 doctor hello` on both sides → `ros2 multicast send/receive` → environment equality check | `environment-and-discovery.md` §Cross-host |

## Two general contracts that cause most "mystery" failures

- **One writer per datum, one publisher per TF edge.** The TF tree must be a tree: a frame with
  two parents or two nodes broadcasting the same edge makes consumers alternate between
  conflicting values. If pose estimation flickers, count the publishers on the topic and the
  authorities on the edge before tuning anything.
- **Names are a contract.** Remaps, namespaces, and bridge configurations must match exactly on
  both ends; a node publishing to the *default* name instead of the remapped one is invisible to
  its consumer and looks like silent data loss. Check the advertised name with
  `ros2 node info <node>`, not the name in the launch file.

## Working loop

1. Step 0 (purge stale processes, pin the graph, trust live values).
2. Snapshot or triage-table probe → name the anomaly (missing endpoint, QoS mismatch, duplicate
   writer, type conflict, broken edge, wrong state, wrong param).
3. Confirm the diagnosis with a *second, independent* probe from the matching reference before
   touching code or config.
4. Fix the smallest cause; re-run the same probes to prove the state changed.
5. If it recurs, capture evidence with rosbag (snapshot mode for intermittent bugs) and debug
   offline against replay.
