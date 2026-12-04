# Nav2 Tuning Cheatsheet — Slow Legged Robots

Annotated reference blocks. Values target a walking robot at ~0.2 m/s / ~0.22 rad/s with a
non-circular legged footprint of ~1.0 m × 0.9 m (circumscribed radius ~0.6 m, inscribed ~0.3 m).
Scale numbers proportionally for a different robot; keep the *relationships* intact.

## Contents
- Controller (RPP, with/without rotation shim)
- Planner (NavFn vs Smac2D)
- Costmaps (local + global, inflation quick-math, pointcloud/ground layer)
- Velocity smoother, collision monitor, behavior server
- Frequency cheat table

## Controller

Option A — RPP native rotate-to-heading (simplest, one plugin):

```yaml
controller_server:
  ros__parameters:
    controller_plugins: ["FollowPath"]
    FollowPath:
      plugin: "nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController"
      desired_linear_vel: 0.2           # = gait forward speed; higher => saturation + slip
      lookahead_dist: 0.4               # keep ~2x velocity; >0.6 m cuts corners at 0.2 m/s
      min_lookahead_dist: 0.3
      max_lookahead_dist: 0.6
      use_velocity_scaled_lookahead_dist: true
      lookahead_time: 1.5               # v*lookahead_time must fit inside local costmap
      use_rotate_to_heading: true       # in-place rotation for large heading errors
      rotate_to_heading_min_angle: 0.785
      rotate_to_heading_angular_vel: 0.2  # = gait turn rate, NOT the 1.8 default
      max_angular_accel: 0.5
      allow_reversing: false            # walking robots usually cannot back up cleanly
      use_regulated_linear_velocity_scaling: true
      regulated_linear_scaling_min_radius: 0.9
      regulated_linear_scaling_min_speed: 0.05  # default 0.25 > 0.2 max speed => regulation does nothing
      use_collision_detection: true
      max_allowed_time_to_collision_up_to_carrot: 1.0
      transform_tolerance: 0.1          # < sensor/TF latency, > jitter
```

Option B — Rotation shim wrapping any primary controller (needed for DWB/TEB; redundant with RPP
native rotation):

```yaml
    FollowPath:
      plugin: "nav2_rotation_shim_controller::RotationShimController"
      primary_controller: "nav2_regulated_pure_pursuit_controller::RegulatedPurePursuitController"
      angular_dist_threshold: 0.785     # rotate first when initial heading error > 45 deg
      forward_sampling_distance: 0.5
      angular_disengage_threshold: 0.3925  # stop rotating at ~22 deg — leaves hysteresis margin
      rotate_to_heading_angular_vel: 0.25
      max_angular_accel: 0.5
      max_cost_threshold: 254           # 0 disables rotation in inflation: keep, walkers shouldn't spin into obstacles
      rotate_to_goal_heading: false     # true adds a final in-place turn; costs goal time
```

Why `angular_disengage_threshold` must be well below `angular_dist_threshold`: the shim would
otherwise oscillate around the engage boundary (rotate → overshoot → re-engage).

## Planner

```yaml
planner_server:
  ros__parameters:
    expected_planner_frequency: 1.0     # replan idle rate; 0 = replan only on request
    costmap_update_timeout: 1.0
    planner_plugins: ["GridBased"]
    GridBased:
      plugin: "nav2_navfn_planner/NavfnPlanner"   # open-space default
      tolerance: 0.125                  # how close to goal before declaring failure
```

Corridor/maze worlds — swap to (same `GridBased` key):

```yaml
      plugin: "nav2_smac_planner/SmacPlanner2D"
      downsample_costmap: false
      allow_unknown: true
      max_iterations: 1000000
      max_on_approach_iterations: 1000
      cost_travel_multiplier: 2.0       # path-centering strength in corridors
```

SmacPlannerHybrid (Dubins/Reeds-Shepp arcs) only makes sense for a robot with a minimum turning
radius — a walker that rotates in place is over-constrained by it; Lattice is the option when gait
feasibility (forward-only arcs) must be encoded.

## Costmaps

Quick-math for a footprint with circumscribed radius R_c ≈ 0.6 m:
- inscribed radius → automatic lethal zone, never tunable
- `inflation_radius`: 1.2–1.6 × R_c ≈ 0.7–1.0 m. Below R_c: no clearance gradient where the robot
  drives. Above corridor width / 2: zones overlap, map reads fully blocked.
- `cost_scaling_factor` 1.5–3.0: cost decays as `e^{-k·d}`; k=1.5 keeps ~50% cost at ~0.5 m, k=5
  makes the field effectively binary and planners hug obstacles or fail to center.

