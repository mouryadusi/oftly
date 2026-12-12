# Operating costs (what drives them; no prices are quoted)

I could not verify current vendor prices from this environment, so this lists cost drivers and how to estimate them. Fill the unit prices from your host's pricing page.

| Driver | What it depends on | How to estimate |
|---|---|---|
| Web/API server (FastAPI) | Always-on instance; a persistent disk is **required** (accounts, sessions, photos live on it) | instance price + disk GB price |
| Storage | Per photo: one resized JPEG (<= a few hundred KB) + cut-out PNGs per garment; drafts purged after 24 h | users x garments x ~0.3-1 MB, plus backups |
| Bandwidth | Photo uploads (<= 60 MB per batch job) and image views | monthly GB x host egress price |
| Recognition inference (self-hosted) | Grounding DINO + SAM 2 want a GPU for acceptable latency; CPU works but is slow (seconds to minutes per photo, unmeasured here) | GPU instance price / (photos per hour you actually measure) |
| Hosted-inference alternative | Pay per image | images per month x vendor price; user photos must never go to a free tier that trains on inputs |
| Backups | Snapshot of the data disk | disk GB x snapshot price |
| Apple | Developer Program membership | annual fee, per Apple |

Throughput, GPU memory and latency are **unmeasured** (no GPU or weights here). Measure them with `scripts/smoke_detector.py` and `scripts/eval_detection.py` on the target machine before choosing an instance.
