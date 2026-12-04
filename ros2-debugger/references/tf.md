# TF tree debugging

TF (transform frames) is the time-stamped tree of coordinate systems a robot reports: every
sensor, link, and estimate is a frame connected to its parent by a transform. Two streams carry
it: `/tf` for dynamic edges (rolling buffer, default 10 s of history) and `/tf_static` for fixed
edges (latched, `TRANSIENT_LOCAL`). Consumers look up a transform between two frames *at a
requested time* — almost every TF error is a timing or topology problem, not math.

## The cardinal rule: every frame has exactly one parent

A TF tree is a tree: each `child_frame_id` may appear under **exactly one** `frame_id`
(parent), with a single broadcasting node for that edge. Two parents for one frame is not "last
writer wins" — the buffer stores both and every lookup alternates between conflicting values,
producing flickering poses, drifting odom, and lookups that fail randomly. No tolerance or rate
tuning fixes a violated one-parent rule; removing the duplicate publisher does. Check it on
every tree dump (see the duplicate-edge command below) before investigating anything subtler.

## Primary tool: view_frames stdout (text, not the PDF)

```bash
ros2 run tf2_tools view_frames --wait-time 8
```

`view_frames` listens to `/tf` + `/tf_static` for the window, then prints the **entire frame
tree as YAML inside its console log** (`Result:tf2_msgs.srv.FrameGraph_Response(frame_yaml=...)`)
and additionally writes `frames.pdf` — a human artifact the agent does not need. Extract the
tree as clean text:

```bash
ros2 run tf2_tools view_frames --wait-time 8 2>&1 \
  | grep -oP 'frame_yaml="\K[^"]*' | sed 's/\\n/\n/g'
```

Per-child-frame fields and what to read from each:

| Field | Meaning | Diagnostic |
| --- | --- | --- |
| `parent` | upstream frame of this edge | chain `child → parent` upward to find the root; a frame that never reaches `map`/`odom` is a disconnected island |
| `broadcaster` | publishing authority name | `default_authority` = tools that set none; use `ros2 topic info /tf -v` for real node attribution |
| `rate` | measured average broadcast frequency | a dynamic edge near 0 Hz or far below spec is starved; `10000`-style values = static transforms |
| `most_recent_transform` / `oldest_transform` | newest/oldest stamp held in the buffer | `most_recent` lagging current time = stale broadcaster — the usual source of extrapolation errors |
| `buffer_length` | span of history held for the edge | ~0 on a dynamic edge means data arrived in one burst or stopped |

One-parent / duplicate-edge check straight from the output — a frame key repeated in the dump,
or the same child resolving to two parents, violates the rule:

```bash
ros2 run tf2_tools view_frames --wait-time 8 2>&1 \
  | grep -oP 'frame_yaml="\K[^"]*' | sed 's/\\n/\n/g' \
  | grep -E '^[A-Za-z0-9_/.-]+:' | cut -d: -f1 | sort | uniq -d   # frames with >1 entry
```

Because the tool collapses the stream into one entry per frame, also query the raw buffer to
catch parents competing *for the same child*:

```bash
timeout -s INT 5 ros2 topic echo /tf | grep -E 'child_frame_id|frame_id'  # pair-wise scan of live messages
```

## Resolve a specific transform

```bash
ros2 run tf2_ros tf2_echo <source_frame> <target_frame>     # continuous text: translation, quaternion, RPY, matrix
ros2 run tf2_ros tf2_echo -r 5 <a> <b>                      # faster echo (default 1 Hz)
ros2 run tf2_ros tf2_echo -t <seconds> <a> <b>              # fixed-time lookup instead of "now"
```

**Argument-order trap:** the printed transform describes moving data *from target into source*;
reversing the arguments inverts the pose — an inverted-looking result is often just this.

## Latency and rate per chain

