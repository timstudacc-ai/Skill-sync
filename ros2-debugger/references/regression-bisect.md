# Degradation triage with version control (culprit-commit search)

Situation: the stack worked at a known-good commit, some features were committed since, and
now the simulation is broken. Goal: identify the exact commit that introduced the regression.

Two search strategies exist. Choosing them is not taste — it is decided by four gates below.
Binary search is real and built into git (`git bisect run`), but it inherits assumptions that
simulation failures routinely violate.

## Strategy in one view

| | Binary search (`git bisect`) | Linear review + targeted test |
| --- | --- | --- |
| Cost | ~log2(N) full test cycles (build + sim + teardown each) | ~N diff reads + 1–3 targeted sim tests |
| Needs | deterministic repro + scripted pass/fail + clean worktrees | readable diffs in the symptom's area |
| Fails silently when | a verdict is wrong (flaky run) — the answer is then garbage, not "uncertain" | suspect ranking is wrong — costs a few extra tests, never lies |
| Wins when | N large (≥ ~30 commits), diffs huge, repro + test are solid | N small (~≤ 15–20), config/launch-heavy history |

For ~10 commits of launch/YAML/Python changes, prefer review-first. Reserve bisect for long
history or generated/large diffs you cannot read productively.

## Gate 0 — re-baseline (before searching anything)

Test the **known-good commit itself, in an isolated copy**:

```bash
git worktree add /tmp/rebaseline <good-sha>
cd /tmp/rebaseline && git submodule update --init --recursive
# build if needed, run the same scenario there
```

- Good commit reproduces the bug → it is NOT a code regression: stale processes from a previous
  run, dependency/system change, host state, or a wrong memory of "good". Go back to
  `environment-and-discovery.md` Step-0 hygiene. No history search.
- Good commit works, HEAD fails → continue.

This costs one test cycle and prevents the classic disaster of bisecting for two hours toward a
bug that never lived in the commits. `git worktree` = a second checkout of the same repo sharing
history, so your real tree (and any running stack) stays untouched — never `git checkout` inside
the user's active working tree during this kind of search.

## Gate 1 — reproducibility

Run the failing scenario at HEAD **3 times** with full teardown between runs (kill the sim and
every stack process; see SKILL.md Step 0).

- 3/3 fail → proceed.
- Mixed results → bisect is invalid: binary search turns one flaky false-negative into a
  *confidently wrong* culprit. Options: raise the scenario's determinism (fixed spawn pose,
  headless, higher `timeout` margins, recorded-input replay via `rosbag-diagnosis.md`), or use
  review-first, which degrades gracefully with flakiness.

## Gate 2 — mechanical verdict

`git bisect run` accepts only exit codes. Encode "simulation works" as a script that builds,
launches, checks, tears down, and returns 0/1. Checks must be ros2-CLI facts, not impressions —
examples for a navigation sim:

```bash
timeout -s INT 10 ros2 run tf2_ros tf2_echo map base_footprint >/dev/null 2>&1 || exit 1
timeout -s INT 15 ros2 topic hz --window 20 /odom | grep -q "average rate" || exit 1
```

plus a pose-progress check (robot traveled > X m from spawn) and an ERROR-scan of the launch
log. The script MUST also:

- **rebuild what the candidate changed** (code commit → `colcon build` of affected packages;
  config/launch-only under `--symlink-install` → no rebuild, only restart),
- **kill every process it started on exit** (trap) — a survivor from candidate #5 that keeps
  publishing odom/TF poisons candidate #6's verdict,
- **bound everything by wall-clock timeouts** — a hung sim must time out to FAIL, never hang
  the search,
- return exit code **125 for infrastructure errors** (sim refused to start, build failed):
  bisect skips that commit instead of recording a wrong verdict.

## Gate 3 — budget

Estimate one cycle's time (rebuild + scenario). If `log2(N) × cycle` > time to read the history:

```bash
git log --oneline <good-sha>..HEAD
```

— review wins. With small N and readable diffs this is almost always true for
launch/config/Python changes.

## Algorithm A — bisect (when gates pass)

```bash
git worktree add /tmp/bisect <bad-tip>
cd /tmp/bisect && git submodule update --init --recursive
git bisect start HEAD <good-sha>
git bisect run /tmp/bisect_test.sh        # the Gate-2 script
git bisect log > /tmp/bisect.log          # keep evidence
git bisect reset && git worktree remove /tmp/bisect   # leave no search residue
```

Mandatory confirmation loop — never accept the marked commit on faith:

1. Check out the culprit in a worktree → scenario must FAIL 2/2 runs.
2. Check out its **parent** → must PASS 2/2 runs.
   Any mismatch = non-monotonic history (interacting commits / masked bug) → fall back to
   review-first over the searched range; bisect's output was unreliable.
3. `git show <culprit>` → the diff must *explain* the symptom mechanism. If it does not,
   continue searching — you found a flip point, not necessarily the cause.
4. Only then propose the fix (revert commit or fix-forward on top).

## Algorithm B — review-first, targeted test (default for small N)

1. List the range: `git log --oneline <good-sha>..HEAD`.
2. Map symptom → paths, and filter the history to files that can produce it:
   TF errors → `*launch* *world* *.urdf* *bridge* *ekf* *.yaml*`; no motion → gait/cmd files;
   `git log --oneline <good-sha>..HEAD -- <pathspec>`.
3. Read the surviving diffs oldest→newest (`git show <sha> --stat` first, full diff for
   suspects). Rank 1–3 suspects by mechanism plausibility — a commit that renames a frame,
   changes a remap, flips a QoS/profile, or edits a launch default is a prime suspect.
4. Test the top suspect directly: `git worktree add /tmp/s <sha>`, run the scenario.
   PASS there → test the *next* commit after it (the break is between s and s+1: check what
   merged in between, including submodules and dependency pins). FAIL → walk backward one
   commit at a time from s; each test halves nothing but every test *proves* something.
5. Verify culprit ±1 (both must flip) and require the diff to explain the mechanism, as in
   Algorithm A steps 3–4.

## Version-control traps that fake the answer

- **Uncommitted changes** in the tree under test: bisect refuses a dirty tree, and a dirty
  worktree silently mixes new code into "old" verdicts. `git stash -u` first (or verify
  `git status --porcelain` empty), and stash-pop only back into the original tree.
- **Submodules**: checkout without `git submodule update` tests the *current* submodule
  content against old main-repo code — a false "good". Always sync submodules per candidate.
- **Merge commits**: the break can arrive *via* a merge of good commits (integration bug).
  If bisect lands on a merge, the true culprit is in the merged branch or in the conflict
  resolution — inspect `git show <merge>` and rerun the search inside that branch's range.
- **Rebased/amended history**: the "known good sha" may no longer exist; recover it from
  `git reflog` / `git log --walk-reflogs` before starting.
- **Branch context**: confirm the bad tip and good base are on the same line of development —
  bisecting across a branch switch searches the wrong range.

## Integration with runtime triage

This file finds *which* commit; it does not find *why*. After the culprit is confirmed, hand
the diff to the matching runtime reference — topic contract break → `topics.md`, frame/TF change
→ `tf.md`, config/lifecycle → `lifecycle-and-parameters.md` — and prove the mechanism on the
still-running before/after worktrees while evidence is warm.
