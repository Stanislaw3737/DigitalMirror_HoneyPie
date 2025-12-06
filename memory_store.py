from __future__ import annotations

from datetime import datetime
from typing import Dict

from .profiles import AttackerProfile, InterestEvent, infer_tags_from_raw_event


class InMemoryAttackerStore:
    """Simple in-memory store for attacker profiles.

    This is intended for prototyping and unit tests. In a real system you'd
    back this with Redis, a database, or your SIEM.
    """

    def __init__(self) -> None:
        self._profiles: Dict[str, AttackerProfile] = {}

    def get_or_create_profile(self, attacker_id: str, now: datetime | None = None) -> AttackerProfile:
        if attacker_id not in self._profiles:
            t = now or datetime.utcnow()
            self._profiles[attacker_id] = AttackerProfile(
                attacker_id=attacker_id,
                first_seen=t,
                last_seen=t,
            )
        return self._profiles[attacker_id]

    def record_raw_event(self, attacker_id: str, raw_event_type: str, raw_metadata: Dict[str, str]) -> AttackerProfile:
        """Ingest a raw telemetry event and update the attacker profile.

        This is the main "hot path" you integrate with your logs.
        """

        profile = self.get_or_create_profile(attacker_id)
        tags = infer_tags_from_raw_event(raw_event_type, raw_metadata)
        event = InterestEvent(
            attacker_id=attacker_id,
            timestamp=datetime.utcnow(),
            raw_event_type=raw_event_type,
            raw_metadata=raw_metadata,
            inferred_tags=tags,
        )
        profile.observe(event)
        return profile

    def all_profiles(self) -> Dict[str, AttackerProfile]:
        return dict(self._profiles)
