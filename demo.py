from __future__ import annotations

"""Tiny demo for the HoneyPie core.

Run this with `python -m honeypie.demo` after installing the package in editable
mode (`pip install -e .` from the project root).

This simulates an attacker probing for M&A docs and prod credentials and shows
how the system responds with personalized bait.
"""

from pprint import pprint

from .bait_engine import BaitEngine
from .memory_store import InMemoryAttackerStore


def main() -> None:
    store = InMemoryAttackerStore()
    engine = BaitEngine(base_root="/corp/CONFIDENTIAL")

    attacker_id = "attacker-192.0.2.42"  # normally this is NOT just an IP; include more fingerprinting.

    # Simulate some reconnaissance behavior.
    store.record_raw_event(
        attacker_id,
        raw_event_type="http_request",
        raw_metadata={
            "path": "/files/dealroom/Alpha-Zeta-M&A-summary-v3.pdf",
            "query": "dl=1",
        },
    )

    store.record_raw_event(
        attacker_id,
        raw_event_type="http_request",
        raw_metadata={
            "path": "/secrets/prod-vault-root-token.txt",
        },
    )

    profile = store.get_or_create_profile(attacker_id)

    print("=== Attacker profile ===")
    pprint(profile)

    print("\n=== Generated bait assets ===")
    assets = engine.generate_bait(profile, limit=3)
    for asset in assets:
        pprint(asset)


if __name__ == "__main__":  # pragma: no cover
    main()
