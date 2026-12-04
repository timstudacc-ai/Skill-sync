# Topics: data flow debugging

Answers one question: **is data moving, at what rate, with what shape, between exactly which
endpoints?** Read this file when a topic is missing, silent, noisy, flickering, or refused.

## QoS in plain language

Quality of Service (QoS) is the per-endpoint transport contract set when a publisher or
subscriber is created. The two policies that silently break data flow:

- **Reliability** — `RELIABLE` guarantees delivery (retransmit until received); `BEST_EFFORT`
  sends once and drops. A `RELIABLE` subscriber will not match a `BEST_EFFORT` publisher at all:
  zero data, no error message.
- **Durability** — `VOLATILE` delivers only to endpoints already connected; `TRANSIENT_LOCAL`
  (latched) also re-sends the last message to late joiners (maps, saved state, `/tf_static`).
  A `TRANSIENT_LOCAL` subscriber will not match a `VOLATILE` publisher: again zero data,
  silently.

The rule that explains most silent drops: **a subscriber may ask for no more than the publisher
offers.** When the graph shows both endpoints alive but no callback fires, compare the two QoS
profiles before reading any code.

## Command map

| Command | Key flags (verify with --help per distro) | Answers |
| --- | --- | --- |
| `ros2 topic list` | `-t` show types, `-v` detail, `-c` count, `--include-hidden-topics`, `--no-daemon --spin-time N` | Does the topic exist under the expected exact name? |
| `ros2 topic find` | `<msg_type>` | Which topics carry this type — locates an unexpected rival |
| `ros2 topic type` | `<topic>` | What type does the graph advertise now |
| `ros2 topic info` | `-v/--verbose` (owners, namespaces, GIDs, full QoS per endpoint) | Who publishes/subscribes, at what QoS — the core diagnostic |
| `ros2 topic echo` | `--once`, `--qos-profile`, `--qos-reliability`, `--qos-durability`, `--qos-depth`, `--field a.b.c`, `--filter '<py>'`, `--raw`, `--csv`, `--no-arr -l N`, `--full-length`, `--flow-style` | What do the messages actually contain |
| `ros2 topic hz` | `--window N`, `--wall-time`, `-s/--use-sim-time`, `--filter` | What is the observed publish rate |
| `ros2 topic bw` | `--window N`, `-s` | Bytes/s and message size — catches bandwidth saturation |
| `ros2 topic delay` | `-s`, `-w N` | `now − header.stamp` — catches stale or wrong-clock stamps |
| `ros2 topic pub` | `-1/--once`, `-r Hz`, `-t N`, `-w N`, `--keep-alive S`, `-n <name>`, QoS flags, values with `now`/`auto` placeholders | Inject known stimulus into the pipeline |
| `ros2 interface show` | `--all-comments`; pipe form: `ros2 topic type <t> \| ros2 interface show -` | Field structure needed to write echo filters / pub payloads |

## echo pitfalls that fake "no data"

- Default subscriber profile is the `sensor_data` preset — **best effort + volatile**. For
  reliable or latched sources pass `--qos-reliability reliable --qos-durability transient_local`
  (or a matching `--qos-profile`).
- Many distros have no `--timeout` on echo: wrap it to keep probes non-blocking —
  `timeout -s INT 5 ros2 topic echo /t --once`.
- Huge arrays (point clouds, images) can look frozen because printing dominates: trim with
  `--no-arr`, `-l 10`, or select the one field you care about with `--field`.
- `--raw` dumps serialized bytes when you suspect a type/IDL or version mismatch (deserialization
  silently discards messages whose type hash the middleware refuses).

## hz / bw / delay interpretation

All three measure the **receiving** rate; the help text says so. Low numbers can mean the
publisher is slow, or that CPU, DDS buffers, network bandwidth, or QoS drops starve the tool
itself. Cross-check: `bw` big + `hz` low + topic high-rate → saturated transport, not a dead
publisher. In simulation, `hz`/`delay` use the ROS clock by default: if `/clock` is absent or
Gazebo is paused they report nothing — add `--wall-time` (or fix the clock) before concluding
the stream is dead.

## Race detection: two writers, one datum

Symptoms: value flickers between two numbers, pose jumps, filter output oscillates. A duplicate
writer is a *race* — consumers get alternating, conflicting data; nothing merges.

```bash
ros2 topic info <t> -v          # Publisher count > 1 → list shows owner node names per endpoint
ros2 topic info /tf -v          # same audit for the dynamic TF stream
ros2 topic find <msg_type>      # a rival topic name publishing the same datum somewhere else
ros2 node info <suspect_node>   # prove which node actually owns the duplicate
```

Applies to every datum, not just TF: duplicated odometry publishers on one topic, two nodes
driving the same command topic, or a stale process from a previous run (see SKILL.md Step 0)
still publishing while the new one runs.

## Type conflict: one topic, two types

Topics are strongly typed. If one node publishes `Twist` and another `TwistStamped` to the same
topic name (classic `/cmd_vel` case between Teleop and Nav2), the mismatched subscription is
refused — each side looks healthy, the consumer simply never receives anything from the rival.

```bash
ros2 topic list -t | grep cmd_vel        # two lines for one name → conflict
ros2 topic info <t>                       # Humble+: reports the conflicting offers
ros2 topic find geometry_msgs/msg/TwistStamped   # hunt the unexpected publisher
ros2 node info <publisher_node>           # confirm the interface each node declared
```

Fix by aligning the contract (remap one side, or upgrade the publisher type) — not by tuning QoS.

## Advertising but never publishing

`ros2 topic info` shows a publisher count ≥ 1, but `hz` reports 0:

1. QoS refusal (this reference, §QoS) — the endpoint exists, matches none of yours.
2. The node gates publishing on state — lifecycle not ACTIVE (see
   `lifecycle-and-parameters.md`), or a parameter (rate, enabled flag) left at its default.
3. Header timestamps: `ros2 topic delay` large/negative → data flows but with wrong clock, so
   time-gated consumers discard it (see `tf.md` for TF equivalents).

## Remap / namespace verification

Topic absent from the expected name? Ask the node what it thinks its topics are:

```bash
ros2 node list -a                    # -a includes hidden/internal nodes
ros2 node info /<node>               # real advertised names vs the launch-file intent
ros2 param dump /<node> | grep -i topic   # string parameters that configure topic names
```

Absolute names (`/foo`) bypass namespaces; relative names (`foo`) resolve under the node's
namespace — one of the most frequent causes of a publisher and subscriber that never meet.

## Failure-mode matrix

| Symptom | Most likely cause | Confirm with |
| --- | --- | --- |
| echo prints nothing, both nodes listed | QoS refusal | `topic info -v` compare profiles |
| Only late subscribers miss data | VOLATILE pub, latched expected | `topic info -v` durability column |
| Rate far below spec | CPU/bandwidth/clock | `hz --wall-time`, `bw`, `echo /clock` |
| Data present but consumer ignores it | Stale header stamps | `topic delay`, `param get <node> use_sim_time` |
| Two publishers, flickering value | Duplicate writers race | `topic info -v` count + owners |
| Healthy endpoints, zero throughput | Type conflict | `topic list -t`, `topic find <type>` |
| pub exits, nothing received | Exited before discovery | `ros2 topic pub --once -w 1 ...` |
| Topic in graph disappears/reappears | Daemon cache stale | `ros2 daemon stop && ros2 daemon start`, `--no-daemon` |