```yaml
local_costmap:
  local_costmap:
    ros__parameters:
      global_frame: odom
      robot_base_frame: base_link
      update_frequency: 10.0
      publish_frequency: 5.0
      rolling_window: true
      width: 3
      height: 3
      resolution: 0.2                   # coarse OK for local: footprint spans >10 cells
      footprint: "[[...polygon...]]"    # must equal global costmap + collision_monitor string
      plugins: ["ground_layer", "inflation_layer"]
      inflation_layer:
        plugin: "nav2_costmap_2d::InflationLayer"
        inflation_radius: 1.0
        cost_scaling_factor: 1.5
      ground_layer:                     # ground-segmentation style custom layer, see below
        ...
```

```yaml
global_costmap:
  global_costmap:
    ros__parameters:
      global_frame: map
      robot_base_frame: base_link
      update_frequency: 1.0
      publish_frequency: 1.0
      resolution: 0.05
      track_unknown_space: false        # true + planner allow_unknown=true: plan across unexplored
      rolling_window: true
      width: 10
      height: 10
      footprint: "[[...identical polygon...]]"
      plugins: ["ground_layer", "inflation_layer"]   # SAME plugin set as local — verify line by line
```

Ground-segmentation / custom pointcloud layer — the knobs that decide "is this terrain or obstacle":

```yaml
      ground_layer:
        plugin: "ground_consistency_layer::GroundConsistencyLayer"  # name varies by implementation
        ground_points_topic: /ground_segmentation/ground_points
        nonground_points_topic: /ground_segmentation/obstacle_points
        min_clearance: 0.03             # obstacles shorter than step height = traversable
        robot_height: 0.47              # sensor/belly height used for clearance logic
        ground_inc: 1.0                 # evidence added per hit; ratios matter more than absolutes
        nonground_inc: 1.5
        ground_decay: 0.20              # faster decay => map forgets; slow decay => stale obstacles latch
        nonground_decay: 0.93
        nonground_occ_thresh: 6.0       # hits before a cell turns lethal; lower = twitchier map
        max_data_range: 10.0            # must match sensor, not ambition
```

Standard obstacle layer, if used instead:
`obstacle_max_range` (mark distance) must be **<** `raytrace_max_range` (clear distance), or marks
never fade. `observation_sources` names must match their sub-blocks like `*_plugins` lists.

## Velocity smoother / collision monitor / behaviors

```yaml
velocity_smoother:
  ros__parameters:
    smoothing_frequency: 20.0           # >= controller_frequency
    feedback: OPEN_LOOP                 # CLOSED_LOOP needs clean low-latency odom; legged sway => oscillation
    max_velocity: [0.2, 0.0, 0.25]      # >= controller outputs: [vx, vy, wz]
    min_velocity: [-0.2, 0.0, -0.25]
    max_accel: [0.3, 0.0, 0.5]
    max_decel: [-0.3, 0.0, -0.5]        # must be signed negative
```

```yaml
collision_monitor:
  ros__parameters:
    cmd_vel_in_topic: cmd_vel_smoothed   # == velocity_smoother output topic
    cmd_vel_out_topic: cmd_vel           # == what the base/gait node subscribes
    polygons: ["RobotFootprint"]
    RobotFootprint:
      type: polygon
      action_type: stop
      points: "[[...identical footprint polygon...]]"
    observation_sources: ["pointcloud"]
    pointcloud:
      min_height: 0.1                  # below: drive over it
      max_height: 1.5                  # above: ignore (ceiling, gantry)
```

```yaml
behavior_server:
  ros__parameters:
    behavior_plugins: ["spin", "backup", "wait", "drive_on_heading"]
    cycle_frequency: 10.0
    simulate_ahead_time: 2.0
    max_rotational_vel: 0.25           # = gait turn rate
    min_rotational_vel: 0.1            # above gait capability => spin fails instantly
    rotational_acc_lim: 0.5
```

## Frequency cheat table

| Node / layer | Walking-robot value | Why |
| --- | --- | --- |
| controller_frequency | 20 Hz | gait trackers lag beyond this |
| local costmap update/publish | 10/5 Hz | reaction time vs CPU |
| global costmap update/publish | 1/1 Hz | static map changes slowly |
| expected_planner_frequency | 1 Hz | 0.2 m per replan at walking speed |
| velocity_smoother | 20 Hz | ≥ controller |
| behavior cycle_frequency | 10 Hz | default fine |
| ekf frequency | 30 Hz | ≥ sensor rates |
