import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError

from collectors.acma import EXPORT, NT, licences, refresh, fetch


REGISTER = [{'trading_name':'Example Sports','license_holder':'Example Pty Ltd','url':'https://sports.example',
             'licensing_authority':'Northern Territory Wagering Commission'}]
TERRITORY = '''<table summary="Sports bookmakers and betting exchange operators licensed in the Northern Territory">
<caption>List last updated: 26 Nov 2026.</caption><tr><th>No</th><th>Company</th><th>Trading as</th>
<th>Website</th><th>Comments</th></tr><tr><td>1</td><td>Example Pty Ltd</td><td>Example Sports</td>
<td>https://sports.example</td><td></td></tr></table>'''


class AcmaSource(unittest.TestCase):
    @patch('collectors.acma.time.sleep')
    @patch('collectors.acma.urlopen')
    def test_retry_is_bounded_and_does_not_repeat_denials(self, open_url, sleep):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'official response'
        open_url.side_effect = [TimeoutError(), response]
        self.assertEqual(fetch(EXPORT), b'official response')
        sleep.assert_called_once_with(3)
        open_url.reset_mock()
        open_url.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            fetch(EXPORT)
        self.assertEqual(open_url.call_count, 3)
        open_url.reset_mock()
        open_url.side_effect = HTTPError(EXPORT, 403, 'Denied', None, None)
        with self.assertRaises(HTTPError):
            fetch(EXPORT)
        open_url.assert_called_once()

    def test_active_depends_on_territory_register_match(self):
        row, = licences(REGISTER, TERRITORY, '2026-11-27')
        self.assertEqual((row['url'], row['date'], row['status_as_of']), (NT, '2026-11-27', '2026-11-26'))
        self.assertTrue(row['active'])
        for html in (TERRITORY.replace('Example Pty Ltd', 'Other Pty Ltd'),
                     TERRITORY.replace('<td></td>', '<td>Not currently trading</td>')):
            result, = licences(REGISTER, html, '2026-11-27')
            self.assertNotIn('active', result)

    def test_bookmakers_table_may_have_all_display_numbers_blank(self):
        numbered = TERRITORY.replace('<table ', '<table id="bookmakers" ')
        empty = numbered.replace('<td>1</td>', '<td></td>')
        self.assertEqual(licences(REGISTER, empty, '2026-12-23'),
                         licences(REGISTER, numbered, '2026-12-23'))
        padding = '<tr>' + '<td></td>'*5 + '</tr>'
        self.assertEqual(licences(REGISTER, empty.replace('</table>', padding*2 + '</table>'), '2026-12-23'),
                         licences(REGISTER, numbered, '2026-12-23'))
        for damaged in (empty.replace('</tr><tr>', '</tr>' + padding + '<tr>'),
                        empty.replace('id="bookmakers"', ''),
                        empty.replace('Example Pty Ltd', ''),
                        empty.replace('<td></td>', '', 1),
                        numbered.replace('>1<', '>text<'),
                        empty.replace('</table>', '<tr><td>2</td><td>Other</td><td></td><td></td><td></td></tr></table>')):
            with self.assertRaises(ValueError):
                licences(REGISTER, damaged, '2026-12-23')

    def test_changed_or_empty_input_preserves_reviewed_snapshot(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'acma.json'
            original=json.dumps({'checked_at':'2026-01-01', 'actions':[{'id':'signed-case'}]})
            path.write_text(original)
            for raw,html in ((b'[]',TERRITORY), (json.dumps(REGISTER).encode(),'<html>Unavailable</html>'),
                             (json.dumps(REGISTER*2).encode(),TERRITORY)):
                with self.assertRaises(ValueError):refresh(path,raw,html.encode(),'2026-11-27')
                self.assertEqual(path.read_text(),original)
            refresh(path,json.dumps(REGISTER).encode(),TERRITORY.encode(),'2026-11-27')
            self.assertEqual(json.loads(path.read_text())['actions'],[{'id':'signed-case'}])
