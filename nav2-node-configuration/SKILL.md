---
name: nav2-node-configuration
description: Author, review, and debug NAV2/ROS2 node parameter YAML files and the launch wiring that feeds them. Covers the one-yaml-per-node layout, the exact node-name key rule, robot-profile config override conventions, plugin declaration lists, costmap and inflation tuning for slow legged robots, and symptom-first debugging (robot refuses to move, oscillates, never reaches goal, costmap all inflated, TF extrapolation errors). Use whenever the user touches Nav2 parameter files (nav2_params.yaml or similar), ekf/slam/odometry param files, costmap plugins, controller/planner/behavior-server/velocity-smoother settings, params_file merge order in launch files, or asks "why doesn't my parameter apply / why won't the robot move", even if they don't say "configuration".
---

# NAV2 / ROS2 Node Configuration

Parameter YAML files are the biggest source of silent failure in a Nav2 stack: Nav2 nodes
**do not error** when a parameter name or top-level key is wrong — the value is simply ignored and
the default stays active. This skill exists so every edit to a config file lands, and so tuning
follows the physics of a slow (~0.2 m/s) legged robot instead of wheeled-robot defaults.

Plain-language terms used below:
- **parameter file (params file)**: YAML giving per-node settings, loaded with `parameters=[...]` in a launch file.
- **node name key**: the top-level YAML key selecting which node receives a block of parameters.
- **inflation layer**: costmap plugin that paints a soft "danger gradient" around obstacles so planners keep clearance.
- **inscribed radius**: distance from robot center to the *closest* footprint edge (inside it, cost is lethal by definition). **Circumscribed radius**: distance to the *farthest* footprint vertex.

## 1. File layout conventions

Each Nav2 core node gets its **own top-level key** matching its **runtime node name**, with a single
child `ros__parameters`:

```yaml
controller_server:
  ros__parameters:
    use_sim_time: True
    controller_plugins: ["FollowPath"]
    FollowPath:
      plugin: "nav2_rotation_shim_controller::RotationShimController"
      primary_controller: "nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController"
      desired_linear_vel: 0.2
```

Why it must be this shape: the ROS2 parameter-file loader maps each top-level key to a node by
name. A key that does not match any running node is dropped with zero diagnostics. A block written
under `lifecycle_manager:` never applies if the node actually runs as `lifecycle_manager_navigation`
— the override is invisible until checked with `ros2 param get`. Before writing a key, confirm the
name with `ros2 node list`; it must match exactly (namespace included).

Costmap blocks are the exception to one-key-per-node: they nest **node name → component name**
because the costmap runs as a lifecycle component inside its server:

```yaml
local_costmap:
  local_costmap:
    ros__parameters: ...
```

Plugin selection is always a **declaration list + matching sub-block**:

```yaml
planner_plugins: ["GridBased"]
GridBased:
  plugin: nav2_navfn_planner/NavfnPlanner
```

The list is what instantiates the plugin; a sub-block without its name in the list does nothing,
and a name in the list without a sub-block runs on defaults. Both halves must be edited together.

## 2. Config organization and override mechanics

A common repo layout is a generic baseline config plus robot-specific variants (suffix per robot,
selected at launch). Two properties of this pattern bite:

- The robot-specific file is usually a **complete copy, not a patch** — a fix made to the baseline
  silently never reaches the robot unless it is re-applied to the variant. When behavior differs
  between robot profiles, diff their config files first.
- If a launcher resolves the variant by "use `<name>_robot.yaml` if it exists, else baseline", then
  creating a variant file **detaches** that subsystem from all future baseline improvements.

Precedence rules inside a `parameters=[...]` list (later wins **per parameter**, not per file):

1. Node defaults (compiled in)
2. YAML files, left to right
3. Inline dicts after the YAML — e.g. `{"use_sim_time": use_sim_time, "publish_tf": False}` — these beat the YAML and are the correct place for values a launch argument must control
4. CLI `--ros-args -p` (highest)

When including Nav2 bringup launch files, pass your file via their `params_file` argument. Bringup
appends it after its own defaults, so your file wins — but bringup's baseline block is still merged
underneath, so any node you forget to fully define keeps bringup's values rather than failing
visibly.

## 3. Legged-robot defaults (what "common sense" means at 0.2 m/s)

Full annotated parameter blocks: `references/tuning-cheatsheet.md`. The rules that actually prevent
mis-tuning:

**Controller.** RPP (Regulated Pure Pursuit) is the sane default for walking robots: exact path
following, speed regulated by curvature. Rotation in place: either RPP's native
`use_rotate_to_heading: true` **or** wrap the primary controller in `RotationShimController` —
using both is redundant, using neither on a non-holonomic walker produces wide arcs into obstacles.
Set the shim's `rotate_to_heading_angular_vel` to the gait's real turn rate (~0.2–0.25 rad/s), not
Nav2's 1.8 rad/s default: the default assumes wheels; commands above gait capacity become
saturation and heading drift.

**Planner.** NavFn is fine for open spaces; SmacPlanner2D is the better default when corridors
matter (cost-aware, keeps paths centered, still fast). At 0.2 m/s a replanning rate of ~1 Hz is
plenty — the robot advances 0.2 m per replan; higher rates only burn embedded CPU.

**Footprint.** Use the polygon, not `robot_radius`, whenever the robot is non-circular (legged
stance). The same polygon string must appear **identically** in every place it is referenced:
local costmap, global costmap, collision_monitor polygons. A footprint edit is a
find-and-replace-across-the-file operation; a stale copy in one block means collision checking and
path planning disagree about the robot's shape.

