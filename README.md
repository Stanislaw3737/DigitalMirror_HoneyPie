# HoneyPie

Adaptive, psychologically driven honeypot that personalizes fake assets to each attacker.

HoneyPie moves beyond traditional honeypots that expose static, generic fake data. Instead of treating an attacker as "an IP address hitting port 443", HoneyPie treats them as a *human operator* with specific interests, habits, and cognitive biases, and then uses their own reconnaissance against them.

- **Psychological Hook** – Reflect the attacker’s observed interests back at them. If they spend time digging for M&A documents, HoneyPie will surface highly enticing, realistic-looking M&A "leaks".
- **Behavioral Slowdown** – Believing they have discovered a unique, high-value trove, attackers slow down, dwell longer, and act more carefully. That deliberation gives defenders time and deep telemetry.

HoneyPie is a *core engine* you can plug into different surfaces (web apps, file shares, Git servers, object storage, etc.) to dynamically tailor fake assets to each attacker.

## High-Level Design

At a high level, HoneyPie does four things:

1. **Ingests telemetry** from your environment: HTTP logs, SMB access, Git requests, DB queries, etc.
2. **Transforms raw events** into semantic interest signals ("this operator is hunting for M&A", "this one is chasing prod credentials").
3. **Maintains an evolving attacker profile** keyed by a stable attacker identifier (not just a raw IP).
4. **Generates personalized bait assets** – realistic paths, labels, and content snippets that match what the attacker already seems to want.

The output of HoneyPie is *descriptions* of bait (what to call it, where to put it, what it should look like). You then decide how to materialize those fakes in your environment and how to instrument them for detection.

## Repository Layout

From the project root:

- `pyproject.toml` – minimal Python packaging configuration for the `honeypie` package.
- `README.md` – this document.
- `honeypie/` – Python package implementing the core engine:
  - `__init__.py` – exports the main public types.
  - `profiles.py` – attacker profile model and interest inference utilities.
  - `bait_engine.py` – logic for generating personalized bait assets from a profile.
  - `memory_store.py` – simple in-memory store for attacker profiles.
  - `demo.py` – small simulation that shows end-to-end behavior.

## Core Concepts

### Attacker Identity

An **attacker ID** (`attacker_id: str`) is how HoneyPie tracks a single operator over time. In a production system this should be **richer than a single IP address**, for example:

- IP + user-agent + TLS fingerprint
- VPN egress IP + account guess pattern
- Any stable fingerprint you derive from your logging stack

The only requirement is that the same logical operator tends to map to the same `attacker_id` across events.

### Interest Signals

Raw telemetry is noisy (paths, queries, headers, etc.). HoneyPie introduces a thin semantic layer:

- **`InterestTag`** – a label for a specific interest, e.g. `"m_and_a"`, `"prod_credentials"`, `"pii"`, `"crypto_assets"`, `"source_code"`, `"generic_recon"`.
- **`InterestEvent`** – one observed behavior from an attacker, plus the tags inferred from it.

The function:

- `infer_tags_from_raw_event(raw_event_type: str, raw_metadata: Dict[str, str])`

implements simple pattern-based inference for the prototype. It looks at things like request paths, queries, and payload hints to produce interest tags.

You can and should extend this mapper to reflect your real environment (custom URLs, project codenames, internal jargon, etc.).

### Attacker Profile

The **`AttackerProfile`** (in `profiles.py`) is a long-lived view of a single operator:

- `attacker_id: str`
- `first_seen: datetime`
- `last_seen: datetime`
- `interests: Dict[str, float]` – interest weights accumulated over time
- `annotations: List[str]` – free-form human notes/labels

Key methods:

- `observe(event: InterestEvent)` – updates `last_seen` and bumps interest weights for all tags in the event.
- `top_interests` – property returning interest names sorted by descending weight.
- `dominant_interest()` – returns the single strongest interest if any.

### Bait Assets

A **`BaitAsset`** (in `bait_engine.py`) is a description of a single fake asset that should be exposed:

- `attacker_id: str` – who it is tuned for
- `created_at: datetime`
- `label: str` – internal label, e.g. "Confidential M&A Deal Deck"
- `path: str` – where this should appear to live (e.g. fake file path or URL)
- `content_snippet: str` – a teaser suggesting the kind of content inside
- `tags: List[str]` – interest tags that motivated this bait

