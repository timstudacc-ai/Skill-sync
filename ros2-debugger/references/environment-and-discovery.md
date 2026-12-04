# Environment and discovery debugging

Answers: **why can endpoint A not see endpoint B?** If two ROS 2 programs cannot discover each
other, no amount of topic/TF analysis matters — the graph they each see is different. DDS
(Data Distribution Service — the transport layer under ROS 2) builds membership from multicast
broadcasts plus environment configuration, so the whole failure class lives in a handful of
settings.

## The variables that split a graph

| Variable | Effect | Trap |
| --- | --- | --- |
| `ROS_DOMAIN_ID` | Isolates entire networks from each other via port offsets | One shell/container left at default 0 while the stack uses N → each side looks dead to the other |
| `ROS_AUTOMATIC_DISCOVERY_RANGE` (`LOCALHOST`, `SUBNET`, `OFF`) + `ROS_STATIC_PEERS` | How far peers are searched | `LOCALHOST` silently ignores remote machines/containers on a bridge network; the older `ROS_LOCALHOST_ONLY=1` is the same idea and still sneaks into shell profiles |
| `RMW_IMPLEMENTATION` | Which DDS vendor (Fast DDS, Cyclone, …) | Different RMWs on two machines never discover each other at all |
| Middleware profile files (e.g. `FASTRTPS_DEFAULT_PROFILES_FILE`, `CYCLONEDDS_URI`) | Discovery server mode, interface binding, socket buffers | Discovery-server or single-interface modes restrict normal multicast introspection; CLI tools may need `--no-daemon` |
| Daemon + user/session | The ros2 daemon caches a graph for one environment | Daemon started before you exported your variables keeps answering from the old view — `ros2 daemon stop && ros2 daemon start` after every environment change |
| `~/.ros/log` (per user/host) | Where persisted launch logs live | Inside a container the container's home holds them — check there before declaring logs missing |

**First move for any cross-shell invisibility:** print both sides' views and diff —

```bash
env | grep -iE '^(ROS|RMW|CYCLONEDDS|FASTRTPS)' 
```

Any difference in `ROS_DOMAIN_ID`, range, or RMW *is* the bug.

## Containers and machine namespaces

- DDS discovery relies on UDP multicast/broadcast. A container on a **bridged** Docker network
  NATs and fragments that traffic: peers on the host or LAN may vanish even though ROS
  configuration is identical. `--network host` (Linux) is the normal fix; verify with
  `docker inspect -f '{{.HostConfig.NetworkMode}}' <name>`.
- A container and a host are separate network namespaces: `localhost`/`LOCALHOST` discovery never
  crosses the boundary. To debug host↔container ROS traffic, both sides must share a real
  network path (host networking or routed peers).
- Reboots/session changes reset display and group memberships (X11 GUI launch fails inside
  containers until re-granted) and recreate bind mounts — containerized stacks must be started
  fresh after reboot, not merely re-exec'd into.

## Cross-host verification ladder (host ↔ remote board)

Run each level; stop where it fails. Every level is pure CLI.

1. **IP reachability:** `ping <peer>` — no IP path, no ROS path.
2. **Multicast path:** `ros2 doctor hello` on one side (it publishes `/canyouhearme`-style
   traffic and prints a summary table of peers discovered; flags: `-t <topic>`, `-ep`/`-pp`
   emit/print periods, `--ttl N` to span routers, `-1/--once` for a single probe). Absent peers
   in the table = multicast blocked.
3. **Raw UDP multicast:** `ros2 multicast send` / `ros2 multicast receive` — isolates the
   discovery transport itself from ROS graph logic.
4. **Firewall/port math:** DDS derives UDP/TCP ports from the domain id (base ports ~7400+);
   a host firewall that passed domain 0 tests can still block another domain's range.
5. **Version/wire compatibility:** two machines may discover each other yet fail to exchange
   *usable* data when custom message packages differ (same package name, incompatible message
   definitions). The symptom is a matched endpoint pair with zero parsed output. Check shared
   packages' versions on both sides, and inspect with `ros2 topic echo --raw` — bytes arriving
   while typed echo stays silent means exactly this.

## Simulation clock environment

A sim (Gazebo or equivalent) is the clock source for `use_sim_time: true` nodes:

```bash
ros2 topic echo --once /clock
ros2 topic hz --window 10 /clock
ros2 param list --filter use_sim_time      # (or per-node param get) — every node must agree
```

Paused sim → frozen `/clock` → TF extrapolation storms and "no clock received" warnings across
the stack. A leftover sim process from a previous session publishes a *second* clock/TF source —
purge stale processes (SKILL.md Step 0) before any environment-level conclusion.

## Stale-process and ghost-endpoint hygiene

```bash
pgrep -af 'gzserver|gzclient|rviz2|ros2 launch|ros2 run'
```

Old endpoints from previous runs keep their graph registrations (visible in `topic info -v` as
extra publishers) until their process dies. If a topic mysteriously has two publishers with
diverging data, one owner is often a zombie — match node names from `topic info -v` against
`ps`.

## Failure-mode table

| Symptom | Likely cause | Confirm |
| --- | --- | --- |
| Works in terminal A, invisible in B | env variable difference | diff `env | grep ROS` |
| Nothing discovered after container restart | daemon cache / stale env | `daemon stop/start`, `--no-daemon` |
| Host sees peers, container does not | bridged network NATs multicast | inspect network mode, `doctor hello` on both sides |
| Two machines discover, still no data | RMW mismatch or message-definition version skew | `param/rmw compare`, `echo --raw` |
| Random robots/poses from nowhere | foreign peer on same LAN with same domain id | `node list -a`, unexpected namespaces; restrict discovery range |
| Whole stack freezes with TF errors | `/clock` stopped (paused sim / dead clock source) | `hz /clock` |
| Duplicate publishers nobody launched | zombie processes from previous runs | `ps` vs `topic info -v` owners |
