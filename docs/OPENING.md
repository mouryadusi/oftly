# Cinematic opening (OFTLY 2.0)

Files: `frontend/opening.js`, `frontend/opening.css` (loaded at the top of `<body>` / in `<head>`, precached by the service worker). Test: `tests/frontend/opening_ui.py`.

## What it is
A 3.5 s brand introduction shown **once per launch** (per browser session) when a returning user opens Today: OFTLY wordmark and dateline, three panels rise (arch mask in the middle) holding silhouettes and category names, then the headline "Style begins with what you own." and the line "Made from what you already own." It exits as soon as the real Today has rendered (never before 2.4 s so the sentence can be read, never after 3.6 s) and fades into the live screen. If Today's outfit is already on screen, the panels fly to the real pieces; otherwise they fade up and away. Tap, Escape or any key skips it.

## Honest personalisation
The only data it uses is a small snapshot Today writes to this device's `localStorage` (`oftly.open1`): the colours and category names of the last outfit, and your first name. It is cleared on sign-out, session expiry and account deletion. With no snapshot it shows original shapes and the headline "Getting dressed, reconsidered." and the line "A little more intention. Every day."; it never invents wardrobe items. It makes no network requests and works offline.

## When it does NOT play
Deep links (anything but Today), brand-new or signed-out visitors (no session cookie and no snapshot), in-app Animation = Off, devices reporting 1 GB or less memory, data-saver, frame pacing under about 22 fps in its first ten frames, a hash change away from Today (e.g. the app sends you to sign-in), the page being hidden. Reduced motion (OS or in-app) and 2 GB devices get a calm wordmark-only version (about 1 s).

## Performance design
Three animated elements, transform and opacity (plus a clip-path on three panels), no loops, no images, no libraries, no video; one 10-frame `requestAnimationFrame` probe that stops itself; everything (listeners, observer, timers, node) is removed on exit.

## Tested (executed: `opening_ui.py`, headless Chromium + mock API)
Appears within 1.5 s of navigation; personalised from the snapshot; hidden from assistive tech; finishes inside 5 s; hands off to real Today; no replay on navigation or reload; tap and Escape skip; not shown for new visitors, deep links, 1 GB devices, Animation Off; calm version for reduced motion and 2 GB devices; yields instantly to the sign-in screen on a stale session; API down; layouts at 360x740, 430x932, 844x390, 820x1180, 1440x900 in light and dark; no main-thread task over 250 ms; Today still opens under 12x CPU throttling; sign-out clears the snapshot; Today writes the snapshot.

## NOT tested / limits
No real Android or iOS device, so **no measurement of battery, heat, memory or true 60 fps** (headless software rendering reported 16.7 ms frame intervals, which proves only that nothing blocks the thread there). CPU throttling is a simulation. App backgrounding was tested only as same-session reload and a hidden-page rule, not on a device. A native app launch splash (before the web view loads) is not part of this web build. Missing-image handling is by design (the opening uses no images), not by test. The handoff animation to real pieces needs Today's outfit in view, which on phones it usually is not, so phones normally see the fade path.
