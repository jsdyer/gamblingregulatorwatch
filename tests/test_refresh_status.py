import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import refresh


class RefreshStatus(unittest.TestCase):
    def test_full_check_waits_for_notice_indexes_and_warnings(self):
        ok = subprocess.CompletedProcess([], 0)
        with TemporaryDirectory() as tmp, patch.object(refresh, 'ROOT', Path(tmp)), \
                patch.object(refresh, 'collect', return_value=('ksa', True)):
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/regulators.json').write_text('["ksa"]')
            (root/'sources').mkdir()
            path = root/'sources/check.json'
            path.write_text('{"checked_at":"previous"}')
            for status, warning, complete in [('unavailable', ok, False),
                                               ('ok', subprocess.TimeoutExpired('warnings', 180), False),
                                               ('ok', ok, True)]:
                (root/'sources/notice-index.json').write_text(json.dumps({
                    'sources':[{'regulator':'ksa', 'availability':status}]}))
                with patch.object(refresh.subprocess, 'run', side_effect=[ok, warning]):
                    refresh.main()
                result = json.loads(path.read_text())
                self.assertEqual(result['source_checks']['ksa'], result['last_attempt'])
                self.assertEqual(result['checked_at'], result['last_attempt'] if complete else 'previous')
