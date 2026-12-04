# Rosbag-based offline diagnosis

When the live graph will not wait — intermittent bugs, state destroyed by restarts, or the need
to reason about exact message sequences — capture the data with `ros2 bag` and debug it
deterministically. Record is also the *first* action for intermittent failures when restarting
is otherwise the top remedy (SKILL.md Step 0): capture before you destroy the evidence.

## Record the smallest useful bag

```bash
ros2 bag record -o /tmp/dbg_<date> <topic1> <topic2>
ros2 bag record --all --exclude '/point_cloud.*|/image.*' -o /tmp/dbg_all   # exclude heavy streams
ros2 bag record --regex '/(odom|tf|cmd_vel).*' -o /tmp/dbg_subset
```

Flags that matter for *diagnosis* (verify availability per distro with `--help`):

| Flag | Why a debugger needs it |
| --- | --- |
| `--qos-profile-overrides-path <yaml>` | The recorder subscribes like any client — it silently records nothing from `TRANSIENT_LOCAL` maps, sensor `BEST_EFFORT` streams, etc., unless you override QoS per topic. Empty topic in a fresh bag is a QoS story, not a data story |
| `--include-unpublished-topics` | Subscribes to topics with *no current publisher* — if it shows up later, you proved the publisher was missing at record time |
| `--snapshot-mode` | Ring buffer: nothing written until you call the `/rosbag2_recorder/snapshot` service, then recent seconds flush to disk — perfect for "it happened once and the moment is gone" |
| `--start-paused`, `-p polling-interval`, `--no-discovery` | Control *when* recording starts and whether late topics are picked up |
| `-b max-size` / `-d max-duration` | Split bags; also caps disk damage from `--all` |
| `-s <storage>` | Plugin availability differs per install (`sqlite3` everywhere; `mcap` only where the plugin is installed) — check `ros2 bag record --help` for the list |
| `--use-sim-time` | Stamps the bag with sim clock — but writes nothing until `/clock` arrives; combined with a paused sim it looks like a broken recorder |

Record the diagnostic trio together whenever reproducible: the suspect data topic(s), `/tf`,
`/tf_static`, and `/clock` — replay needs all three for stateful consumers to behave.

## Inspect what was actually flowing

```bash
ros2 bag info /tmp/dbg_<date>
```

Per-topic message counts and duration prove *flow*, not just existence — `Count: 0` on a topic
that "exists" in the live graph means the publisher advertised but never sent, or QoS refused
matching. Counts vs duration gives real rates when live `hz` was inconclusive.

## Replay as a deterministic test bench

```bash
ros2 bag play /tmp/dbg_<date> --clock            # publishes /clock — REQUIRED for use_sim_time nodes
ros2 bag play --clock -r 0.2 /tmp/dbg_<date>     # slow motion
ros2 bag play --clock -p /tmp/dbg_<date>         # start paused; step with keyboard
ros2 bag play --clock --start-offset 42 <bag>    # jump to the moment of interest
ros2 bag play --clock --topics /tf --remap /cmd_vel:=/debug/cmd_vel <bag>
```

- **`--clock` is the classic trap**: replaying for a sim-time-configured consumer stack without
  it leaves every node waiting for time — indistinguishable from "no data".
- `--remap` feeds a recorded stream into a *live* graph without stopping it — A/B test one
  input (e.g. swap the recorded odometry source to see which one the filter prefers to obey).
- Keyboard stepping (`-p`, then space/arrows) lets a human inspect message-by-message; disable
  with `--disable-keyboard-controls` in scripted/headless runs.
- `--qos-profile-overrides-path` re-offers recorded latched topics the way the original publisher
  did.

## The offline loop

1. Reproduce live with recording (`--snapshot-mode` if the trigger is unpredictable).
2. `ros2 bag info` — which topics actually carried data, at what count/rate.
3. Restart cleanly (kill stale processes), play with `--clock`, and probe the replay with the
   ordinary tools: `ros2 topic echo` on suspects, `ros2 topic hz`, `ros2 run tf2_ros tf2_echo
   -t <seconds> <src> <tgt>` to evaluate the TF tree *at the exact failure timestamp*.
4. If the bug reproduces against replay, the problem is data or config, not runtime environment —
   iterate without the simulator running.

## Limits of bag diagnosis

- Bags store broadcast transforms, not the TF buffer state: late static transforms are present
  only if they were recorded (record `/tf_static` explicitly).
- Header timestamps inside messages survive replay, but *inter-arrival* timing is reconstructed
  from playback rate — measured latency on replay (`ros2 topic delay`) is about the data, not the
  original transport.
- Custom message definitions must match on record and play machines; incompatible definitions
  produce the same silent-empty behavior as QoS refusal — verify `ros2 bag info` type strings.
