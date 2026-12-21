"""Independent durable health records for the three source checks."""
import json
from datetime import datetime, timezone
from pathlib import Path

SOURCES = ('catalog', 'offer_batch', 'rcn_archive', 'rcn_wfs')

def atomic_json(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    tmp.replace(path)


def load_health(data):
    path = data / 'source_health.json'
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8'))
    health = {name: {'status': 'unknown', 'last_success': None, 'last_attempt': None} for name in SOURCES}
    marker = data / 'last_daily_check.json'
    if marker.exists():
        old = json.loads(marker.read_text(encoding='utf-8'))
        for name, field in [('catalog', 'catalog'), ('rcn_wfs', 'rcn')]:
            if old.get(field) == 'checked':
                health[name].update(status='checked', last_success=old['date'], last_attempt=old['date'])
    return health


def due(health, source, today, force=False):
    state = health[source]
    return force or state['status'] != 'checked' or str(state.get('last_success') or '')[:10] != str(today)


def check(health, source, operation, *, now=None):
    stamp = (now or datetime.now(timezone.utc)).isoformat()
    state = health[source]
    state['last_attempt'] = stamp
    try:
        value = operation()
    except Exception as exc:
        state.update(status='failed', error_type=type(exc).__name__)
        print(f'::warning::{source} failed: {type(exc).__name__}: {exc}', flush=True)
        return False, None
    state.update(status='checked', last_success=stamp, error_type=None)
    return True, value


def report_status(health):
    values = {name: state['status'] for name, state in health.items()}
    offers = 'checked' if values['catalog'] == values['offer_batch'] == 'checked' else 'degraded'
    rcn = 'checked' if values['rcn_wfs'] == 'checked' else ('degraded' if values['rcn_archive'] == 'checked' else 'failed')
    return offers, rcn