`BaitAsset` does **not** actually contain sensitive data. You are expected to generate synthetic or instrumented content behind that path.

### Bait Engine

The **`BaitEngine`** turns an `AttackerProfile` into one or more `BaitAsset` instances:

- Constructed as `BaitEngine(base_root: str = "/secure/leaks")` where `base_root` is the root of your decoy namespace.
- `generate_bait(profile: AttackerProfile, limit: int = 3) -> List[BaitAsset]`
  - Looks at `profile.top_interests`.
  - For each of the top interests, chooses a template function.
  - Produces realistic-looking paths and snippets tailored to that interest.

For example:

- Interest `"m_and_a"` → path like `/corp/CONFIDENTIAL/<attacker_id>/M&A/2025-Confidential-Deal-1.pptx` with a snippet mentioning unannounced acquisitions.
- Interest `"prod_credentials"` → path like `/corp/CONFIDENTIAL/<attacker_id>/infra/secrets-rotation-notes-1.md` hinting at hard-coded keys and vault tokens.
- Interest `"pii"` → path like `/corp/CONFIDENTIAL/<attacker_id>/HR/pii/employee-master-1.csv` with a schema that looks sensitive but can be fully synthetic.

If no specific interests stand out, the engine returns a generic "breadcrumb" asset that hints at more to be found.

### Attacker Store

The **`InMemoryAttackerStore`** (in `memory_store.py`) is a minimal state store used for this prototype:

- `get_or_create_profile(attacker_id, now=None) -> AttackerProfile`
- `record_raw_event(attacker_id, raw_event_type, raw_metadata) -> AttackerProfile`
  - Calls `infer_tags_from_raw_event`.
  - Wraps the result in an `InterestEvent`.
  - Calls `profile.observe(event)`.
- `all_profiles() -> Dict[str, AttackerProfile]`

In production you would replace this with a Redis-backed or database-backed implementation, but the interface gives you a simple starting point.

## How HoneyPie Works (End-to-End)

1. **Telemetry arrives** – your web app, file server, or proxy logs an event: path, query, headers, maybe some content metadata.
2. **Event is normalized** – you extract key fields into a `raw_metadata` dictionary and call `record_raw_event(...)` on the store.
3. **Interests are inferred** – `infer_tags_from_raw_event(...)` maps low-level patterns to high-level interests.
4. **Profile is updated** – `AttackerProfile.observe(...)` accumulates those interests over time.
5. **Bait is generated** – when you decide the attacker has shown enough intent, you call `BaitEngine.generate_bait(profile)` to get a set of assets you can surface.
6. **Fiction is materialized** – you create synthetic files/pages at those paths that are fully instrumented (canary tokens, heavy logging, sinkholed keys, etc.).
7. **Operator watches** – as the attacker explores that fake territory, you monitor their behavior with much higher signal and less noise.

## Getting Started

### Prerequisites

- Python **3.9+** installed and on your `PATH`.
- A virtual environment is recommended but not required.

### Installation (Editable / Dev Mode)

From the project root directory (the one containing `pyproject.toml`):

```bash
pip install -e .
```

This installs the `honeypie` package in editable mode so local code changes are immediately reflected when you run Python.

### Running the Demo

After installing, run:

```bash
python -m honeypie.demo
```

The demo script will:

1. Create an in-memory attacker store and bait engine.
2. Simulate an attacker probing for:
   - An M&A PDF in a "dealroom" path.
   - A file that looks like a production vault root token.
3. Build an attacker profile from those simulated requests.
4. Generate a few personalized bait assets for that attacker.

You should see printed output showing the `AttackerProfile` and a list of `BaitAsset` objects with paths under a base root like `/corp/CONFIDENTIAL/<attacker_id>/...`.

## Using HoneyPie in Your Own Code

Below is a minimal example of how you might integrate the core engine into an application that already has request logs.

