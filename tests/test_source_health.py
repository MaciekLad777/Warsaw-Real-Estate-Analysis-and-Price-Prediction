import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from live_data.source_health import load_health, check, due, atomic_json, report_status

NOW=datetime(2026,12,21,8,tzinfo=timezone.utc)

def broken(): raise TimeoutError('simulated outage')

class SourceHealthTests(unittest.TestCase):
    def test_isolated_wfs_failure_and_retry(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); health=load_health(root)
            for source in ['catalog','offer_batch','rcn_archive']:
                self.assertTrue(check(health,source,lambda: 'saved',now=NOW)[0])
            self.assertFalse(check(health,'rcn_wfs',broken,now=NOW)[0])
            self.assertEqual(report_status(health),('checked','degraded'))
            atomic_json(root/'source_health.json',health); health=load_health(root)
            self.assertFalse(due(health,'catalog',NOW.date())); self.assertTrue(due(health,'rcn_wfs',NOW.date()))
            self.assertTrue(check(health,'rcn_wfs',lambda:None,now=NOW)[0]); self.assertEqual(report_status(health),('checked','checked'))
    def test_both_registry_sources_down(self):
        with TemporaryDirectory() as tmp:
            health=load_health(Path(tmp))
            for source in ['catalog','offer_batch']: check(health,source,lambda:None,now=NOW)
            for source in ['rcn_archive','rcn_wfs']: check(health,source,broken,now=NOW)
            self.assertEqual(report_status(health),('checked','failed'))
    def test_catalog_failure_does_not_erase_success(self):
        with TemporaryDirectory() as tmp:
            health=load_health(Path(tmp)); check(health,'catalog',lambda:None,now=NOW)
            check(health,'catalog',broken,now=NOW); self.assertEqual(health['catalog']['last_success'],NOW.isoformat()); self.assertTrue(due(health,'catalog',NOW.date()))
    def test_legacy_marker_migration(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); atomic_json(root/'last_daily_check.json',{'date':'2026-12-20','catalog':'checked','rcn':'checked'})
            h=load_health(root); self.assertEqual(h['catalog']['last_success'],'2026-12-20'); self.assertEqual(h['rcn_archive']['status'],'unknown')

if __name__=='__main__': unittest.main()
