import unittest
from unittest.mock import patch

from collectors.ksa import judgment_digest, verify_receipt

ECLI = 'ECLI:NL:RVS:2026:6773'
DOCUMENT = f'''<open-rechtspraak xmlns:rs="http://www.rechtspraak.nl/schema/rechtspraak-1.0">
  <rs:inhoudsindicatie id="{ECLI}:INH">Two licence holders</rs:inhoudsindicatie>
  <rs:uitspraak id="{ECLI}:DOC"><rs:para>Decide within 26 weeks.</rs:para></rs:uitspraak>
</open-rechtspraak>'''.encode()


class CourtReceipt(unittest.TestCase):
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