**Inflation.** `inflation_radius` must exceed the circumscribed radius (typical legged values 0.7–1.0 m
vs Nav2's 0.55 m default). Keep `cost_scaling_factor` in the 1.0–3.0 range: a high factor (≥5)
crashes costs to zero right at the inflation edge, removing the gradient planners use to stay
centered in corridors; too large a radius makes opposing inflation zones overlap so every corridor
reads as blocked. If RPP's `use_cost_regulated_linear_velocity_scaling` is enabled, RPP's
`inflation_cost_scaling_factor` must equal the costmap's `cost_scaling_factor` exactly and
`cost_scaling_dist ≤ inflation_radius` — otherwise speed regulation misreads distances and the
robot brakes unpredictably.

**Costmap split.** Local: rolling window sized to cover the controller's prediction distance
(`v × lookahead_time` plus stopping margin, ~3×3 m at walking speed), fast updates (5–10 Hz),
resolution fine enough that the footprint spans several cells. Global: static/large window, ~1 Hz.
If the prediction horizon exceeds half the local window, candidate trajectories project off the map
and every path is rejected.

**Custom sensing layers must exist in BOTH costmaps.** Local and global `plugins:` lists are
independent. A ground-segmentation/pointcloud layer wired only into the local costmap leaves the
global costmap blind to (or polluted by) the same terrain — a documented real failure mode:
ground-consistency enabled locally but absent globally made the robot refuse to move at all,
because the global planner routed on stale/unknown cells while the local controller kept rejecting
paths into terrain the global map didn't know about. If a plugin block, its topics, or its
thresholds differ between the two costmaps, treat it as a bug unless there is a stated reason.

**Velocity pipeline.** Chain order: controller → velocity_smoother → collision_monitor → base/gait
node. The smoother's `max_velocity`/`max_accel` must be **≥** the controller's limits — smaller
limits clip commands and silently degrade tracking with no error. Use `feedback: OPEN_LOOP` for
legged robots: their odometry carries gait-sway ripple, and closed-loop smoothing chases that
ripple into oscillation. Keep behavior_server's `min_rotational_vel` at or below the gait's real
turn rate, or spin fails on its first tick.

**TF contract.** One publisher per TF edge, enforced across config files, not just code:
`odom → base_link(-footprint)` from exactly one EKF node; `map → odom` from either an EKF or SLAM —
never both, switched via `publish_tf` and a `/tf` remap in launch. `use_sim_time: True` must appear
in **every** node block; one node left on wall clock produces continuous "Lookup would require
extrapolation into the future" errors.

## 4. Symptom-first debugging table

| Symptom | Check in this order |
| --- | --- |
| Robot refuses to move / planner fails instantly | Start or goal inside lethal/inflated cost (shrink inflation radius, check footprint); **costmap plugin lists differ between local and global** (a sensing layer present in only one); global costmap navigating on unknown/stale cells (`track_unknown_space`, `allow_unknown`) |
| Parameter edit has no effect | Node-name key vs `ros2 node list`; costmap double-nesting (`node/component/ros__parameters`); plugin name missing from its `*_plugins` declaration list; a file later in `parameters=[...]` overwriting it; inline dict or `-p` shadowing it; robot-specific variant file shadowing the baseline you edited |
| Robot oscillates / wiggles | Lookahead too short (<~1 m walking); obstacle-critic weight vs path-align (DWB/MPPI); velocity_smoother in CLOSED_LOOP on swaying odometry; inflation gradient too steep |
| Never reaches goal / spins at goal | `xy/yaw_goal_tolerance` tighter than odometry noise (≥0.15 for legged); `stateful: true` goal checker re-failing after the final in-place rotation; `min_approach_linear_velocity` below gait stall speed |
| Costmap mostly inflated, no path | `inflation_radius` wider than the corridor so zones overlap; `raytrace_max_range ≤ obstacle_max_range` so marks never clear; pointcloud layer decay/threshold params latching terrain noise as lethal |
| TF extrapolation errors | `use_sim_time` missing from one node block; duplicate publisher on one TF edge (check every ekf/slam yaml's `publish_tf`); `transform_tolerance` smaller than sensor latency |
| Collision monitor kills motion | Its polygon stale vs costmap footprint; `cmd_vel_in_topic`/`cmd_vel_out_topic` not matching the actual pipeline chain |

Verify at runtime instead of guessing — the YAML says what you meant, the node says what it got:

```bash
ros2 param get /controller_server FollowPath.desired_linear_vel
ros2 param list /local_costmap | grep -i inflation
ros2 node info /collision_monitor | grep cmd_vel
```

## 5. Editing checklist

1. Confirm the exact runtime node name (`ros2 node list`) before writing a top-level key.
2. Edit **both** costmap blocks and every footprint copy together; diff local vs global `plugins:` lists line by line.
3. After changing a plugin parameter, confirm its name is in the parent `*_plugins` list.
4. If robot-specific config variants exist, sync them with the baseline or record why they diverge.
5. Keep the limits triangle consistent: gait capability ≥ controller limits ≤ velocity_smoother limits; behavior speeds ≤ gait turn rate.
6. `use_sim_time` present in every node block.
7. After relaunch, spot-check two or three critical parameters with `ros2 param get` — a silently-ignored parameter is the default failure mode of this file format.
