# Lifecycle states and runtime parameters

Answers: **is the node in the state where it should produce data, and do its live parameters
match what the config claims?** Managed nodes (Nav2 servers, many drivers) can be fully running
OS processes yet output nothing — because they never reached `active`.

## Failed bringup: inspect the YAML configuration FIRST

The most frequent reason a managed stack fails to come up is a bad configuration file, not a
crashed node. Before touching the graph, read the YAML that was passed in and audit it for the
recurring error classes:

1. **Section name ≠ real node name.** Parameters apply only to the node whose name heads the
   section (`/<node_name>: ros__parameters:`). A section for `controller_server` does not match
   a node actually named `/my_ns/controller` — the node then runs entirely on defaults, often
   failing activation. Confirm real names with `ros2 node list` or the launch file's node
   names/remappings.
2. **Missing `ros__parameters` nesting.** Keys directly under the node name (one level short)
   are silently ignored.
3. **Wrong scalar type for a declared parameter** — `"true"` vs `true`, `"10"` vs `10`, float
   vs int. The node rejects the parameter (check its log for the rejection line) or keeps a
   stale default. `ros2 param describe <node> <name>` shows the declared type.
4. **Misspelled parameter name** — unknown keys are typically ignored silently; the feature you
   "configured" never existed for the node. Compare against the tool's parameter documentation
   or a `ros2 param dump` of a *working* reference run.
5. **Bad paths** — map files, costmap layer configs, URDFs referenced by relative or absolute
   path that do not exist in the *runtime* environment (container vs host paths differ!).
6. **Version drift** — parameter and plugin-library names renamed between releases of
   Nav2/toolbox packages; a config copied from another distro activates nothing. Match config
   against the installed version's own docs.
7. **Manager list errors** — lifecycle-manager/bringup lists a node the launch never starts, or
   `autostart` ordering that activates a server before its dependency is configured.
8. Formatting traps: tabs (illegal in YAML), inconsistent indentation under long plugin lists.

## Then: intended vs actual configuration

If the YAML is sane, prove what the running nodes loaded, and diff:

```bash
ros2 param dump <node> > /tmp/live_<node>.yaml      # full live config (redirect; --output-dir deprecated)
diff /tmp/live_<node>.yaml <(sed -n '/ros__parameters/,$p' <config>.yaml)
```

**Precedence rule:** launch-file/command-line overrides beat parameters-file values, and both
beat node defaults. A YAML edit is *intent*; `ros2 param get` is truth. Typical divergences:
launch file overrides the same key, config edit never reached the running process (file changes
apply after restart), or the section-name error from above (dump shows defaults everywhere).
Bisect behavior with live experiments before editing files — `ros2 param set <node> <name>
<value>` proves which value matters (lost on restart by design).

```bash
ros2 param list <node>                 # declared set (--filter regex / --param-type where available)
ros2 param get <node> <name>
ros2 param describe <node> <name>
ros2 param load <node> file.yaml
```

## Lifecycle state machine

A managed node walks: `unconfigured → inactive → active` (back via cleanup/shutdown).
`unconfigured` holds no resources; `inactive` subscribes but refuses to work; only `active`
produces behavior. Verbs (availability varies by distro — `ros2 lifecycle --help`):

```bash
ros2 lifecycle get                     # ONE TABLE, all managed nodes — run right after a failed bringup
ros2 lifecycle nodes
ros2 lifecycle get <node>
ros2 lifecycle list <node>             # transitions legal from the current state
ros2 lifecycle set <node> activate     # manual probe: refusal text names the failed precondition
```

Interpretation:

- Stuck `inactive` → `on_activate` failed — re-run that node with `--log-level debug` (nodes
  reference) for the exact refusal; usually a missing resource named by causes 1–5 above.
- Whole chain falls together mid-run → one server's crash or bond/heartbeat timeout (the
  liveness contract each server ticks on `/bond`; the manager takes everything down on
  silence): `ros2 topic info /bond -v`, then logs of the last publisher to go quiet.
- Never appears in `lifecycle nodes` → not a managed node at all, or its interfaces were created
  in another namespace/domain (nodes reference).

## Actions and services as liveness probes

```bash
ros2 action list -t
ros2 action info <action>              # server count 0 → server not active (interfaces exist only when created)
ros2 service list -t
ros2 action send_goal <a> <type> '{...}' --feedback --timeout 20   # end-to-end functional probe
```

## State-filter (robot_localization-style) fusion audit

Oscillating or drifting fused output with a clean TF tree and single writer is a config-semantics
error. **No ros2 CLI command detects this** — dump and reason:

```bash
ros2 param dump <filter_node> | grep -E 'odom[0-9]|pose[0-9]|imu[0-9]|twist[0-9]'
```

Two rules the filter's math requires:

1. **One data type, one source.** Each quantity (x-y position, roll-pitch-yaw orientation,
   linear velocity, angular velocity) must be enabled (`true` in the `*_config` mask) from
   *exactly one* input. Fusing pose from both a raw pose topic and an odometry topic — two
   representations of the same state — makes the filter alternate corrections between disagreeing
   estimates: output oscillates *by construction*. Assign each quantity to its most trustworthy
   source (e.g. a dedicated IMU is typically the best orientation reference, a poor
   linear-acceleration one) and disable the overlapping mask columns in every other input.
2. **Only fuse what the message actually carries.** A `true` mask column for a field the source
   type never publishes (e.g. linear velocity from a raw `Imu`, which carries orientation,
   angular velocity and linear acceleration — not velocity) feeds the filter an absent/zero
   value: undefined behavior. Cross-check every enabled column:

   ```bash
   ros2 topic type <input_topic> | xargs ros2 interface show
   ```

Correlated symptom: filter publishes yet consumers still extrapolate → check the filter's own
input rates (`ros2 topic hz <input>`) and its timeout/tolerance parameters — timing-in is as
common a failure as values-in.

## Failure-mode table

| Symptom | Cause class | First command |
| --- | --- | --- |
| Bringup fails / servers never configure | **YAML config error** | read + audit the YAML (causes 1–8) |
| Node running, zero output | lifecycle not active | `ros2 lifecycle get` |
| Config edit has no effect | precedence / restart pending | `ros2 param get` + diff workflow |
| All servers die together mid-run | bond timeout of one member | `topic info /bond -v`, per-node logs |
| Action client hangs, no feedback | server inactive → interface absent | `ros2 action info <a>` |
| Fused pose oscillates, single writer | same quantity fused twice | dump + mask rule 1 |
| Fused output diverges slowly | mask enables unpublishable field | interface-show rule 2 |
| `use_sim_time` behaves randomly per node | mixed clock sources | `param get <node> use_sim_time` graph-wide |
