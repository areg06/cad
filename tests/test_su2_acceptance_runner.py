"""Acceptance-runner lifecycle with SYNTHETIC workers, not SU2 integration."""

import importlib.util
import json
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from aeroworkbench.domain.jobs import GeometryStamp, JobSpec, QuantityInput
from aeroworkbench.domain.validation import new_id
from aeroworkbench.workers.contracts import SYNTHETIC
from aeroworkbench.workers.manager import JobManager

ROOT = Path(__file__).resolve().parents[1]
MODULE = importlib.util.spec_from_file_location(
    "su2_checker", ROOT / "scripts/check_su2.py"
)
CHECKER = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(CHECKER)


def synthetic_spec(*, mode="spawn_child", duration_s=10, timeout_s=5):
    return JobSpec(
        new_id(),
        new_id(),
        GeometryStamp(
            new_id(),
            new_id(),
            "a" * 64,
            "synthetic_fixture",
            "1",
            "aircraft_frd",
            "rad",
        ),
        SYNTHETIC.id,
        SYNTHETIC.version,
        SYNTHETIC.solver_name,
        SYNTHETIC.solver_version,
        "synthetic",
        "aircraft_frd",
        "SI_explicit_quantities",
        (QuantityInput("synthetic_condition", 1, "1", "SYNTHETIC fixture"),),
        (QuantityInput("synthetic_reference", 1, "m", "SYNTHETIC fixture"),),
        ("SYNTHETIC; no physical material",),
        (),
        json.dumps({"mode": mode, "duration_s": duration_s}),
        timeout_s=timeout_s,
    )


class Su2AcceptanceRunnerTests(unittest.TestCase):
    def test_actual_synthetic_child_cancel_and_deadline_require_cleanup_and_no_result(
        self,
    ):
        for action, deadline in (("cancel", 5), ("timeout", 1)):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as temp:
                with closing(JobManager(Path(temp) / "jobs")) as manager:
                    spec = synthetic_spec(timeout_s=deadline)
                    observation = {}
                    CHECKER.check_cleanup_job(
                        manager,
                        spec,
                        {},
                        action,
                        observation,
                        marker_name="synthetic-child.json",
                    )
                    self.assertEqual(observation["status"], "passed")
                    self.assertEqual(observation["data_class"], "synthetic")
                    self.assertTrue(observation["child_observed_live"])
                    self.assertTrue(all(observation["processes_exited"].values()))
                    self.assertTrue(observation["accepted_result_absent"])
                    self.assertEqual(
                        observation["final_state"],
                        "cancelled" if action == "cancel" else "timed_out",
                    )

    def test_fast_completion_without_child_does_not_pass_a_stop_check(self):
        with tempfile.TemporaryDirectory() as temp:
            with closing(JobManager(Path(temp) / "jobs")) as manager:
                observation = {}
                spec = synthetic_spec(mode="complete", duration_s=0.01)
                with self.assertRaisesRegex(ValueError, "child not observed"):
                    CHECKER.check_cleanup_job(
                        manager,
                        spec,
                        {},
                        "cancel",
                        observation,
                        marker_name="synthetic-child.json",
                    )
                self.assertEqual(observation["status"], "not_confirmed")
                self.assertFalse(observation["child_observed"])
                self.assertEqual(observation["final_state"], "completed")

    def test_wrong_action_or_classification_and_reused_job_refuse_before_stop(self):
        with tempfile.TemporaryDirectory() as temp:
            with closing(JobManager(Path(temp) / "jobs", autostart=False)) as manager:
                spec = synthetic_spec()
                for action, marker in (
                    ("unknown", "synthetic-child.json"),
                    ("cancel", "solver-process.json"),
                ):
                    with self.assertRaisesRegex(ValueError, "classified marker"):
                        CHECKER.check_cleanup_job(
                            manager, spec, {}, action, {}, marker_name=marker
                        )
                self.assertEqual(manager.store.list(), [])
                manager.submit(spec)
                with self.assertRaisesRegex(ValueError, "fresh independently owned"):
                    CHECKER.check_cleanup_job(
                        manager,
                        replace(spec, id=new_id()),
                        {},
                        "cancel",
                        {},
                        marker_name="synthetic-child.json",
                    )
                self.assertEqual(manager.store.get(spec.id)["state"], "queued")


if __name__ == "__main__":
    unittest.main()
