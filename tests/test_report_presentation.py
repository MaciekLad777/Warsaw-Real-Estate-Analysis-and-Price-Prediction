import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ANALYTICS.report_presentation import render_report, render_archive, ASSETS

class PresentationTests(unittest.TestCase):
    def test_presentation_preserves_analytical_files_and_escapes_payload(self):
        with TemporaryDirectory() as tmp:
            directory=Path(tmp)
            data={'as_of':'2026-12-20','code_revision':'frozen','dangerous':'</script><img src=x>'}
            (directory/'report.json').write_text(json.dumps(data),encoding='utf-8')
            (directory/'candidates.json').write_text('[{"unit_id":"a"}]',encoding='utf-8')
            files=['report.json','candidates.json']
            hashes={name:hashlib.sha256((directory/name).read_bytes()).hexdigest() for name in files}
            render_report(directory,'demo')
            self.assertEqual(hashes,{name:hashlib.sha256((directory/name).read_bytes()).hexdigest() for name in files})
            page=(directory/'index.html').read_text(encoding='utf-8')
            self.assertIn('data-edition="demo"',page)
            self.assertIn('\\u003c/script>',page)
            self.assertTrue(all((directory/asset).stat().st_size>100 for asset in ASSETS))
            self.assertIn(hashes['report.json'],(directory/'presentation-revision.txt').read_text())
    def test_archive_uses_latest_actual_week_and_links_separate_demo(self):
        with TemporaryDirectory() as tmp:
            site=Path(tmp)
            for week in ('2026-12-13','2026-12-20'):
                folder=site/'weeks'/week;folder.mkdir(parents=True)
                (folder/'report.json').write_text(json.dumps({'coverage':{'observed_n':10},'headline':{'published_index':100}}))
            demo=site/'demo'/'2026-12-20'
            demo.mkdir(parents=True);(demo/'index.html').write_text('demo')
            render_archive(site)
            self.assertIn('url=weeks/2026-12-20/',(site/'index.html').read_text())
            self.assertIn('demo/2026-12-20/',(site/'archive.html').read_text())

if __name__=='__main__': unittest.main()
