"""Render browser assets from an existing report JSON without modifying its analysis."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
ASSETS=('report.css','report.js','charts.js')


def render_report(reportdir,edition='weekly'):
    reportdir=Path(reportdir)
    data_file=reportdir/'report.json'
    data=json.loads(data_file.read_text(encoding='utf-8'))
    if edition not in ('weekly','demo'):
        raise ValueError('Unknown presentation edition')
    template=(ROOT/'REPORTS/weekly.html').read_text(encoding='utf-8')
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    page=template.replace('@@WEEK@@',html.escape(data['as_of'])).replace('@@EDITION@@',edition).replace('@@REPORT_DATA@@',payload)
    (reportdir/'index.html').write_text(page,encoding='utf-8')
    for asset in ASSETS:
        shutil.copy2(ROOT/'REPORTS'/asset,reportdir/asset)
    revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    # Git stores canonical LF text; Windows worktree conversion must not change the recorded digest.
    hashes={'report.json':hashlib.sha256(data_file.read_bytes().replace(b'\r\n',b'\n')).hexdigest()}
    for name in ('candidates.json','index.html',*ASSETS):
        path=reportdir/name
        if path.exists(): hashes[name]=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    (reportdir/'presentation-revision.txt').write_text(
        f'Presentation code revision: {revision}\nAnalysis revision: {data["code_revision"]}\nEdition: {edition}\nText SHA-256 uses canonical LF line endings.\n'
        +''.join(f'{name}: {digest}\n' for name,digest in hashes.items()),encoding='utf-8')


def render_archive(site):
    site=Path(site); entries=[]
    for folder in sorted((site/'weeks').iterdir(),reverse=True):
        if not (folder/'report.json').exists(): continue
        data=json.loads((folder/'report.json').read_text(encoding='utf-8'))
        entries.append((folder.name,data['coverage']['observed_n'],data['headline']['published_index']))
    if not entries: raise RuntimeError('No complete publication vintage')
    latest=entries[0][0]
    demo=site/'demo'/'2026-12-20'/'index.html'
    demo_link='<a class="button secondary" href="demo/2026-12-20/">Interactive product demo ↗</a>' if demo.exists() else ''
    archive_rows=''.join(
        f'<a class="edition" href="weeks/{html.escape(date)}/"><div><strong>Week ending {html.escape(date)}</strong>'
        f'<span>{count:,} observed developer units</span></div><div><span>Matched index</span><strong>{index:.2f}</strong></div><b>View report →</b></a>'
        if index is not None else f'<a class="edition" href="weeks/{html.escape(date)}/"><div><strong>Week ending {html.escape(date)}</strong><span>{count:,} observed developer units</span></div><div><span>Matched index</span><strong>Withheld</strong></div><b>View report →</b></a>'
        for date,count,index in entries
    )
    template=(ROOT/'REPORTS/archive.html').read_text(encoding='utf-8')
    page=template.replace('@@LATEST@@',html.escape(latest)).replace('@@DEMO_LINK@@',demo_link).replace('@@EDITIONS@@',archive_rows)
    (site/'archive.html').write_text(page,encoding='utf-8')
    (site/'index.html').write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="0;url=weeks/{latest}/"><title>Warsaw Market Intelligence</title><p><a href="weeks/{latest}/">Open latest weekly report</a></p><p><a href="archive.html">Publication archive</a></p></html>',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report-dir',type=Path)
    parser.add_argument('--edition',choices=['weekly','demo'],default='weekly')
    parser.add_argument('--archive-site',type=Path)
    args=parser.parse_args()
    if not args.report_dir and not args.archive_site: parser.error('Provide a report directory or archive site')
    if args.report_dir: render_report(args.report_dir,args.edition)
    if args.archive_site: render_archive(args.archive_site)
