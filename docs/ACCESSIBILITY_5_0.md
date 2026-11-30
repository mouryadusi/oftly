# Accessibility, 5.0

Method: our own automated audit (`tests/frontend/a11y_audit.py`: landmarks, names, focus, contrast calculations, target size, reduced motion, light/dark) plus manual reading of the code. **This is not a WCAG audit or certification and no conformance is claimed.**

Result this pass: **132 screen/theme/size checks, 0 distinct problems**, including the new `stand`, `rack`, `accessories` and `hanger/1` screens against real handlers.

Built in: every photo has a text name; group headings are real headings; jump chips are links in a labelled `role="navigation"` region; filters are labelled native controls; the delete dialog is a real dialog with focus handling; colour is never the only signal; 44 px targets; reduced-motion respected.

**Not verified:** VoiceOver, Dynamic Type and Switch Control on iOS (the SwiftUI code sets labels and uses scalable type but was never run); screen readers on the web (NVDA, JAWS, VoiceOver) were not run.
