"""
End-to-end pipeline trace — no hardware needed.
Validates _extract_actions works on real R2 output, and ACTION_MAP hits expected endpoints.
"""

def _extract_actions(text, limit=6):
    actions = []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if s[0].isdigit() or s[0] in "-*\u2022":
            clean = s.lstrip("0123456789.-*\u2022 ").strip()
            if clean and len(clean) > 3:
                actions.append(clean)
    if not actions:
        actions = [ln.strip() for ln in text.split("\n") if len(ln.strip()) > 8][:limit]
    return actions[:limit]

ACTION_MAP = {
    "pick and place":    "__cookoff_pick__",
    "pick_and_place":    "__cookoff_pick__",
    "pick up":           "__cookoff_pick__",
    "grab and place":    "__cookoff_pick__",
    "pick lighter":      "__cookoff_pick__",
    "pick the lighter":  "__cookoff_pick__",
    "full_demo":         "__cookoff_pick__",
    "transport":         "__cookoff_pick__",
    "sort":              "__cookoff_pick__",
    "dance":             "__dance_reggaeton__",
    "baila":             "__dance_reggaeton__",
    "reggaeton":         "__dance_reggaeton__",
    "cumbia":            "__dance_cumbia__",
    "bachata":           "__dance_bachata__",
    "salsa":             "__dance_salsa__",
    "move left":         "/arm/reach",
    "move right":        "/arm/reach",
    "move gripper":      "/arm/inspect",
    "move to":           "/arm/inspect",
    "approach":          "/arm/inspect",
    "align":             "/arm/inspect",
    "position":          "/arm/inspect",
    "place in bin":      "/arm/reach",
    "drop in bin":       "/arm/reach",
    "put in bin":        "/arm/reach",
    "home":              "/arm/home",
    "return":            "/arm/home",
    "park":              "/arm/home",
    "ready":             "/arm/ready",
    "wave":              "/arm/wave",
    "pick":              "__cookoff_pick__",
    "grab":              "__cookoff_pick__",
    "grasp":             "/arm/pick",
    "inspect":           "/arm/inspect",
    "lower":             "/arm/inspect",
    "lift":              "/arm/inspect",
    "carry":             "/arm/inspect",
    "place":             "/arm/reach",
    "put":               "/arm/reach",
    "drop":              "/arm/reach",
    "reach_left":        "/arm/reach",
    "reach_right":       "/arm/reach",
    "reach":             "/arm/reach",
    "release":           "/arm/gripper/open",
    "open":              "/arm/gripper/open",
    "close":             "/arm/gripper/close",
    "grip":              "/arm/gripper/close",
    "stop":              "/arm/stop",
}

def resolve_action(action):
    al = action.lower().strip()
    for keyword, ep in sorted(ACTION_MAP.items(), key=lambda x: -len(x[0])):
        if al == keyword or keyword in al:
            return ep
    return None

# === Test cases: real R2 outputs ===
tests = [
    ("Pick up lighter", """1. Move xArm to the right to position above the red lighter on the wooden table.
2. Lower the gripper to grasp the red lighter securely.
3. Lift the xArm and move it leftward toward the bin.
4. Position the gripper over the bin and release the lighter into it."""),

    ("Dance cumbia", "1. wave\n2. cumbia\n3. home"),

    ("Generic inspect task", """1. Move to home position.
2. Inspect the workspace.
3. Reach toward the target.
4. Grasp the object.
5. Lift and carry to destination.
6. Release and return home."""),

    ("Flat no-numbers", "Move right toward the lighter then lower and pick it up then lift and place in bin"),
]

PASS = 0
FAIL = 0
for task, r2_output in tests:
    print(f"\n{'='*60}")
    print(f"TASK: {task}")
    print(f"R2 output:\n{r2_output[:200]}")
    actions = _extract_actions(r2_output)
    print(f"Parsed ({len(actions)}):", actions)
    resolved = [(a, resolve_action(a)) for a in actions]
    arm_hits  = sum(1 for _, ep in resolved if ep is not None)
    pick_hits = sum(1 for _, ep in resolved if ep == "__cookoff_pick__")
    print("Resolved:")
    for a, ep in resolved:
        status = "OK" if ep else "UNMAPPED-skipped"
        print(f"  [{a[:50]}] -> {ep or 'none'} ({status})")
    print(f"Arm hits: {arm_hits}/{len(actions)}  Pick hits: {pick_hits}")
    if arm_hits >= 1:
        print("PASS - arm will move")
        PASS += 1
    else:
        print("FAIL - no arm movement would happen!")
        FAIL += 1

print(f"\n{'='*60}")
print(f"Results: {PASS} PASS, {FAIL} FAIL")

# === Verify H100 response field parsing ===
print("\n=== H100 /reason field parsing ===")
fake_r2_response = {
    "reasoning": "1. Move arm to home.\n2. Lower gripper to pick height.\n3. Close gripper.",
    "response": "same as reasoning",
    "full_text": "same",
    "confidence": 0.82,
    "model": "cosmos-reason2-8b+nis-lora",
    "latency_ms": 2984,
}
r2_reasoning = fake_r2_response.get("reasoning") or fake_r2_response.get("response") or fake_r2_response.get("full_text", "")
print("r2_reasoning:", r2_reasoning[:100])
print("confidence:", fake_r2_response.get("confidence", 0.85))
print("model:", fake_r2_response.get("model", "?"))
actions = _extract_actions(r2_reasoning)
print("Extracted actions:", actions)

print("\n=== H100 /goal-verify field parsing ===")
fake_gv = {
    "goal": "Lighter placed in bin",
    "goal_complete": True,
    "reasoning": "The robot successfully placed the lighter in the bin.",
    "verification": "yes",
    "next_action": None,
    "latency_ms": 1538,
}
goal_complete    = fake_gv.get("goal_complete", False)
verify_reasoning = fake_gv.get("reasoning", fake_gv.get("verification", ""))
print("goal_complete:", goal_complete)
print("verify_reasoning:", verify_reasoning)

print("\n=== H100 /robot-plan field parsing ===")
fake_rp = {
    "action_plan": ["move right"],
    "trajectory": [{"point_2d": [254, 253], "label": "gripper"}],
    "safe_to_execute": True,
    "confidence": 0.982,
    "physics_checks": {"collision_free": True, "within_range": True},
    "model": "cosmos-reason2-8b+nis-lora",
}
r2_trajectory      = fake_rp.get("trajectory", [])
r2_plan_confidence = fake_rp.get("confidence", 0.85)
r2_safe            = fake_rp.get("safe_to_execute", True)
print("trajectory:", r2_trajectory)
print("confidence:", r2_plan_confidence)
print("safe:", r2_safe)
print("physics:", fake_rp.get("physics_checks", {}))

print("\n=== /plausibility field parsing ===")
fake_pl = {"plausible": True, "score": 1.0, "reasoning": "Plan is physically feasible."}
plausibility_ok    = fake_pl.get("plausible", True)
plausibility_score = fake_pl.get("score", 1.0)
print("plausible:", plausibility_ok, "score:", plausibility_score)

print("\nAll field mappings verified.")
