"""SYNTHETIC format/physics failure fixtures; never execute native CalculiX."""

import hashlib
import importlib.util
import json
import math
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from aeroworkbench.adapters.calculix_beam_mesh import generate_mesh
from aeroworkbench.adapters.calculix_reference_data import (
    assess_modal,
    assess_thermal,
    parse_modal,
    parse_thermal,
    thermal_convergence,
)
from aeroworkbench.adapters.calculix_reference_input import (
    linear_mesh,
    modal_deck,
    thermal_deck,
    verify_linear_mesh,
    verify_modal_deck,
    verify_thermal_deck,
)
from aeroworkbench.adapters.calculix_references import (
    RUNTIME_SHA256,
    adapter_for,
    capture_case,
    protocol,
    verify_case,
)
from aeroworkbench.adapters.calculix_runtime import CalculixBinary
from aeroworkbench.domain.jobs import canonical
from aeroworkbench.domain.structural_benchmarks import first_bending_frequency
from aeroworkbench.workers.calculix_references import process_results
from aeroworkbench.workers.contracts import validate_result

ROOT = Path(__file__).resolve().parents[1]
REFS = {
    "modal": ROOT / "benchmarks/modal-beam",
    "thermal": ROOT / "benchmarks/thermal-rod",
}


def model(feature):
    return protocol((REFS[feature] / "proposal.json").read_bytes(), feature)


def synthetic_modal(mesh, beam, material):
    """Source-format fixture with intentionally analytical, non-native vectors."""
    f1 = first_bending_frequency(beam, material)["frequency_Hz"]
    lines = [
        "S T E P 1",
        "E I G E N V A L U E O U T P U T",
        "MODE NO EIGENVALUE FREQUENCY",
        "REAL PART IMAGINARY PART",
        "(RAD/TIME) (CYCLES/TIME (RAD/TIME)",
    ]
    for n in range(1, 7):
        omega = 2 * math.pi * f1 * n
        lines.append(f"{n} {omega**2:.7E} {omega:.7E} {f1 * n:.7E} 0.0000000E+00")
    columns = "X-COMPONENT Y-COMPONENT Z-COMPONENT X-ROTATION Y-ROTATION Z-ROTATION"
    for title in ("PARTICIPATION FACTORS", "EFFECTIVE MODAL MASS"):
        lines += [title, "MODE NO. " + columns]
        lines += [str(n) + " 0 0 0 0 0 0" for n in range(1, 7)]
        if title.startswith("EFFECTIVE"):
            lines.append("TOTAL 0 0 0 0 0 0")
    for title in ("TOTAL EFFECTIVE MASS", "FRACTION OF TOTALS"):
        lines += [title, columns, "0 0 0 0 0 0"]
    for n in range(1, 7):
        lines += [
            f"E I G E N V A L U E N U M B E R {n}",
            "displacements (vx,vy,vz) for set NALL and time 1.0000000E+00",
        ]
        lines += [f"{node} 0 0 {p[0] ** 2:.6E}" for node, p in enumerate(mesh.nodes, 1)]
    return ("\n".join(lines) + "\n").encode()


def synthetic_thermal(mesh):
    lines = ["S T E P 1", "I N C R E M E N T 1"]
    for title in ("temperatures", "heat generation"):
        lines.append(title + " for set NALL and time 1.0000000E+00")
        for n, p in enumerate(mesh.nodes, 1):
            if title == "temperatures":
                v = 300 + 1000 * p[0]
            else:
                v = (
                    -1 / len(mesh.fixed)
                    if n in mesh.fixed
                    else 1 / len(mesh.tip)
                    if n in mesh.tip
                    else 0
                )
            lines.append(f"{n} {v:.6E}")
    for title in (
        "heat flux (elem, integ.pnt.,qx,qy,qz)",
        "global coordinates (elem, integ.pnt.,x,y,z)",
    ):
        lines.append(title + " for set EALL and time 1.0000000E+00")
        for e in range(1, len(mesh.elements) + 1):
            for ip in range(1, 9):
                xyz = (
                    (-10000, 0, 0)
                    if title.startswith("heat")
                    else mesh.gauss_point(e, ip)
                )
                lines.append(f"{e} {ip} " + " ".join(f"{v:.6E}" for v in xyz))
    return ("\n".join(lines) + "\n").encode()


