# Accessibility report: OFTLY 2.0

**Method:** a custom Chromium audit (`tests/frontend/a11y_audit.py`) against the mock API. **It is not axe-core and not a WCAG conformance audit.** axe could not be installed (no npm). **No screen reader (VoiceOver, TalkBack, NVDA) was used.**

**Executed result:** 96 checks (24 routes × light/dark × 390/1280 px), 0 problems. Also `responsive_audit.py`: 390 page/size combinations (phones, tablets, desktop widths), 0 problems (horizontal overflow, touch targets ≥ 44 px, clipped controls).

What the audit checks: page language and title, exactly one h1, heading order, main landmark, accessible names on buttons/links/inputs, form labels, image alt text, duplicate ids, computed text contrast (4.5:1, 3:1 for large text), keyboard tab-stop focus visibility, dialog focus entry and return.

**Fixed during this pass:** colour-label contrast on Discover tiles (3.45 → 4.49:1; labels now sit on a pill); skipped heading level on the guides index; Today had no h1; header "Add item" under 44 px; partner links under 44 px.

**Not verified:** screen-reader announcements and reading order; reduced-motion on real devices; zoom to 200%/400% reflow; high-contrast modes; real touch devices; Safari/Firefox (only Chromium was run). Run axe or Lighthouse and a manual VoiceOver/TalkBack pass before claiming WCAG 2.2 AA.
