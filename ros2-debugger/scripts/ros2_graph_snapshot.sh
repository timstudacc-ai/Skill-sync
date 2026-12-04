#!/usr/bin/env bash
set -u

OUTDIR="${1:-/tmp/ros2_snapshot_$(date +%Y%m%d_%H%M%S)}"
TMO="${SNAPSHOT_TIMEOUT:-8}"
KEY_TOPICS_DEFAULT="/tf /tf_static /clock /odom /cmd_vel /scan"
KEY_TOPICS="${KEY_TOPICS:-$KEY_TOPICS_DEFAULT}"

mkdir -p "$OUTDIR/nodes" "$OUTDIR/params" "$OUTDIR/topics" "$OUTDIR/nodeinfo"

probe() {
  local label="$1"; shift
  {
    echo "===== $label :: $* ====="
    timeout -s INT "$TMO" "$@" 2>&1 || echo "[probe ended non-zero or timed out: $*]"
    echo
  }
}

{
  echo "===== date ====="; date -u +%FT%TZ
  echo "===== hostname/uname ====="; hostname; uname -a
  echo "===== ros/rmw env ====="; env | grep -iE '^(ROS|RMW|CYCLONEDDS|FASTRTPS|ZENOH)' | sort
  echo "===== ros2 version hint ====="; command -v ros2 || echo "ros2 CLI not found in PATH"
} > "$OUTDIR/00_env.txt" 2>&1

probe "daemon status" ros2 daemon status > "$OUTDIR/01_daemon.txt" 2>&1
probe "node list (all)" ros2 node list -a > "$OUTDIR/02_nodes.txt" 2>&1
probe "topic list (types)" ros2 topic list -t > "$OUTDIR/03_topics.txt" 2>&1
probe "lifecycle get" ros2 lifecycle get > "$OUTDIR/04_lifecycle.txt" 2>&1
probe "action list" ros2 action list -t > "$OUTDIR/05_actions.txt" 2>&1
probe "service list" ros2 service list -t > "$OUTDIR/06_services.txt" 2>&1

mapfile -t NODES < <(grep -E '^/' "$OUTDIR/02_nodes.txt" 2>/dev/null | head -40)
for n in "${NODES[@]}"; do
  safe="${n//\//_}"
  probe "node info $n" ros2 node info "$n" > "$OUTDIR/nodeinfo/${safe}.txt" 2>&1
done

mapfile -t PARAM_NODES < <(printf '%s\n' "${NODES[@]}" | grep -vE '/(parameter|ros2)' | head -40)
for n in "${PARAM_NODES[@]}"; do
  safe="${n//\//_}"
  timeout -s INT "$TMO" ros2 param dump "$n" > "$OUTDIR/params/${safe}.yaml" 2>&1 \
    || echo "[param dump failed: $n]" >> "$OUTDIR/params/FAILED.txt"
done

for t in $KEY_TOPICS; do
  safe="${t//\//_}"
  probe "topic info $t" ros2 topic info "$t" -v > "$OUTDIR/topics/${safe}.info.txt" 2>&1
  probe "hz $t" ros2 topic hz --window 30 "$t" > "$OUTDIR/topics/${safe}.hz.txt" 2>&1
  if [ "$t" = "/tf_static" ]; then
    probe "echo $t" ros2 topic echo "$t" --once --qos-durability transient_local \
      > "$OUTDIR/topics/${safe}.echo.txt" 2>&1
  else
    probe "echo $t" ros2 topic echo "$t" --once > "$OUTDIR/topics/${safe}.echo.txt" 2>&1
  fi
  probe "delay $t" ros2 topic delay "$t" > "$OUTDIR/topics/${safe}.delay.txt" 2>&1
done

{
  echo "===== view_frames tree (text) ====="
  TFRAW="$(timeout -s INT $((TMO + 10)) ros2 run tf2_tools view_frames --wait-time 5 2>&1 || true)"
  echo "$TFRAW" | grep -oP 'frame_yaml="\K[^"]*' | sed 's/\\n/\n/g'
  if ! echo "$TFRAW" | grep -q 'frame_yaml'; then
    echo "[view_frames produced no frame_yaml; raw output below]"
    echo "$TFRAW"
  fi
} > "$OUTDIR/07_tf_tree.txt" 2>&1

{
  echo "===== duplicate child frames (>1 entry) ====="
  grep -E '^[A-Za-z0-9_/.-]+: $' "$OUTDIR/07_tf_tree.txt" | cut -d: -f1 | sort | uniq -d
  echo "===== orphan/missing root check: all parents referenced ====="
  grep -E "^\s+parent: " "$OUTDIR/07_tf_tree.txt" | sed "s/.*parent: '\([^']*\)'.*/\1/" | sort -u
  echo "===== frame keys ====="
  grep -E '^[A-Za-z0-9_/.-]+: $' "$OUTDIR/07_tf_tree.txt" | cut -d: -f1 | sort
  echo "===== stale edges (most_recent_transform vs oldest/rate) ====="
  grep -B1 -A4 'most_recent_transform: 0.000000' "$OUTDIR/07_tf_tree.txt" | head -60
} > "$OUTDIR/08_tf_analysis.txt" 2>&1

probe "doctor (failed checks only)" ros2 doctor --report-failed > "$OUTDIR/09_doctor.txt" 2>&1

{
  echo "ROS 2 graph snapshot :: $OUTDIR"
  echo "nodes: $(grep -cE '^/' "$OUTDIR/02_nodes.txt" 2>/dev/null || echo 0)"
  echo "topics: $(grep -cE '^/' "$OUTDIR/03_topics.txt" 2>/dev/null || echo 0)"
  echo "key topics probed: $KEY_TOPICS"
  echo
  echo "checklist — open these first on an anomaly:"
  echo " 02_nodes.txt      node missing from graph?"
  echo " 03_topics.txt     topic name/type mismatch?"
  echo " topics/*.info.txt publisher count>1 or QoS mismatch?"
  echo " 04_lifecycle.txt  managed node not active?"
  echo " 07_tf_tree.txt    frame has >1 parent / stale edge / no root?"
  echo " params/*.yaml     live values differ from config?"
  echo " 09_doctor.txt     system-wide QoS/network warnings?"
  echo
  ls -R "$OUTDIR"
} > "$OUTDIR/SUMMARY.txt" 2>&1

cat "$OUTDIR/SUMMARY.txt"