def synthetic_status():
    sta = (
        b"SUMMARY OF JOB INFORMATION\n"
        b"STEP INC ATT ITRS TOT TIME STEP TIME INC TIME\n"
        b"1 1 1 2 1.000000E+00 1.000000E+00 1.000000E+00\n"
    )
    cvg = (
        b"SUMMARY OF C0NVERGENCE INFORMATION\n"
        b"STEP INC ATT ITER CONT. RESID. CORR. RESID. CORR.\n"
        b"EL. FORCE DISP FLUX TEMP.\n(#) (%) (%) (%) (%)\n"
        b"1 1 1 1 0 0 0 1e30 100\n1 1 1 2 0 0 0 1e-30 0\n"
    )
    return sta, cvg, b"SYNTHETIC test only\n convergence\n"


class ModalFeatureTests(unittest.TestCase):
    def setUp(self):
        _, self.beam, self.material = model("modal")
        self.mesh = generate_mesh(self.beam, (20, 2, 2))
        self.raw = synthetic_modal(self.mesh, self.beam, self.material)

    def test_modal_native_grammar_complete_units_and_visual_amplitude_independence(
        self,
    ):
        o = parse_modal(self.raw, self.mesh)
        a = assess_modal(self.beam, self.material, self.mesh, o, fine=True)
        self.assertEqual(a["status"], "PASS")
        self.assertEqual(
            a["visualization"]["physical_vibration_amplitude"], "NOT_DEFINED"
        )
        larger = replace(
            o,
            vectors=tuple(
                {n: tuple(v * 7 for v in xyz) for n, xyz in m.items()}
                for m in o.vectors
            ),
        )
        self.assertEqual(
            a, assess_modal(self.beam, self.material, self.mesh, larger, fine=True)
        )

    def test_negative_zero_imaginary_modes_are_classified_and_never_dropped(self):
        o = parse_modal(self.raw, self.mesh)
        for first, label in (
            ((-1, 0, 0, 1), "NEGATIVE_EIGENVALUE_INSTABILITY"),
            ((0, 0, 0, 0), "NEAR_ZERO_RIGID_OR_MECHANISM"),
        ):
            changed = replace(o, eigenvalues=(first, *o.eigenvalues[1:]))
            a = assess_modal(self.beam, self.material, self.mesh, changed, fine=True)
            self.assertEqual(a["status"], "FAIL")
            self.assertEqual(len(a["mode_classifications"]), 6)
            self.assertEqual(a["mode_classifications"][0], label)

    def test_missing_duplicate_unknown_or_wrong_time_modal_data_refuse(self):
        variants = [
            self.raw.rsplit(b"\n", 2)[0] + b"\n",
            self.raw + b"unexpected\n",
            self.raw.replace(b"and time 1.0000000E+00", b"and time 2.0000000E+00", 1),
            self.raw.replace(b"N U M B E R 1", b"N U M B E R 2", 1),
            self.raw.replace(b"S T E P 1", b"S T E P 2", 1),
            self.raw.replace(b"0.000000E+00", b"NaN", 1),
        ]
        for raw in variants:
            with self.assertRaises(ValueError):
                parse_modal(raw, self.mesh)

    def test_modal_deck_has_density_full_support_and_no_static_load_or_range_filter(
        self,
    ):
        raw = modal_deck(self.beam, self.material, self.mesh)
        self.assertEqual(
            verify_modal_deck(raw, self.beam, self.material, self.mesh)[
                "rigid_body_constraint_rank"
            ],
            6,
        )
        self.assertNotIn(b"*CLOAD", raw)
        for edited in (
            raw.replace(b"FIXED,1,3,0", b"FIXED,3,3,0"),
            raw.replace(b"*DENSITY\n", b"*MISSING\n"),
            raw.replace(b"\n6\n", b"\n6,0\n"),
        ):
            with self.assertRaises(ValueError):
                verify_modal_deck(edited, self.beam, self.material, self.mesh)


