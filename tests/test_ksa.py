import unittest
from unittest.mock import patch

from collectors.ksa import judgment_digest, page_digest, verify_receipt

ECLI = 'ECLI:NL:RVS:2026:6773'
DOCUMENT = f'''<open-rechtspraak xmlns:rs="http://www.rechtspraak.nl/schema/rechtspraak-1.0">
  <rs:inhoudsindicatie id="{ECLI}:INH">Two licence holders</rs:inhoudsindicatie>
  <rs:uitspraak id="{ECLI}:DOC"><rs:para>Decide within 26 weeks.</rs:para></rs:uitspraak>
</open-rechtspraak>'''.encode()


class CourtReceipt(unittest.TestCase):
    def test_decision_text_document_and_appeal_changes_each_require_review(self):
        page = b'<main>Example decision 900.000 <a>Sanction PDF (334 kB)</a><p>Appeal filed</p></main>'
        expected = page_digest(page)
        for before, after in [(b'900.000', b'90.000'), (b'Sanction', b'Revised'),
                              (b'334 kB', b'335 kB'), (b'filed', b'dismissed')]:
            with self.subTest(change=before), patch('collectors.ksa.download', return_value=page.replace(before, after)):
                with self.assertRaisesRegex(ValueError, "decision text changed"):
                    verify_receipt('decision-link', expected, None)

    def test_official_judgment_is_pinned_to_both_identity_and_complete_text(self):
        expected = {'ecli': ECLI, 'sha256': judgment_digest(DOCUMENT, ECLI)}
        with patch('collectors.ksa.download', return_value=DOCUMENT.replace(b'26 weeks', b'26   weeks')) as fetch:
            verify_receipt('court-link', expected, None)
            fetch.assert_called_once_with('https://data.rechtspraak.nl/uitspraken/content?id=' + ECLI, None)
        for changed in (DOCUMENT.replace(b'26 weeks', b'16 weeks'),
                        DOCUMENT.replace(b'Two licence holders', b'One holder'),
                        DOCUMENT.replace(b':6773:', b':6774:'),
                        b'<html><main>Unavailable</main></html>'):
            with patch('collectors.ksa.download', return_value=changed), self.assertRaises(ValueError):
                verify_receipt('court-link', expected, None)
