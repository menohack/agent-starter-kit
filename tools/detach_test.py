import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

DETACH = str(Path(__file__).resolve().parent / "detach.py")


class Detach(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "AGENT_DETACH_DIR": self.dir.name}

    def tearDown(self):
        self.dir.cleanup()

    def cli(self, *args, **kwargs):
        return subprocess.run([sys.executable, DETACH, *args], env=self.env, capture_output=True, text=True,
                              timeout=60, **kwargs)

    def test_wait_returns_the_exit_code_and_output(self):
        self.assertEqual(0, self.cli("run", "ok", sys.executable, "-c", "print('hello from child')").returncode)
        result = self.cli("wait", "ok", "30")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("hello from child", result.stdout)
        self.assertIn("exited 0", result.stdout)

    def test_nonzero_exit_propagates(self):
        self.cli("run", "bad", sys.executable, "-c", "import sys; sys.exit(3)")
        self.assertEqual(3, self.cli("wait", "bad", "30").returncode)

    def test_missing_command_is_127(self):
        self.cli("run", "nocmd", "definitely-not-a-command-xyz")
        self.assertEqual(127, self.cli("wait", "nocmd", "30").returncode)

    def test_refuses_bad_names(self):
        self.assertNotEqual(0, self.cli("run", "../escape", sys.executable, "-c", "pass").returncode)

    @unittest.skipUnless(os.name == "posix", "process groups are POSIX")
    def test_survives_killing_the_launchers_process_group(self):
        script = "import time; time.sleep(2); print('survived')"
        launcher = subprocess.Popen([sys.executable, DETACH, "run", "survive", sys.executable, "-c", script],
                                    env=self.env, start_new_session=True, stdout=subprocess.DEVNULL)
        launcher.wait(timeout=30)
        try:
            os.killpg(launcher.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        time.sleep(0.2)
        result = self.cli("wait", "survive", "30")
        self.assertEqual(0, result.returncode, result.stdout)
        self.assertIn("survived", result.stdout)


if __name__ == "__main__":
    unittest.main()
