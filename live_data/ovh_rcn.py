"""Publish and import a transaction checkpoint from an isolated ingestion worker."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

FILES = ('changes.parquet', 'manifest.json')
REPO = 'https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction.git'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def watermark(path):
    manifest = json.loads(path.read_text(encoding='utf-8'))
    return pd.to_datetime(manifest['latest_source_version'], utc=True)


def validate_checkpoint(directory):
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    records = pd.read_parquet(directory/'changes.parquet', columns=['source_key', 'source_version'])
    if records.empty or records.source_key.isna().any() or records.source_key.duplicated().any():
        raise RuntimeError('Invalid transaction identities in OVH checkpoint')
    versions = pd.to_datetime(records.source_version, utc=True, errors='coerce')
    if len(records) != manifest['stored_changes'] or versions.max() != watermark(directory/'manifest.json'):
        raise RuntimeError('OVH checkpoint does not match its manifest')
    return records.assign(source_version=versions).set_index('source_key').source_version


def copy_checkpoint(source, target):
    target.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        temporary = target/(name+'.tmp')
        shutil.copyfile(source/name, temporary)
        temporary.replace(target/name)


def read_export(path, destination):
    with tarfile.open(path, 'r:gz') as archive:
        members = {member.name: member for member in archive.getmembers()}
        if set(members) != {*FILES, 'health.json'} or not all(member.isfile() for member in members.values()):
            raise RuntimeError('Invalid OVH transaction export contents')
        for name, member in members.items():
            with archive.extractfile(member) as stream, (destination/name).open('wb') as out:
                shutil.copyfileobj(stream, out)
    health = json.loads((destination/'health.json').read_text(encoding='utf-8'))
    if any(digest(destination/name) != health['sha256'][name] for name in FILES):
        raise RuntimeError('OVH transaction export checksum mismatch')
    return health


def import_checkpoint(data, path, *, now=None):
    now = now or datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary)
        health = read_export(path, source)
        attempt = datetime.fromisoformat(health['last_attempt'])
        if health['status'] != 'checked' or now-attempt > timedelta(hours=30) or attempt > now+timedelta(minutes=5):
            raise RuntimeError(f'OVH transaction source is failed or stale: {health["status"]}, {attempt}')
        incoming = validate_checkpoint(source)
        target = data/'rcn/wfs'
        if (target/'changes.parquet').exists():
            stored = validate_checkpoint(target)
            aligned = incoming.reindex(stored.index)
            if aligned.isna().any() or (aligned < stored).any():
                raise RuntimeError('OVH checkpoint would discard existing transaction versions')
        copy_checkpoint(source, target)
        print(f'Imported OVH transaction checkpoint: {len(incoming)} records, checked {attempt}', flush=True)
        return health


def publish(root):
    from update import get
    from wfs_rcn import update_wfs

    data = root/'market-data'
    current = root/'current'
    attempt = datetime.now(timezone.utc).isoformat()
    health = {'status': 'failed', 'last_attempt': attempt, 'error_type': None}
    try:
        if not data.exists():
            subprocess.run(['git', 'clone', '--depth=1', '--filter=blob:none', '--sparse', '--branch', 'market-data', REPO, str(data)], check=True)
            subprocess.run(['git', '-C', str(data), 'sparse-checkout', 'set', 'rcn'], check=True)
        else:
            subprocess.run(['git', '-C', str(data), 'fetch', '--depth=1', 'origin', 'market-data'], check=True)
            subprocess.run(['git', '-C', str(data), 'reset', '--hard', 'FETCH_HEAD'], check=True)
        target = data/'rcn/wfs'
        if current.exists():
            cached = validate_checkpoint(current)
            remote = validate_checkpoint(target)
            aligned = cached.reindex(remote.index)
            if aligned.notna().all() and (aligned >= remote).all():
                copy_checkpoint(current, target)
            elif not cached.index.isin(remote.index).all() or (cached > remote.reindex(cached.index)).any():
                # Direct fallback and the independent worker may both have
                # observed revisions before their checkpoints are synchronized.
                combined = pd.concat([pd.read_parquet(target/'changes.parquet'), pd.read_parquet(current/'changes.parquet')], ignore_index=True)
                combined['source_version'] = pd.to_datetime(combined.source_version, utc=True).map(lambda value: value.isoformat())
                combined = combined.sort_values('source_version').drop_duplicates('source_key', keep='last')
                combined.to_parquet(target/'changes.parquet', index=False)
                manifest = json.loads((target/'manifest.json').read_text(encoding='utf-8'))
                manifest.update(latest_source_version=combined.source_version.max(), stored_changes=len(combined))
                (target/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        update_wfs(data, get)
        validate_checkpoint(target)
        copy_checkpoint(target, current)
        health.update(status='checked', last_success=datetime.now(timezone.utc).isoformat())
    except Exception as exc:
        health.update(error_type=type(exc).__name__)
        print(f'OVH worker failed: {type(exc).__name__}: {exc}', flush=True)
        if not current.exists():
            raise
    health['sha256'] = {name: digest(current/name) for name in FILES}
    (current/'health.json').write_text(json.dumps(health, indent=2), encoding='utf-8')
    temporary = root/'export.tar.gz.tmp'
    with tarfile.open(temporary, 'w:gz') as archive:
        for name in (*FILES, 'health.json'):
            archive.add(current/name, arcname=name)
    temporary.replace(root/'export.tar.gz')
    return health['status'] == 'checked'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if publish(args.root) else 1)
