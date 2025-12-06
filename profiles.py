from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass(frozen=True)
class InterestTag:
    """Semantic tag representing an attacker interest.

    Examples: "m_and_a", "source_code", "prod_credentials", "pii", "crypto_wallets".
    """

    name: str
    weight: float = 1.0


@dataclass
class InterestEvent:
    """Single observation of attacker behavior.

    This is your translation layer from raw telemetry into semantic signals.
    """

    attacker_id: str
    timestamp: datetime
    raw_event_type: str
    raw_metadata: Dict[str, str] = field(default_factory=dict)
    inferred_tags: List[InterestTag] = field(default_factory=list)


@dataclass
class AttackerProfile:
    """Long-lived model of an attacker.

    The key idea: we track not just which IP did what, but the *story* of this
    particular operator — what they seek, how patient they are, and which bait
    they are likely to find irresistible.
    """

    attacker_id: str
    first_seen: datetime
    last_seen: datetime
    # Aggregate interest weights over time.
    interests: Dict[str, float] = field(default_factory=dict)
    # Free-form notes or labels (e.g. "likely red team", "tool: aquatone").
    annotations: List[str] = field(default_factory=list)

    def observe(self, event: InterestEvent) -> None:
        """Update profile with a new interest-bearing event."""

        self.last_seen = max(self.last_seen, event.timestamp)
        for tag in event.inferred_tags:
            self.interests[tag.name] = self.interests.get(tag.name, 0.0) + tag.weight

    @property
    def top_interests(self) -> List[str]:
        """Return interest tags sorted by descending weight."""

        return [
            name
            for name, _ in sorted(
                self.interests.items(), key=lambda kv: kv[1], reverse=True
            )
        ]

    def dominant_interest(self) -> Optional[str]:
        """Most prominent interest, if any."""

        if not self.interests:
            return None
        return max(self.interests.items(), key=lambda kv: kv[1])[0]


def infer_tags_from_raw_event(raw_event_type: str, raw_metadata: Dict[str, str]) -> List[InterestTag]:
    """Very simple heuristic mapper from raw events to InterestTags.

    In a real deployment, this is where you'd plug in:
    - log parsers (HTTP, SMB, Git, DB, etc.)
    - path patterns
    - request parameters
    - content inspection

    For the prototype we just do a few coarse pattern matches.
    """

    path = (raw_metadata.get("path") or raw_metadata.get("resource") or "").lower()
    query = (raw_metadata.get("query") or "").lower()
    payload_hint = (raw_metadata.get("payload_hint") or "").lower()

    text = " ".join([path, query, payload_hint])
    tags: List[InterestTag] = []

    def add(name: str, weight: float = 1.0) -> None:
        tags.append(InterestTag(name=name, weight=weight))

    # Extremely rough examples – extend as needed.
    if any(k in text for k in ["m&a", "m_and_a", "merger", "acquisition", "dealroom"]):
        add("m_and_a", weight=3.0)
    if any(k in text for k in ["payroll", "salary", "comp", "bonus"]):
        add("compensation", weight=2.0)
    if any(k in text for k in ["ssn", "passport", "dob", "pii"]):
        add("pii", weight=2.5)
    if any(k in text for k in ["secret", "token", "password", "apikey", "vault"]):
        add("prod_credentials", weight=3.0)
    if any(k in text for k in ["wallet", "seed", "mnemonic", "crypto", "btc", "eth"]):
        add("crypto_assets", weight=2.5)
    if any(k in text for k in ["git", "repo", "source", "src/"]):
        add("source_code", weight=1.5)

    # If nothing matched, treat it as generic reconnaissance.
    if not tags:
        add("generic_recon", weight=0.5)

    return tags