class ThermalFeatureTests(unittest.TestCase):
    def setUp(self):
        self.p, self.rod, self.material = model("thermal")
        self.mesh = linear_mesh(self.rod, (4, 1, 1))
        self.raw = synthetic_thermal(self.mesh)

    def test_scalar_full_integration_patch_and_independent_heat_balance(self):
        for divisions, counts in (
            ((4, 1, 1), (20, 4)),
            ((8, 2, 2), (81, 32)),
            ((16, 4, 4), (425, 256)),
        ):
            mesh = linear_mesh(self.rod, divisions)
            self.assertEqual((len(mesh.nodes), len(mesh.elements)), counts)
            o = parse_thermal(synthetic_thermal(mesh), mesh)
            a = assess_thermal(self.rod, self.material, mesh, o, 300, 400)
            self.assertEqual(a["status"], "PASS")
            self.assertAlmostEqual(a["cold_external_heat_W"], -1, places=6)
            self.assertAlmostEqual(a["hot_external_heat_W"], 1, places=6)
        self.assertEqual(
            verify_linear_mesh(self.mesh, self.rod)["integration_points_per_element"], 8
        )

    def test_wrong_flux_sign_reaction_and_interior_temperature_do_not_pass(self):
        o = parse_thermal(self.raw, self.mesh)
        changes = [
            replace(
                o, fluxes={k: tuple(-v for v in xyz) for k, xyz in o.fluxes.items()}
            ),
            replace(o, heat_reactions={n: -v for n, v in o.heat_reactions.items()}),
            replace(
                o,
                temperatures={
                    n: v + (1 if n == 5 else 0) for n, v in o.temperatures.items()
                },
            ),
        ]
        for changed in changes:
            self.assertEqual(
                assess_thermal(self.rod, self.material, self.mesh, changed, 300, 400)[
                    "status"
                ],
                "FAIL",
            )

    def test_thermal_incomplete_wrong_coordinates_duplicate_or_nonfinite_refuse(self):
        variants = [
            self.raw.rsplit(b"\n", 2)[0] + b"\n",
            self.raw + b"1 1 0 0 0\n",
            self.raw.replace(b"and time 1.0000000E+00", b"and time 0.0000000E+00", 1),
            self.raw.replace(b"3.000000E+02", b"NaN", 1),
            self.raw.replace(b"I N C R E M E N T 1", b"I N C R E M E N T 2", 1),
        ]
        for raw in variants:
            with self.assertRaises(ValueError):
                parse_thermal(raw, self.mesh)

    def test_convergence_status_and_iterations_are_not_inferred_from_exit_zero(self):
        sta, cvg, log = synthetic_status()
        self.assertEqual(thermal_convergence(sta, cvg, log)["status"], "PASS")
        for a, b, c in (
            (sta.replace(b"1 1 1 2", b"1 1 1U 2"), cvg, log),
            (sta, cvg.replace(b"1 1 1 2", b"1 1 1 3"), log),
            (sta, cvg, b"SYNTHETIC not converged"),
            (sta, cvg.replace(b"1e30", b"NaN"), log),
        ):
            with self.assertRaises(ValueError):
                thermal_convergence(a, b, c)

    def test_thermal_preflight_rejects_properties_dof_and_truncated_tokens(
        self,
    ):
        raw = thermal_deck(self.rod, self.material, self.mesh, 300, 400)
        self.assertEqual(
            verify_thermal_deck(raw, self.rod, self.material, self.mesh, 300, 400)[
                "input"
            ],
            "PASS",
        )
        variants = [
            raw.replace(b"COLD,11,11", b"COLD,0,0"),
            raw.replace(b"*CONDUCTIVITY", b"*ELASTIC"),
            raw.replace(b"1.0000000000000E+01", b"1.00000000000000000E+01"),
            raw.replace(b"0.0000000000000E+00", b"NaN", 1),
        ]
        for edited in variants:
            with self.assertRaises(ValueError):
                verify_thermal_deck(
                    edited, self.rod, self.material, self.mesh, 300, 400
                )
        missing = replace(self.mesh, fixed=self.mesh.fixed[:-1])
        with self.assertRaises(ValueError):
            verify_linear_mesh(missing, self.rod)


