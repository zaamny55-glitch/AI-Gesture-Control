"""
Local JSON transaction store for demo analytics.

No SQLite required — pure JSON file storage.
"""

import os
import json
import time


_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data"
)
_TXN_FILE = os.path.join(_DATA_DIR, "transactions.json")


def _ensure_dir():
    os.makedirs(_DATA_DIR, exist_ok=True)


def _load():
    _ensure_dir()
    if not os.path.exists(_TXN_FILE):
        return []
    try:
        with open(_TXN_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def _save(transactions):
    _ensure_dir()
    with open(_TXN_FILE, "w") as f:
        json.dump(transactions, f, indent=2)


def store_transaction(txn_id, service, authenticated,
                      interaction_mode, status="COMPLETE"):
    """Store a completed demo transaction."""
    transactions = _load()
    transactions.append({
        "transaction_id": txn_id,
        "service": service,
        "authenticated": authenticated,
        "interaction_mode": interaction_mode,
        "status": status,
        "timestamp": time.time(),
        "time_str": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    _save(transactions)


def get_all_transactions():
    """Return all stored transactions."""
    return _load()


def get_stats():
    """Return summary statistics."""
    txns = _load()
    total = len(txns)
    authenticated = sum(
        1 for t in txns if t.get("authenticated")
    )
    services = {}
    modes = {}
    for t in txns:
        svc = t.get("service", "Unknown")
        services[svc] = services.get(svc, 0) + 1
        mode = t.get("interaction_mode", "Unknown")
        modes[mode] = modes.get(mode, 0) + 1
    return {
        "total": total,
        "authenticated": authenticated,
        "services": services,
        "modes": modes,
        "recent": txns[-10:] if txns else [],
    }


def clear_transactions():
    """Clear all stored transactions."""
    _save([])
