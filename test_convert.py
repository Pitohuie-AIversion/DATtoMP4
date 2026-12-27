import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from convert import convert_verified


class ConversionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "VCD sample.DAT"
        self.target = self.source.with_suffix(".mp4")
        self.target.write_bytes(b"original")

    def simulate(self, encode_error=False, verify_code=0, verify_errors=""):
        def run(cmd, **kwargs):
            if kwargs.get("check"):
                self.candidate = Path(cmd[-1])
                self.candidate.write_bytes(b"encoded")
                if encode_error:
                    raise subprocess.CalledProcessError(1, cmd)
                return subprocess.CompletedProcess(cmd, 0)
            self.assertEqual(self.target.read_bytes(), b"original")
            self.assertEqual(Path(cmd[cmd.index("-i") + 1]), self.candidate)
            kwargs["stderr"].write(verify_errors)
            return subprocess.CompletedProcess(cmd, verify_code)

        with patch("convert.subprocess.run", side_effect=run):
            convert_verified(self.source, self.target)

    def test_failures_keep_existing_output_and_remove_staging(self):
        for kwargs in ({"encode_error": True}, {"verify_code": 1}, {"verify_errors": "bad frame"}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(SystemExit) as failure:
                    self.simulate(**kwargs)
                self.assertEqual(failure.exception.code, 1)
                self.assertEqual(self.target.read_bytes(), b"original")
                self.assertFalse(self.candidate.parent.exists())
        self.assertEqual(self.target.with_suffix(".mp4.verify.log").read_text(), "bad frame")

    def test_success_replaces_output(self):
        self.simulate()
        self.assertEqual(self.target.read_bytes(), b"encoded")
        self.assertFalse(self.candidate.parent.exists())
