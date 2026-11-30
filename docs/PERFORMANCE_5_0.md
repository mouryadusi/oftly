# Performance, 5.0

Measured locally, single process, no load test, not a statement about production. Reproduce: `python3 scripts/perf_50.py 600` and `python3 scripts/screenshots_50.py`.

Backend, real route functions, real SQLite, 600 items and 60 outfits (median of 15 runs, 5 for generation):
    items: 600
    list_items section=clothes     page 1 (100 items): median    2.0 ms  max    2.4 ms
    list_items section=shoes       page 1 (100 items): median    1.8 ms  max    1.9 ms
    list_items section=accessories page 1 (100 items): median    1.8 ms  max    2.1 ms
    item_usage: median    0.4 ms  max    0.4 ms
    generate 3 outfits: median  136.9 ms  max  153.6 ms
    list_outfits (60): median    3.7 ms  max    4.1 ms

Web, headless Chromium (software rendering), 294 garments on the Clothes stand, reload to fully rendered: about **0.3 s** (276 to 322 ms over three runs), 2,817 DOM nodes. The stand pages through `/items?section=…` in pages of 100, so a very large wardrobe costs requests, not one giant response.

Not measured: iOS launch time, scrolling frame rate on a device, memory, battery, real network latency, production database size.
