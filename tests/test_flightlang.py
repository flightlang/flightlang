import pathlib
import unittest
from flightlang.parser import Parser
from flightlang.typecheck import typecheck
from flightlang.codegen_python import generate

EXAMPLES_DIR = pathlib.Path(__file__).resolve().parent.parent / "examples"


def _run_mission_source(src: str, schedule=None):
    prog = Parser(src).parse()
    typecheck(prog)
    py_code = generate(prog)
    ns = {}
    exec(py_code, ns, ns)
    rt = ns["rt"]
    rt.run(schedule)
    return rt


class TestFlightLang(unittest.TestCase):
    def test_examples_parse_and_typecheck(self):
        for name in ("hover_test.fl", "survey.fl"):
            src = (EXAMPLES_DIR / name).read_text(encoding="utf-8")
            prog = Parser(src).parse()
            typecheck(prog)

    def test_hover_test_deadline_auto_timeout(self):
        src = (EXAMPLES_DIR / "hover_test.fl").read_text(encoding="utf-8")
        rt = _run_mission_source(src, schedule=[(0, "arm"), (1000, "reached_altitude")])
        self.assertEqual(rt.current, "Done")

    def test_survey_full_schedule(self):
        src = (EXAMPLES_DIR / "survey.fl").read_text(encoding="utf-8")
        schedule = [
            (0, "arm"),
            (1000, "reached_altitude"),
            (3000, "obstacle_detected"),
            (3020, "clear"),
            (7000, "grid_complete"),
            (9000, "landed"),
        ]
        rt = _run_mission_source(src, schedule=schedule)
        self.assertEqual(rt.current, "Done")

    def test_unit_mismatch_in_let_raises(self):
        src = """
        let bad_alt: m = 10 mps
        mission Bad { state Idle { } }
        """
        prog = Parser(src).parse()
        with self.assertRaisesRegex(TypeError, "Unit mismatch"):
            typecheck(prog)

    def test_undefined_variable_raises(self):
        src = """
        mission Bad {
          state Takeoff {
            action climb_to(missing_var)
          }
        }
        """
        prog = Parser(src).parse()
        with self.assertRaisesRegex(TypeError, "Undefined variable"):
            typecheck(prog)

    def test_unknown_target_state_raises(self):
        src = """
        mission Bad {
          state Idle {
            on arm -> NonExistentState
          }
        }
        """
        prog = Parser(src).parse()
        with self.assertRaisesRegex(TypeError, "unknown state"):
            typecheck(prog)

    def test_wrong_action_unit_raises(self):
        src = """
        mission Bad {
          state Takeoff {
            action climb_to(10 mps)
          }
        }
        """
        prog = Parser(src).parse()
        with self.assertRaisesRegex(TypeError, "expects 'm', got 'mps'"):
            typecheck(prog)


if __name__ == "__main__":
    unittest.main()
