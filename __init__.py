"""HoneyPie: adaptive, psychologically driven honeypot core.

This package provides primitives for:
- Tracking per-attacker behavior and inferred interests
- Maintaining attacker profiles over time
- Generating personalized bait assets that reflect those interests

You can wire these primitives into any surface an attacker might touch
(web app, SMB share, Git server, etc.).
"""

from .profiles import AttackerProfile, InterestEvent, InterestTag
from .bait_engine import BaitEngine, BaitAsset
from .memory_store import InMemoryAttackerStore

__all__ = [
    "AttackerProfile",
    "InterestEvent",
    "InterestTag",
    "BaitEngine",
    "BaitAsset",
    "InMemoryAttackerStore",
]
