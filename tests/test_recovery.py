import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_ask_flow_mock import FAKE_OPENCODE


class RecoveryTest(unittest.TestCase):
    def test_corrupted_thread_state_is_replaced_on_next_ask(self) -> None:
        from codex2opencode.cli import main
        from codex2opencode.threading import make_thread_key

        with tempfile.TemporaryDirectory() as temp_dir:
            state_root = Path(temp_dir) / "state"
            workspace = Path(temp_dir) / "workspace"
            bin_dir = Path(temp_dir) / "bin"
            workspace.mkdir()
            bin_dir.mkdir()

            fake_opencode = bin_dir / "opencode"
            fake_opencode.write_text(FAKE_OPENCODE, encoding="utf-8")
            fake_opencode.chmod(0o755)

            thread_key = make_thread_key(str(workspace), None)
            state_path = state_root / "threads" / f"{thread_key}.json"
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text("{bad json", encoding="utf-8")

            env = {
                "CODEX2OPENCODE_HOME": str(state_root),
                "CODEX2OPENCODE_OPENCODE_BIN": str(fake_opencode),
            }
            with mock.patch.dict(os.environ, env, clear=False), mock.patch("sys.stdout.write"):
                exit_code = main(["ask", "--prompt", "hello", "--workspace", str(workspace)])

            state = json.loads(state_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(state["opencode_session_id"], "ses_new")

    def test_missing_export_after_run_raises_session_error(self) -> None:
        from codex2opencode.cli import main
        from codex2opencode.errors import EXIT_SESSION_ERROR

        with tempfile.TemporaryDirectory() as temp_dir:
            state_root = Path(temp_dir) / "state"
            workspace = Path(temp_dir) / "workspace"
            bin_dir = Path(temp_dir) / "bin"
            workspace.mkdir()
            bin_dir.mkdir()

            fake_opencode = bin_dir / "opencode"
            fake_opencode.write_text(FAKE_OPENCODE, encoding="utf-8")
            fake_opencode.chmod(0o755)

            env = {
                "CODEX2OPENCODE_HOME": str(state_root),
                "CODEX2OPENCODE_OPENCODE_BIN": str(fake_opencode),
                "OPENCODE_FAKE_MISSING_EXPORT": "ses_new",
            }
            with mock.patch.dict(os.environ, env, clear=False), mock.patch("sys.stdout.write"), mock.patch("sys.stderr.write"):
                exit_code = main(["ask", "--prompt", "hello", "--workspace", str(workspace)])

        self.assertEqual(exit_code, EXIT_SESSION_ERROR)
