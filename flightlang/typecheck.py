from __future__ import annotations
from . import astnodes as A

VALID_UNITS = {"m", "mps", "deg", "ms"}

# Expected (arg_units, at_speed_unit) for built-in actions
ACTION_SIGNATURES = {
    "climb_to": (["m"], "mps"),
    "goto": (["waypoint_grid"], "mps"),
    "sidestep": (["m"], "mps"),
    "return_to_launch": ([], "mps"),
}

def _expr_unit(expr: dict, env: dict[str, str]) -> str | None:
    kind = expr.get("kind")
    if kind == "number":
        return expr.get("unit")
    if kind == "ident":
        name = expr["name"]
        if name not in env:
            raise TypeError(f"Undefined variable '{name}'")
        return env[name]
    if kind == "call":
        return expr["name"]
    return None

def typecheck(prog: A.Program) -> None:
    env: dict[str, str] = {}

    # 1. Validate let declarations and unit equality
    for let in prog.lets:
        if let.unit_type not in VALID_UNITS:
            raise TypeError(f"Unknown unit type for '{let.name}': {let.unit_type}")
        if let.value_unit not in VALID_UNITS:
            raise TypeError(f"Unknown unit for '{let.name}': {let.value_unit}")
        if let.unit_type != let.value_unit:
            raise TypeError(
                f"Unit mismatch for '{let.name}': declared '{let.unit_type}', got '{let.value_unit}'"
            )
        env[let.name] = let.unit_type

    # 2. Collect defined states
    state_names = {st.name for st in prog.mission.states}
    if not state_names:
        raise TypeError(f"Mission '{prog.mission.name}' must define at least one state")

    # 3. Validate state transitions, deadlines, and actions
    for st in prog.mission.states:
        for item in st.items:
            if isinstance(item, A.Transition):
                if item.target_state not in state_names:
                    raise TypeError(
                        f"State '{st.name}' transitions to unknown state '{item.target_state}'"
                    )
            elif isinstance(item, A.Deadline):
                if item.ms <= 0:
                    raise TypeError(f"Deadline in '{st.name}' must be > 0 ms")
            elif isinstance(item, A.Action):
                if item.name in ACTION_SIGNATURES:
                    expected_args, expected_speed = ACTION_SIGNATURES[item.name]
                    if len(item.args) != len(expected_args):
                        raise TypeError(
                            f"Action '{item.name}' expects {len(expected_args)} arg(s), got {len(item.args)}"
                        )
                    for arg, req_unit in zip(item.args, expected_args):
                        actual_unit = _expr_unit(arg, env)
                        if actual_unit != req_unit:
                            raise TypeError(
                                f"Action '{item.name}' expects '{req_unit}', got '{actual_unit}'"
                            )
                    if item.at_speed is not None:
                        speed_unit = _expr_unit(item.at_speed, env)
                        if speed_unit != expected_speed:
                            raise TypeError(
                                f"Speed modifier for '{item.name}' expects '{expected_speed}', got '{speed_unit}'"
                            )
