import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / 'plugin'))
import cct_update as update


class UpdateTests(unittest.TestCase):
    def test_version_newer(self):
        self.assertTrue(update.version_newer('0.4.12', '0.4.11'))
        self.assertFalse(update.version_newer('0.4.11', '0.4.11'))
        self.assertFalse(update.version_newer('0.4.10', '0.4.11'))

    def test_check_for_update_reports_available_release(self):
        payload = [
            {
                'tag_name': 'v0.9.8',
                'name': 'CCT v0.9.8',
                'html_url': 'https://github.com/denialhost/cpanel-cleanup-tool/releases/tag/v0.9.8',
                'published_at': '2026-12-10T00:00:00Z',
                'draft': False,
                'prerelease': False,
                'assets': [
                    {'name': 'cct-0.9.8.tar.gz'},
                    {'name': 'SHA256SUMS'},
                    {'name': 'install-cct.sh'},
                    {'name': 'VERSION'},
                ],
            },
            {
                'tag_name': 'v0.9.9',
                'name': 'CCT v0.9.9',
                'html_url': 'https://github.com/denialhost/cpanel-cleanup-tool/releases/tag/v0.9.9',
                'published_at': '2026-12-11T00:00:00Z',
                'draft': False,
                'prerelease': True,
                'assets': [
                    {'name': 'cct-0.9.9.tar.gz'},
                    {'name': 'SHA256SUMS'},
                    {'name': 'install-cct.sh'},
                    {'name': 'VERSION'},
                ],
            },
        ]
        with patch.object(update, '_http_get', return_value=json.dumps(payload).encode('utf-8')):
            result = update.check_for_update('0.4.11')
        self.assertTrue(result['update_available'])
        self.assertEqual(result['latest'], '0.9.9')
        self.assertEqual(result['installed'], '0.4.11')
        self.assertTrue(result['prerelease'])

    def test_apply_update_rejects_non_newer_version(self):
        with patch.object(os, 'geteuid', return_value=0, create=True):
            with self.assertRaises(update.CleanupError):
                update.apply_update('0.4.11', current='0.4.11')

    def test_apply_update_rejects_non_root(self):
        with patch.object(os, 'geteuid', return_value=1000, create=True):
            with self.assertRaises(update.CleanupError):
                update.apply_update('9.9.9', current='0.4.11')


if __name__ == '__main__':
    unittest.main()
