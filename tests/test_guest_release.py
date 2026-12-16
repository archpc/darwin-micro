import importlib.machinery
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "experiments/apple-container-runtime/darwin-mu/bin/darwin-mu"
HOST = ROOT / "host/vzprobe/vzprobe"
IMAGE = ROOT / "build/darwin-mu-vz.img"


def load_module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class HostHarnessTests(unittest.TestCase):
    def setUp(self):
        if not HOST.exists():
            self.skipTest("host/vzprobe/vzprobe not built")

    def run_host(self, *args):
        return subprocess.run([str(HOST), *args], capture_output=True, text=True, timeout=5)

    def test_usage_and_invalid_arguments(self):
        result = self.run_host()
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: vzprobe", result.stderr)
        result = self.run_host("--unknown")
        self.assertEqual(result.returncode, 2)
        result = self.run_host("a", "b", "-1")
        self.assertEqual(result.returncode, 2)
        result = self.run_host("a", "b", "nan")
        self.assertEqual(result.returncode, 2)
        result = self.run_host("a", "b", "10", "extra")
        self.assertEqual(result.returncode, 2)

    def test_existing_efi_state_requires_explicit_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            disk = pathlib.Path(tmp) / "disk.img"
            disk.write_bytes(b"not-booted")
            vars_file = pathlib.Path(tmp) / "vars.bin"
            vars_file.write_bytes(b"existing")
            result = self.run_host(str(disk), str(vars_file), "1")
            self.assertEqual(result.returncode, 2)
            self.assertIn("already exists", result.stderr)

    def test_single_cpu_and_read_only_default(self):
        source = (ROOT / "host/vzprobe/host.swift").read_text()
        self.assertIn("config.cpuCount = 1", source)
        self.assertIn("readOnly: !writableDisk", source)
        self.assertIn("timeout stop did not finish", source)


class PluginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plugin = ROOT / "experiments/apple-container-runtime/darwin-mu-runtime/bin/darwin-mu-runtime"
        if not cls.plugin.exists() or not IMAGE.exists():
            raise unittest.SkipTest("plugin binary/image not built")

    def test_plugin_config_is_runtime_service(self):
        config = (ROOT / "experiments/apple-container-runtime/darwin-mu-runtime/config.toml").read_text()
        self.assertIn('type = "runtime"', config)

    def test_plugin_serial_selftest(self):
        result = subprocess.run(
            [str(self.plugin), "selftest", "--image", str(IMAGE)],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Darwin ", result.stdout)
        self.assertIn("arm64", result.stdout)
        self.assertIn("PLUGIN_SELFTEST_RC=0", result.stdout)
        self.assertNotIn("Invalid argument", result.stdout)

    def test_plugin_route_selftest(self):
        with tempfile.TemporaryDirectory() as td:
            config = {
                "runtimeData": None,
                "containerConfiguration": {
                    "id": "mu-test-routes",
                    "initProcess": {
                        "executable": "/bin/uname", "arguments": ["-a"],
                        "environment": [], "workingDirectory": "/",
                    },
                },
            }
            (pathlib.Path(td) / "runtime-configuration.json").write_text(json.dumps(config))
            result = subprocess.run(
                [str(self.plugin), "selftest-routes", "--root", td, "--uuid", "mu-test-routes"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("PLUGIN_ROUTES_RC=0", result.stdout)
            self.assertIn('"status":"running"', result.stdout)
            self.assertIn("mu-test-routes", result.stdout)

    def test_plugin_rejects_bad_invocation(self):
        result = subprocess.run([str(self.plugin)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: darwin-mu-runtime start", result.stderr)


class GuestWorkloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HOST.exists() or not IMAGE.exists():
            raise unittest.SkipTest("guest harness/image not built")
        cls.controller = load_module(CONTROLLER, "darwin_mu_controller_test")

    def test_uname_returns_zero_and_full_output(self):
        vm = self.controller.VM(str(IMAGE), boot_timeout=15, workload_timeout=30)
        try:
            rc, output = vm.run("/bin/uname -a", timeout=10)
        finally:
            vm.stop()
        self.assertEqual(rc, 0)
        self.assertIn("Darwin ", output)
        self.assertIn("arm64", output)
        self.assertNotIn("Invalid argument", output)

    def test_workload_success_marker_is_final_and_transcript_validates(self):
        checker = load_module(ROOT / "scripts/check-transcript.py", "check_transcript_test")
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp) / "workload.log"
            result = subprocess.run(
                [sys.executable, str(CONTROLLER), "--workload", "--log", str(log),
                 "--image", str(IMAGE)],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            lines = [line for line in result.stdout.splitlines() if line.strip()]
            self.assertEqual(lines[-1], "MU_WORKLOAD_OK")
            self.assertNotIn("Invalid argument", result.stdout)
            text = log.read_text()
            self.assertEqual(checker.validate_workload_transcript(text), [])
            self.assertEqual(text.count("[rc=0]"), 4)

    def test_transcript_checker_rejects_partial_milestone_014_evidence(self):
        checker = load_module(ROOT / "scripts/check-transcript.py", "check_transcript_old")
        old = ROOT / "host/vzprobe/serial-014.log"
        if not old.exists():
            old = pathlib.Path.home() / "Code/darwin-micro/host/vzprobe/serial-014.log"
        if not old.exists():
            self.skipTest("historical serial-014.log is not present in this checkout")
        errors = checker.validate_workload_transcript(old.read_text(errors="replace"))
        self.assertTrue(errors)
        self.assertTrue(any("Invalid argument" in item for item in errors))
        self.assertTrue(any("final line" in item or "exit statuses" in item for item in errors))

    def test_controller_rejects_invalid_command_and_timeout(self):
        result = subprocess.run(
            [sys.executable, str(CONTROLLER), "--boot-timeout", "0", "echo", "x"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
