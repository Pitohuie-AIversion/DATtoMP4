import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from convert import check_integrity, convert_verified, main

POWERSHELL = shutil.which("pwsh")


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

    def symlink(self, link, target, *, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows account cannot create symbolic links")
            raise

    def test_cli_rejects_output_link_before_writing_source_log(self):
        self.source.write_bytes(b"source")
        log = self.source.with_suffix(".log")
        self.target.rename(log)
        self.symlink(self.target, log.name)
        with patch("sys.argv", ["convert.py", str(self.source)]), patch("convert.check_ffmpeg") as check:
            with self.assertRaises(SystemExit) as failure:
                main()
        self.assertEqual(failure.exception.code, 2)
        check.assert_not_called()
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(log.read_bytes(), b"original")

    def test_direct_conversion_rejects_output_links_including_dangling(self):
        self.source.write_bytes(b"source")
        verify = self.target.with_suffix(".mp4.verify.log")
        self.target.unlink()
        self.symlink(self.target, verify.name)
        for exists in (False, True):
            with self.subTest(exists=exists):
                if exists:
                    verify.write_bytes(b"original")
                with patch("convert.convert_file") as encode, self.assertRaises(ValueError):
                    convert_verified(self.source, self.target)
                encode.assert_not_called()
                self.assertTrue(self.target.is_symlink())
                self.assertEqual(verify.exists(), exists)
                if exists:
                    self.assertEqual(verify.read_bytes(), b"original")

    def test_directory_alias_cannot_turn_media_into_a_log(self):
        self.source.write_bytes(b"source")
        alias = self.source.parent / "directory-link"
        self.symlink(alias, self.source.parent, directory=True)
        with patch("convert.subprocess.run") as run, self.assertRaises(ValueError):
            check_integrity(self.source, alias / self.source.name)
        run.assert_not_called()
        self.assertEqual(self.source.read_bytes(), b"source")

    def test_source_link_chain_through_log_is_not_redirected(self):
        log = self.source.with_suffix(".log")
        self.symlink(log, self.target.name)
        self.symlink(self.source, log.name)
        with patch("convert.subprocess.run") as run, self.assertRaises(ValueError):
            check_integrity(self.source, log)
        run.assert_not_called()
        self.assertTrue(log.is_symlink())
        self.assertEqual(self.source.read_bytes(), b"original")

    def test_direct_conversion_rejects_input_named_as_verification_log(self):
        verify = self.target.with_suffix(".mp4.verify.log")
        verify.write_bytes(b"source")
        with patch("convert.convert_file") as encode, self.assertRaises(ValueError):
            convert_verified(verify, self.target)
        encode.assert_not_called()
        self.assertEqual(verify.read_bytes(), b"source")

    @unittest.skipUnless(POWERSHELL, "pwsh required")
    def test_powershell_rejects_output_and_input_links_before_logging(self):
        script = Path(__file__).resolve().with_name("convert.ps1")
        log = self.source.with_suffix(".log")
        log.write_bytes(b"original")
        for link in (self.source, self.target):
            with self.subTest(link=link.name):
                self.source.write_bytes(b"source")
                self.target.write_bytes(b"target")
                link.unlink()
                self.symlink(link, log.name)
                result = subprocess.run(
                    [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(script),
                     "-InputFile", str(self.source)], capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"Refusing", result.stderr)
                self.assertTrue(link.is_symlink())
                self.assertEqual(log.read_bytes(), b"original")
                link.unlink()

    def test_integrity_log_cannot_truncate_previous_output(self):
        log = self.source.with_suffix(".log")
        os.link(self.target, log)
        with patch("convert.subprocess.run", return_value=subprocess.CompletedProcess([], 1)):
            check_integrity(self.source, log)
        self.assertEqual(self.target.read_bytes(), b"original")
        self.assertEqual(log.read_bytes(), b"")

    def test_verification_log_cannot_truncate_source(self):
        self.source.write_bytes(b"source")
        log = self.target.with_suffix(".mp4.verify.log")
        os.link(self.source, log)
        with self.assertRaises(SystemExit):
            self.simulate(verify_errors="bad frame")
        self.assertEqual(self.source.read_bytes(), b"source")
        self.assertEqual(self.target.read_bytes(), b"original")
        self.assertEqual(log.read_text(), "bad frame")

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg integration test")
    def test_audio_only_file_cannot_replace_video(self):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono:d=1",
             "-f", "wav", str(self.source)], check=True,
        )
        with self.assertRaises(SystemExit):
            convert_verified(self.source, self.target)
        self.assertEqual(self.target.read_bytes(), b"original")
        self.assertTrue(self.target.with_suffix(".mp4.verify.log").stat().st_size)

    @unittest.skipUnless(POWERSHELL and shutil.which("ffmpeg"), "pwsh and FFmpeg required")
    def test_powershell_keeps_source_and_output_with_linked_logs(self):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono:d=1",
             "-f", "wav", str(self.source)], check=True,
        )
        original = self.source.read_bytes()
        os.link(self.target, self.source.with_suffix(".log"))
        verify = self.target.with_suffix(".mp4.verify.log")
        os.link(self.source, verify)
        # Only stub the informational probe. Both decoding passes use FFmpeg.
        env = dict(os.environ, DAT_SCRIPT=str(Path(__file__).resolve().with_name("convert.ps1")),
                   DAT_SOURCE=str(self.source))
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command",
             "function ffprobe {}\n& $env:DAT_SCRIPT -InputFile $env:DAT_SOURCE"],
            env=env, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.target.read_bytes(), b"original")
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse(verify.samefile(self.source))
        self.assertTrue(verify.stat().st_size)