```python
from datetime import datetime
from honeypie import InMemoryAttackerStore, BaitEngine

store = InMemoryAttackerStore()
engine = BaitEngine(base_root="/corp/CONFIDENTIAL")

# 1. Normalize an incoming request into an attacker_id and raw_metadata.
attacker_id = "operator-1234"  # e.g. from IP + user-agent + other fingerprinting
raw_event_type = "http_request"
raw_metadata = {
    "path": "/files/dealroom/Alpha-Zeta-M&A-summary-v3.pdf",
    "query": "dl=1",
}

# 2. Record the event, updating the profile.
profile = store.record_raw_event(attacker_id, raw_event_type, raw_metadata)

# 3. At some point, ask the engine for personalized bait.
assets = engine.generate_bait(profile, limit=3)

for asset in assets:
    print(asset.path, "-", asset.label)
    # Here you would ensure that something exists at asset.path and that
    # accessing it is heavily logged and fully decoyed.
```

Adaptation ideas:

- In a web app, you could selectively inject links to these decoy paths into HTML responses or directory listings when you detect suspicious behavior.
- In a file share, you could periodically materialize these paths as synthetic documents.
- In a Git server, you might expose fake repos or branches with names suggested by the bait engine.

## Integration Patterns

Here are some common ways to wire HoneyPie into real environments.

### Web Application / API

- Use your existing logging or middleware layer to capture suspicious requests.
- Derive an `attacker_id` from connection information and headers.
- Feed each interesting event into `InMemoryAttackerStore.record_raw_event(...)`.
- When an attacker crosses some heuristic threshold (e.g. number of 404s, access to unusual URLs):
  - Call `BaitEngine.generate_bait(profile)`.
  - Expose one or more of the returned `BaitAsset.path` values via HTML links, directory listings, or API responses.
- Back those paths with views or files that:
  - Contain *only* synthetic or sinkholed data.
  - Are instrumented to generate high-fidelity alerts when accessed.

### File Shares / Object Storage

- Periodically (or on-demand) generate bait for each active attacker profile.
- Create directories and files on a decoy share matching the suggested paths.
- Ensure that opening these files triggers telemetry (e.g., through canary documents, embedded beacons, or EDR rules).

### SOC / SIEM Workflows

- Treat HoneyPie as an *enrichment* stage in your detection pipeline.
- When a correlation rule identifies a suspicious actor, build/update a HoneyPie profile.
- Generate bait assets and deploy them through automation (or hand-off to an internal red team).
- Wire your SIEM to raise high-priority alerts when those decoy assets are touched.

## Design Principles and Safety Considerations

HoneyPie is explicitly defensive. To use it safely:

- **Never place real secrets** or genuine sensitive PII in decoy assets.
- Prefer **synthetic but realistic** data and values that route to controlled sinkholes.
- Make sure decoy credentials, wallet phrases, or URLs either:
  - Are invalid and non-functional, or
  - Lead only to tightly monitored and isolated sandboxes.
- Keep clear separation between real production data paths and HoneyPie decoy paths.
- Involve your legal/compliance teams if you plan to store or generate realistic-looking fake PII or financial data, even if synthetic.

## Extending HoneyPie

The current prototype is intentionally small and focused, but there are many directions you can extend it:

- **Richer Interest Inference**
  - Add more domain-specific tags (e.g. `"ransomware_prep"`, `"lateral_movement"`, `"crypto_mining"`).
  - Parse additional metadata from logs, such as headers, body fingerprints, or database query shapes.

- **Custom Storage Backends**
  - Implement a persistent attacker store backed by Redis, PostgreSQL, or your SIEM.
  - Maintain profiles across restarts and correlate across multiple entry points.

- **Dynamic Content Generation**
  - Replace hand-written snippets with templating or generative routines that create on-the-fly documents.
  - Vary file names and content to avoid pattern recognition across different operators.

- **Policy Engine**
  - Add a policy layer that decides *when* to expose bait, based on confidence in maliciousness or attacker sophistication.

- **Framework Integrations**
  - Build thin wrappers for specific frameworks (Django, FastAPI, Express via Python proxy, etc.) so wiring in HoneyPie becomes a matter of a few lines of glue code.

## Limitations and Roadmap (Prototype State)

- The current implementation uses **simple string heuristics** for interest inference; it will need tuning for your environment.
- The **in-memory store** is suitable only for demos and unit tests.
- The **bait templates** are hand-coded and focus on a few common interest categories.
- There is no built-in web server, file system, or SIEM integration yet – you bring your own surface and plumbing.

Despite these limitations, this core gives you the essential building blocks for:

- Treating attackers as humans with preferences and habits.
- Reflecting those preferences back at them as irresistible decoys.
- Slowing them down and pulling them deeper into observable, controlled territory.
