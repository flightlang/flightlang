from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Tuple, Any, Optional

@dataclass
class WaypointGrid:
    spacing: Any
    bearing: Any

def _num_to_str(n):
    if isinstance(n, dict) and 'value' in n:
        val = n['value']
        unit = n.get('unit')
        return f"{val}{unit or ''}"
    return str(n)

class Runtime:
    def __init__(self):
        self.metadata: Dict[str, Any] = {}
        self.states: Dict[str, List[Tuple]] = {}
        self.current: Optional[str] = None
        self.state_entered_at: int = 0

    def set_metadata(self, name: str, preflight: Optional[str], geofence: Optional[str]):
        self.metadata = {"name": name, "preflight": preflight, "geofence": geofence}

    def load_states(self, states: Dict[str, List[Tuple]]):
        self.states = states

    def set_start_state(self, name: str):
        if name not in self.states:
            raise ValueError(f"Unknown start state: {name}")
        self.current = name

    def _handle_action(self, name: str, args: List[Any], at_speed: Any, then_resume: bool):
        if name == 'climb_to':
            alt = _num_to_str(args[0]) if args else "<?>"
            speed = _num_to_str(at_speed) if at_speed else "default"
            print(f"[ACTION] Climb to {alt} at {speed}")
        elif name == 'goto':
            grid = args[0] if args else None
            spacing = getattr(grid, 'spacing', None)
            bearing = getattr(grid, 'bearing', None)
            print(f"[ACTION] Navigate grid: spacing={_num_to_str(spacing)}, bearing={_num_to_str(bearing)}")
        elif name == 'sidestep':
            dist = _num_to_str(args[0]) if args else "<?>"
            print(f"[ACTION] Sidestep {dist}")
            if then_resume:
                print("[ACTION] Resume previous path")
        elif name == 'return_to_launch':
            print("[ACTION] Return to Launch (RTL)")
        else:
            print(f"[ACTION] {name}({', '.join(_num_to_str(a) for a in args)})")

    def _on_enter_state(self, t_ms: int):
        self.state_entered_at = t_ms
        for kind, *rest in self.states.get(self.current, []):
            if kind == 'deadline':
                print(f"[DEADLINE] {self.current} deadline armed ({rest[0]}ms)")
            elif kind == 'action':
                name, args, at_speed, then_resume = rest
                self._handle_action(name, args, at_speed, then_resume)

    def _get_deadline(self) -> Optional[int]:
        for kind, *rest in self.states.get(self.current, []):
            if kind == 'deadline':
                return rest[0]
        return None

    def _try_transition(self, event_name: str, t_ms: int) -> bool:
        for kind, *rest in self.states.get(self.current, []):
            if kind == 'transition':
                event, target = rest
                if event == event_name:
                    print(f"[TRANSITION] {self.current} --{event}--> {target}")
                    self.current = target
                    self._on_enter_state(t_ms)
                    return True
        return False

    def run(self, schedule: Optional[List[Tuple[int, str]]] = None, max_time_ms: int = 15000):
        print(f"=== Mission: {self.metadata.get('name')} ===")
        if self.metadata.get('preflight'):
            print(f"[PREFLIGHT] Verified: {self.metadata['preflight']}")
        if self.metadata.get('geofence'):
            print(f"[GEOFENCE] Armed keepout polygon: {self.metadata['geofence']}")

        print(f"[START] state: {self.current}")
        self._on_enter_state(0)

        events = sorted(schedule or [], key=lambda x: x[0])
        idx = 0
        now = 0

        while now <= max_time_ms:
            deadline = self._get_deadline()
            deadline_at = (self.state_entered_at + deadline) if deadline is not None else None
            next_event_at = events[idx][0] if idx < len(events) else None

            if deadline_at is None and next_event_at is None:
                break

            # Advance to whichever happens next: a scheduled event or a state deadline
            if deadline_at is not None and (next_event_at is None or deadline_at <= next_event_at):
                now = deadline_at
                print(f"[TIMEOUT @ {now}ms] {self.current} deadline ({deadline}ms) expired")
                self._try_transition("timeout", now)
            else:
                now, event = events[idx]
                idx += 1
                print(f"[EVENT @ {now}ms] {event}")
                self._try_transition(event, now)

        print(f"[END] finished in state: {self.current}")
