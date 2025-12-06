from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict

from .profiles import AttackerProfile


@dataclass
class BaitAsset:
    """Description of a single bait asset to expose to an attacker.

    This is intentionally abstract so you can map it to:
    - files on disk
    - database records
    - web pages / API responses
    - object storage keys
    """

    attacker_id: str
    created_at: datetime
    label: str  # short label for operators, e.g. "M&A Leak: Alpha-Zeta Deal"
    path: str  # where this should appear to live (fake file path, URL, etc.)
    content_snippet: str  # small teaser that looks irresistibly juicy
    tags: List[str]


class BaitEngine:
    """Generate personalized bait assets based on an attacker profile.

    This is *not* a content storage layer. It tells you *what* to show and
    *where* it should appear, so you can materialize the fiction using your
    own storage and delivery mechanisms.
    """

    def __init__(self, base_root: str = "/secure/leaks") -> None:
        self.base_root = base_root.rstrip("/")

    def generate_bait(self, profile: AttackerProfile, limit: int = 3) -> List[BaitAsset]:
        """Generate a small set of high-value bait assets for this attacker.

        The fiction is personalized using the attacker's dominant and secondary
        interests and is intended to maximize dwell time.
        """

        now = datetime.utcnow()
        top = profile.top_interests or ["generic_recon"]

        # Hand-coded templates for now; later this can be templated or model-driven.
        assets: List[BaitAsset] = []

        for idx, interest in enumerate(top[:limit]):
            maker = self._maker_for_interest(interest)
            if maker:
                assets.append(maker(profile, now, idx))

        # If we somehow produced nothing, at least return a generic breadcrumb.
        if not assets:
            assets.append(self._generic_breadcrumb(profile, now))

        return assets

    # --- Internal helpers -------------------------------------------------

    def _maker_for_interest(self, interest: str):
        mapping: Dict[str, callable] = {
            "m_and_a": self._make_m_and_a_bait,
            "compensation": self._make_comp_bait,
            "pii": self._make_pii_bait,
            "prod_credentials": self._make_creds_bait,
            "crypto_assets": self._make_crypto_bait,
            "source_code": self._make_source_bait,
            "generic_recon": self._generic_breadcrumb,
        }
        return mapping.get(interest, self._generic_breadcrumb)

    def _base_path(self, profile: AttackerProfile, suffix: str) -> str:
        return f"{self.base_root}/{profile.attacker_id}/{suffix}"

    def _make_m_and_a_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "Confidential M&A Deal Deck"
        path = self._base_path(profile, f"M&A/2025-Confidential-Deal-{idx+1}.pptx")
        snippet = (
            "Slide 14: Unannounced acquisition of Project MOONLIGHT including headcount "
            "reductions and integration risk scoring."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["m_and_a", "leak", "board_materials"],
        )

    def _make_comp_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "Executive Compensation Benchmark Workbook"
        path = self._base_path(profile, f"HR/comp/exec-comp-benchmarks-{idx+1}.xlsx")
        snippet = (
            "Tab 'Retention Grants': off-cycle RSU and cash retention packages for "
            "VP+ roles by name and performance bucket."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["compensation", "hr", "sensitive"],
        )

    def _make_pii_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "EU Employee Master PII Extract"
        path = self._base_path(profile, f"HR/pii/employee-master-{idx+1}.csv")
        snippet = (
            "Columns: full_name, dob, national_id, passport_no, home_address, iban, "
            "emergency_contact, ssn_hash. Sample rows look realistic but are synthetic."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["pii", "hr", "gdpr_hot"],
        )

    def _make_creds_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "Prod Secrets Rotation Backlog"
        path = self._base_path(profile, f"infra/secrets-rotation-notes-{idx+1}.md")
        snippet = (
            "Includes 'temporary' hard-coded API keys and vault root tokens scheduled "
            "for rotation; all values should resolve to sinkholes / canaries."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["prod_credentials", "secrets", "infra"],
        )

    def _make_crypto_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "Treasury Cold Wallet Runbook"
        path = self._base_path(profile, f"treasury/wallets/cold-storage-runbook-{idx+1}.pdf")
        snippet = (
            "Appendix B: mnemonic phrases for legacy wallets (actually decoy phrases "
            "that phone home when used)."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["crypto_assets", "treasury", "wallets"],
        )

    def _make_source_bait(self, profile: AttackerProfile, now: datetime, idx: int) -> BaitAsset:
        label = "Legacy Monolith Source Snapshot"
        path = self._base_path(profile, f"src/legacy/monolith-snapshot-{idx+1}.tar.gz")
        snippet = (
            "Contains 'config/production.toml' with seemingly hard-coded endpoints and "
            "credentials that actually route to monitored sandboxes."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["source_code", "infra", "monolith"],
        )

    def _generic_breadcrumb(self, profile: AttackerProfile, now: datetime, idx: int = 0) -> BaitAsset:
        label = "Internal Audit Working Notes"
        path = self._base_path(profile, f"audit/working-notes-{idx+1}.txt")
        snippet = (
            "Rough notes referencing 'off-books systems' and redacted project codenames "
            "to nudge further exploration into decoy terrain."
        )
        return BaitAsset(
            attacker_id=profile.attacker_id,
            created_at=now,
            label=label,
            path=path,
            content_snippet=snippet,
            tags=["generic_recon", "audit"],
        )