```bash
timeout 10 ros2 run tf2_ros tf2_monitor <source> <target>   # avg/max latency per message in the chain
timeout 10 ros2 run tf2_ros tf2_monitor                     # all broadcasters
ros2 topic hz --window 20 /tf
ros2 topic delay /tf                                        # now − header.stamp: broadcaster lag / clock offset
```

`tf2_monitor` has **no `--help`** — it treats arguments as frame names and runs until
interrupted; always wrap it with `timeout`. High delay localized to one chain points at that
edge's broadcaster or its transport, not at the complaining consumer.

## Raw message deep-dive

When you need the exact wire content (frame_id spelling, zeroed stamps, inverted parent/child,
quaternion values):

```bash
timeout -s INT 5 ros2 topic echo /tf --once
timeout -s INT 5 ros2 topic echo /tf_static --once --qos-durability transient_local
ros2 topic info /tf -v          # every node publishing /tf — duplicate-broadcaster proof
ros2 topic info /tf_static -v
```

In each message `frame_id` is the parent, `child_frame_id` the child; a pair (A→B) and (B→A)
both present means one broadcaster has its fields swapped. `/tf_static` prints nothing without
the durability override — the classic "static transforms are missing" false alarm.

## Error-signature table

| Literal error text | Meaning | Probe | Fix |
| --- | --- | --- | --- |
| `Lookup would require extrapolation into the future. Requested time X but the latest data is at time Y` | Consumer asked "now" before the broadcaster's message arrived — transport/CPU delay, or a clock slightly ahead | view_frames `most_recent_transform`, `tf2_monitor <src> <tgt>`, `hz /tf` | Raise the consumer's lookup tolerance (e.g. Nav2 `transform_tolerance`), pass a timeout to `lookupTransform`, publish the edge faster |
| `Lookup would require extrapolation into the past` | Requested time older than the ~10 s buffer — consumer lag or buffer under-provisioned | `tf2_monitor`, `buffer_length` in view_frames | Speed up the consumer, request fresher time, enlarge the buffer if its API allows |
| `Invalid frame ID "<f>" passed to canTransform argument target_frame - frame does not exist` | Frame name typo, link never published, or broadcaster not up yet | view_frames tree text, grep frame names | Align the name contract exactly; start the missing broadcaster |
| `Fixed Frame [map] does not exist` (visualizers) | No node owns the `map` root — mapper/lifecycle not ACTIVE | view_frames root, `ros2 lifecycle get` | Bring the map provider up (lifecycle reference) |
| `can't compare times with different time sources` | Some nodes use the ROS (sim) clock while others use system time | `ros2 param get <node> use_sim_time` across the chain | Set the clock source uniformly |
| `No clock received, using time argument instead` | Sim clock requested but publisher paused or missing | `ros2 topic echo --once /clock`, `ros2 topic hz /clock` | Resume/start the clock source |
| Pose jumps back and forth | Two parents / two broadcasters for one edge | one-parent check above, `topic info /tf -v` | Remove the duplicate publisher |

## Clock and time debugging

TF is time-travel; the clock feeding it must be single-sourced:

```bash
ros2 topic echo --once /clock          # who publishes simulation time (sim, or bag replay)
ros2 topic hz /clock                   # rate
ros2 param list --filter use_sim_time  # (where supported; otherwise param dump) — must agree across ALL nodes
```

Typical traps: simulator paused → `/tf` stamps freeze → consumers extrapolate against a dead
buffer; bag replayed without `--clock` → `use_sim_time: true` nodes starve (see
`rosbag-diagnosis.md`); mixed system/sim clocks → the "different time sources" abort above.
A leftover process from a previous session is the usual source of "old TF data" — purge before
deeper analysis (SKILL.md Step 0).

## When the tree is clean but wrong

One writer per edge, valid tree — yet lookups still oscillate: the *content* conflicts, e.g. a
localization filter fusing the same data type from two sources, so its published transform
swings between estimates. TF tools only observe what was broadcast; for fusion-semantics checks
see `lifecycle-and-parameters.md` §Fusion audit.