class CaptureTests(unittest.TestCase):
    def test_feature_capture_provenance_and_changed_source_budget_or_deck_refusal(self):
        receipt = ROOT / "docs/evidence/prompt32-calculix-runtime/runtime-receipt.json"
        m = json.loads(receipt.read_text())
        binary = CalculixBinary(
            m["binary_path"], m["binary_sha256"], str(receipt), RUNTIME_SHA256
        )
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(CalculixBinary, "verify_file"),
        ):
            for feature in ("modal", "thermal"):
                folder = Path(temp) / feature
                spec, _ = capture_case(folder, binary, REFS[feature], feature, "coarse")
                self.assertEqual(verify_case(spec, folder)[5]["feature"], feature)
                self.assertEqual(
                    adapter_for(binary, feature).id,
                    "calculix." + feature + "_reference",
                )
                settings = json.loads(spec.settings_json)
                settings["resource_policy"]["native_timeout_s"] += 1
                with self.assertRaises(ValueError):
                    verify_case(
                        replace(spec, settings_json=canonical(settings)), folder
                    )
                settings = json.loads(spec.settings_json)
                name = next(iter(settings["implementation_sha256"]))
                settings["implementation_sha256"][name] = "0" * 64
                with self.assertRaises(ValueError):
                    verify_case(
                        replace(spec, settings_json=canonical(settings)), folder
                    )
                p = folder / "case.inp"
                p.write_bytes(p.read_bytes() + b"*CLOAD\n")
                inputs = tuple(
                    replace(
                        item,
                        bytes=p.stat().st_size,
                        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                    )
                    if item.name == p.name
                    else item
                    for item in spec.inputs
                )
                with self.assertRaises(ValueError):
                    verify_case(replace(spec, inputs=inputs), folder)

    def test_separate_worker_results_preserve_synthetic_labels_and_explicit_units(self):
        receipt = ROOT / "docs/evidence/prompt32-calculix-runtime/runtime-receipt.json"
        m = json.loads(receipt.read_text())
        binary = CalculixBinary(
            m["binary_path"], m["binary_sha256"], str(receipt), RUNTIME_SHA256
        )
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(CalculixBinary, "verify_file"),
        ):
            for feature in ("modal", "thermal"):
                folder = Path(temp) / feature
                spec, _ = capture_case(
                    folder / "inputs", binary, REFS[feature], feature, "coarse"
                )
                verified = verify_case(spec, folder / "inputs")
                _, _, beam, material, mesh, _, report = verified
                work = folder / "work"
                work.mkdir()
                shutil.copyfile(folder / "inputs/case.inp", work / "case.inp")
                (work / "case.dat").write_bytes(
                    synthetic_modal(mesh, beam, material)
                    if feature == "modal"
                    else synthetic_thermal(mesh)
                )
                (work / "input-verification.json").write_text(json.dumps(report))
                (work / "solver-process.json").write_text('{"test_only":"SYNTHETIC"}')
                execution = {
                    "status": "executed_not_yet_numerically_validated",
                    "exit_code": 0,
                    "test_only": "SYNTHETIC no native solve",
                }
                (work / "simulation-monitor.json").write_text(json.dumps(execution))
                sta, cvg, log = synthetic_status()
                (work / "solver.log").write_bytes(log)
                if feature == "thermal":
                    (work / "case.sta").write_bytes(sta)
                    (work / "case.cvg").write_bytes(cvg)
                result = process_results(spec, verified, work, execution)
                validate_result(spec, result)
                self.assertTrue(result["label"].startswith("SYNTHETIC"))
                self.assertEqual(
                    result["physical_validation"]["status"], "not_validated"
                )
                self.assertEqual(result["numerical_checks"]["status"], "passed")
                for exitcode in (1, False, 0.5):
                    with self.assertRaises(ValueError):
                        process_results(
                            spec, verified, work, {**execution, "exit_code": exitcode}
                        )
                if feature == "modal":
                    self.assertIn(
                        "VISUALIZATION ONLY",
                        (work / "mode1-visualization.csv").read_text(),
                    )


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "references_runner", ROOT / "scripts/check_structural_references.py"
        )
        cls.runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.runner)

    def test_execution_plan_must_pin_actual_sources_runner_protocols_and_budgets(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            path.write_text(json.dumps(self.runner.prospective_plan()))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.runner.verify_plan(path, digest)
            with self.assertRaises(ValueError):
                self.runner.verify_plan(path, None)
            p = json.loads(path.read_text())
            p["study_checks"]["modal_medium_fine_frequency_change_max"] *= 2
            path.write_text(json.dumps(p))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                self.runner.verify_plan(path, digest)

    def test_warning_pressure_cannot_capture_or_launch_native_worker(self):
        r = self.runner
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(r, "verify_plan"),
            patch.object(r, "memory_pressure_flag", return_value=2),
            patch.object(r, "capture_case") as capture,
            patch.object(r, "JobManager") as manager,
        ):
            report, observed = r.run_case(
                Path(temp) / "refused", "modal", "coarse", None, None
            )
            self.assertEqual(report["status"], "FAIL")
            self.assertIsNone(observed)
            capture.assert_not_called()
            manager.assert_not_called()

    def test_actual_native_fixtures_replay_without_launch_or_file_changes(self):
        def inventory(case):
            return {
                str(p.relative_to(case)): {
                    "bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                }
                for p in case.rglob("*")
                if p.is_file()
            }

        for feature in ("modal", "thermal"):
            root = ROOT / ("tests/fixtures/calculix-" + feature + "-native")
            proof = json.loads((root / "provenance.json").read_text())
            case = root / "native-case"
            before = inventory(case)
            self.assertEqual(before, proof["files"])
            with patch.object(
                CalculixBinary,
                "verify_file",
                side_effect=AssertionError(
                    "Read-only fixture must not inspect installed binaries"
                ),
            ):
                observed = self.runner.load_accepted(case)
            self.assertEqual(observed["assessment"]["status"], "PASS")
            if feature == "modal":
                self.assertEqual(observed["assessment"]["first_frequency_Hz"], 8.173528)
                self.assertEqual(len(observed["parsed"].vectors), 6)
            else:
                self.assertEqual(
                    observed["assessment"]["mean_native_flux_x_W_m2"], -10000
                )
                self.assertEqual(
                    observed["data"]["native_convergence"]["status"], "PASS"
                )
            self.assertEqual(before, inventory(case))

    def test_rehashed_cached_green_report_cannot_override_real_fields(self):
        for feature, metric in (
            ("modal", "first_frequency_Hz"),
            ("thermal", "mean_native_flux_x_W_m2"),
        ):
            with tempfile.TemporaryDirectory() as temp:
                case = Path(temp) / "case"
                shutil.copytree(
                    ROOT
                    / ("tests/fixtures/calculix-" + feature + "-native/native-case"),
                    case,
                )
                report_path = case / "artifacts/calculix-reference-results.json"
                report = json.loads(report_path.read_text())
                report["assessment"][metric] *= 2
                report_path.write_text(json.dumps(report))
                receipt_path = case / "result.json"
                receipt = json.loads(receipt_path.read_text())
                for item in receipt["artifacts"]:
                    if item["name"] == report_path.name:
                        item.update(
                            bytes=report_path.stat().st_size,
                            sha256=hashlib.sha256(report_path.read_bytes()).hexdigest(),
                        )
                receipt_path.write_text(json.dumps(receipt))
                record_path = case / "record.json"
                record = json.loads(record_path.read_text())
                record["result_sha256"] = hashlib.sha256(
                    receipt_path.read_bytes()
                ).hexdigest()
                record_path.write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError, "independent raw replay"):
                    self.runner.load_accepted(case)


if __name__ == "__main__":
    unittest.main()
