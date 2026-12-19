import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from collectors import cga


class CGACertificateTests(unittest.TestCase):
    def row(self):
        return {'entity': 'Example N.V.', 'company_registration': '12345',
                'licence_id': 'OGL/2024/1/2', 'date': '2025-12-24', 'url': 'https://regulator.example/licences.pdf#page=2',
                'status': 'Indefinite'}

    def certificate(self, status='Active', entity='Example N.V.'):
        return f"""<h1>Certificate B2C</h1><p>Application status: Granted. License status: {status}.</p>
            <p>This is to certify that {entity}, a company incorporated under the laws of Curaçao with
            Company Number <b>12345 </b>is licensed by the Curaçao Gaming Control Board since 20/Jul/2024 to
            offer games of chance under license number OGL/2024/1/2 in accordance with the LOK.</p>""".encode()

    def test_independent_certificate_observation_has_its_own_date(self):
        row = self.row()
        cga.apply_certificate(row, 'https://cert.cga.cw/token?id=2', self.certificate(), '2026-11-27')
        self.assertTrue(row['active'])
        self.assertEqual((row['date'], row['date_basis']), ('2026-11-27', 'observed'))
        self.assertEqual((row['licensed_since'], row['issued_date']), ('2024-07-20', '2025-12-24'))
        self.assertEqual(row['register_status'], 'Indefinite')

    def test_suspended_certificate_overrides_earlier_roster_status(self):
        row = self.row()
        cga.apply_certificate(row, 'https://cert.cga.cw/token?id=2', self.certificate('Suspended'), '2026-11-27')
        self.assertFalse(row['active'])
        self.assertEqual(row['status'], 'Suspended')

    def test_unclassified_certificate_status_does_not_imply_inactivity(self):
        row = self.row()
        cga.apply_certificate(row, 'https://cert.cga.cw/token?id=2', self.certificate('Pending review'), '2026-11-27')
        self.assertNotIn('active', row)

    def test_certificate_identity_and_source_must_match(self):
        with self.assertRaises(ValueError):
            cga.apply_certificate(self.row(), 'https://cert.cga.cw/token?id=2', self.certificate(entity='Similar N.V.'), '2026-11-27')
        with self.assertRaises(ValueError):
            cga.apply_certificate(self.row(), 'https://cert.cga.cw/token?id=2', b'<html>Service unavailable</html>', '2026-11-27')
        with self.assertRaises(ValueError):
            cga.apply_certificate(self.row(), 'https://example.org/token?id=2', self.certificate(), '2026-11-27')

    @patch('collectors.cga.time.sleep')
    @patch('collectors.cga.urlopen')
    def test_transient_certificate_errors_retry_with_a_limit(self, fetch, sleep):
        url = 'https://cert.cga.cw/token?id=2'
        failed = HTTPError(url, 525, 'Handshake failed', None, None)
        response = MagicMock()
        response.__enter__.return_value.geturl.return_value = url
        response.__enter__.return_value.read.return_value = self.certificate()
        fetch.side_effect = [failed, response]
        self.assertEqual(cga.download(url), self.certificate())
        sleep.assert_called_once_with(3)
        fetch.reset_mock()
        fetch.side_effect = failed
        with self.assertRaises(HTTPError):
            cga.download(url)
        self.assertEqual(fetch.call_count, 3)

    @patch('collectors.cga.time.sleep')
    @patch('collectors.cga.urlopen')
    def test_denials_and_insecure_redirects_fail_immediately(self, fetch, sleep):
        url = 'https://cert.cga.cw/token?id=2'
        fetch.side_effect = HTTPError(url, 403, 'Denied', None, None)
        with self.assertRaises(HTTPError):
            cga.download(url)
        fetch.side_effect = None
        fetch.return_value.__enter__.return_value.geturl.return_value = 'http://cert.cga.cw/token?id=2'
        with self.assertRaises(ValueError):
            cga.download(url)
        sleep.assert_not_called()

    url = 'https://cert.cga.cw/token?id=2'
    permit = 'OGL/2024/1/2'

    def links(self, licence='2026-01-01', enforcement='2025-12-01'):
        lic, act = licence.replace('-', ''), enforcement.replace('-', '')
        return (f'<a href="{cga.PDF_DIRECTORY}{lic}_{lic}_ogl_registry.pdf">Online gaming licenses</a>'
                f'<a href="{cga.PDF_DIRECTORY}{act}_{act}_enforcement_register.pdf">Enforcement register</a>').encode()

    def roster(self):
        return cga.licences([(2, (self.permit, 'Example N.V.', 'B2C', '12345',
                                '24-Dec-25', 'N/A', 'Indefinite'))],
                            'https://regulator.example/licences.pdf', '2026-01-01')

    def test_legacy_failure_repeat_and_recovery(self):
        legacy = self.roster()
        cga.apply_certificate(legacy[0], self.url, self.certificate(), '2026-01-01')
        previous = dict(licences=legacy)
        for attempt, exc in [('2026-01-02', HTTPError(self.url, 522, 'private message', None, None)),
                             ('2026-01-03', TimeoutError('private message'))]:
            rows = self.roster()
            with patch.object(cga, 'download', side_effect=exc):
                check = cga.check_certificate(rows, self.permit, self.url, attempt, previous)
            self.assertEqual(rows, self.roster())
            self.assertNotIn('active', rows[0])
            self.assertEqual(rows[0]['date_basis'], 'issued')
            self.assertEqual(check['state'], 'unavailable')
            self.assertEqual(check['attempted'], attempt)
            self.assertEqual((check['last_verified'], check['last_status']), ('2026-01-01', 'Active'))
            self.assertNotIn('private message', json.dumps(check))
            previous = dict(licences=rows, certificate_checks=[check])
        rows = self.roster()
        with patch.object(cga, 'download', return_value=self.certificate('Suspended')):
            check = cga.check_certificate(rows, self.permit, self.url, '2026-01-04', previous)
        self.assertEqual(check['state'], 'verified')
        self.assertIsNone(check['reason'])
        self.assertEqual((check['last_verified'], check['last_status']), ('2026-01-04', 'Suspended'))
        self.assertFalse(rows[0]['active'])
        self.assertEqual(rows[0]['date_basis'], 'observed')

    def test_conflicting_or_future_certificate_does_not_promote_a_licence(self):
        for body in (self.certificate()+self.certificate('Suspended'),
                     self.certificate().replace(b'20/Jul/2024', b'20/Jul/2040')):
            rows = self.roster()
            with patch.object(cga, 'download', return_value=body):
                result = cga.check_certificate(rows, self.permit, self.url, '2026-01-03', {})
            self.assertEqual(result['state'], 'invalid')
            self.assertEqual(rows, self.roster())

    def test_mismatch_never_carries_status_to_a_different_holder(self):
        legacy = self.roster()
        cga.apply_certificate(legacy[0], self.url, self.certificate(), '2026-01-01')
        for mutation in (dict(entity='Different N.V.'), dict(company_registration='22'),
                         dict(url=self.url+'0'), dict(date='2038-01-01')):
            rows = self.roster()
            previous = dict(licences=[dict(legacy[0], **mutation)])
            with patch.object(cga, 'download', return_value=self.certificate(entity='Other N.V.')):
                check = cga.check_certificate(rows, self.permit, self.url, '2026-01-03', previous)
            self.assertEqual(rows, self.roster())
            self.assertEqual(check['state'], 'invalid')
            self.assertIsNone(check['last_verified'])
            self.assertIsNone(check['last_status'])

    def test_missing_duplicated_or_supplier_number_never_receives_an_overlay(self):
        supplier = self.roster()
        supplier[0]['scope'] = 'Online gaming · B2B.'
        with patch.object(cga, 'download') as fetch:
            for rows in ([], self.roster()*2, supplier):
                check = cga.check_certificate(rows, self.permit, self.url, '2026-01-02', {})
                self.assertEqual(check['state'], 'invalid')
            with self.assertRaises(ValueError):
                cga.check_certificate(self.roster(), self.permit, 'https://other.example/', '2026-01-02', {})
            fetch.assert_not_called()

    @patch('collectors.cga.extract_document')
    @patch('collectors.cga.download')
    def test_roster_publish_does_not_depend_on_every_certificate(self, fetch, extract):
        second = 'OGL/2024/1/3'
        second_url = 'https://cert.cga.cw/token?id=3'
        fetch.side_effect = [self.links(),
                             b'roster', b'actions', TimeoutError(), self.certificate().replace(b'2024/1/2', b'2024/1/3')]
        extract.side_effect = [('2026-01-01', [(2, (permit, 'Example N.V.', 'B2C', '12345',
                                                    '24-Dec-25', 'N/A', 'Indefinite'))
                                              for permit in (self.permit, second)]),
                               ('2025-12-01', [(1, ('OGL/2024/1/5', 'Other N.V.', '3456',
                                                    'June 12, 2025', 'Suspended'))])]
        records = cga.collect({self.permit:self.url, second:second_url})
        self.assertEqual(len(records['actions']), 1)
        self.assertEqual([r['state'] for r in records['certificate_checks']], ['unavailable', 'verified'])
        self.assertEqual([r['date_basis'] for r in records['licences']], ['issued','observed'])
        self.assertNotIn('active', records['licences'][0])
        self.assertTrue(records['licences'][1]['active'])

    @patch('collectors.cga.extract_document')
    @patch('collectors.cga.download')
    def test_regressing_or_future_pdf_preserves_entire_previous_snapshot(self, fetch, extract):
        previous = dict(source_versions={k:{'as_of':'2026-01-01'} for k in ('licences', 'actions')})
        with TemporaryDirectory() as directory:
            out = Path(directory) / 'cga.json'
            out.write_text(json.dumps(previous))
            for dates in (('2025-12-30','2026-01-01'),('2026-01-01','2025-12-30'),('2999-01-01','2026-01-01')):
                fetch.return_value = self.links(*dates)
                extract.side_effect = [(day, []) for day in dates]
                with self.assertRaisesRegex(ValueError, 'Unexpected CGA'):
                    cga.refresh(out)
                self.assertEqual(out.read_text(), json.dumps(previous))

    @patch('collectors.cga.download')
    def test_document_identity_and_edition_must_agree(self, fetch):
        for bad in (self.links() + self.links('2026-01-02'),
                    self.links().replace(b'gamingcontrol.spin-cdn.com', b'unexpected.example')):
            fetch.reset_mock()
            fetch.return_value = bad
            with self.assertRaises(ValueError):
                cga.collect({})
            fetch.assert_called_once_with(cga.REGISTER)
        fetch.return_value = self.links()
        with patch.object(cga, 'extract_document', side_effect=[('2026-01-02', []), ('2025-12-01', [])]):
            with self.assertRaisesRegex(ValueError, 'Unexpected CGA licences edition'):
                cga.collect({})

    def test_source_failure_leaves_previous_file_byte_identical(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / 'cga.json'
            previous = json.dumps({'licences': [{'entity': 'Earlier record'}], 'actions': []}).encode()
            out.write_bytes(previous)
            with patch.object(cga, 'download', side_effect=TimeoutError('source timeout')):
                with self.assertRaises(TimeoutError):
                    cga.refresh(out)
            self.assertEqual(out.read_bytes(), previous)
            self.assertEqual(list(Path(directory).iterdir()), [out])

    def test_parse_or_write_failure_leaves_previous_file_byte_identical(self):
        with TemporaryDirectory() as directory:
            out = Path(directory) / 'cga.json'
            previous = b'{"licences":[],"actions":[]}'
            out.write_bytes(previous)
            with patch.object(cga, 'collect', side_effect=ValueError('unrecognised register layout')):
                with self.assertRaises(ValueError):
                    cga.refresh(out)
            with patch.object(cga, 'collect', return_value={'licences': [object()], 'actions': []}):
                with self.assertRaises(TypeError):
                    cga.refresh(out)
            self.assertEqual(out.read_bytes(), previous)
            self.assertEqual(list(Path(directory).iterdir()), [out])


if __name__ == '__main__':
    unittest.main()
