"""A pause must protect both historical files and cold/manual collection paths."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from collectors import canadian_registers, operator_warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import model
import refresh
from paused import split_receipts


class PauseTests(unittest.TestCase):
    def test_register_and_direct_cli_cannot_fetch_or_overwrite(self):
        self.assertNotIn("tobique", model.active_regulators(model.ROOT))
        self.assertIn("kahnawake", model.active_regulators(model.ROOT))
        with patch.object(refresh.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "paused"):
                refresh.collect("tobique")
            run.assert_not_called()
        with patch.object(canadian_registers, "urlopen") as fetch, redirect_stderr(StringIO()), \
                patch.object(sys, "argv", ["canadian_registers.py", "tobique"]):
            with self.assertRaises(SystemExit):
                canadian_registers.main()
            fetch.assert_not_called()

    def test_warning_refresh_retains_history_and_only_contacts_malta(self):
        archive = {"checked_at": "2026-12-29", "items": [{"host":"archive.example"}]}
        with TemporaryDirectory() as tmp, patch.object(operator_warnings, "ROOT", Path(tmp)), \
                patch.object(operator_warnings, "urlopen") as fetch, \
                patch.object(operator_warnings, "extract", return_value=[{"host":"new.example"}]):
            path = Path(tmp) / "sources/warnings.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"tobique": archive, "mga": {}}))
            policy = Path(tmp) / "config/paused-regulators.json"
            policy.parent.mkdir()
            policy.write_text(json.dumps(model.PAUSED))
            self.assertEqual(operator_warnings.refresh(), [])
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(fetch.call_args.args[0].full_url, operator_warnings.SOURCES["mga"])
            updated = model.read(path)
            self.assertEqual(updated["tobique"], archive)
            self.assertEqual(updated["mga"]["items"], [{"host":"new.example"}])

    def test_public_receipts_do_not_advance_paused_dates(self):
        status = {"source_checks":{"tobique": "old", "mga": "new"}, "failed_sources":["tobique", "ksa"]}
        warnings = {"tobique":{"checked_at": "saved"}, "mga": {}}
        split_receipts(status, warnings)
        self.assertEqual(status["source_checks"], {"mga":"new"})
        self.assertEqual(status["failed_sources"], ["ksa"])
        self.assertEqual(warnings, {"mga": {}})
        receipt = status["paused_sources"]["tobique"]
        self.assertEqual(receipt["register_checked_at"], "old")
        self.assertEqual(receipt["warnings_checked_at"], "saved")
