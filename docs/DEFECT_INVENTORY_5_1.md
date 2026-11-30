# Defect inventory, 5.1 review pass

Written after re-reading the 5.0 code instead of trusting the 5.0 reports. Only defects reproduced or proven by reading the code are listed.

## Fixed in this pass

| # | Defect | Cause | Fix | Evidence |
|---|---|---|---|---|
| D1 | "Wear today" (web Style Me, web generator list, iOS Style Me) could be recorded on the wrong calendar day | The clients sent no date, so the server used its own clock (UTC). Someone in Dubai after 20:00 UTC (00:00 local), or far west of UTC in the evening, got a different day | Web and iOS now send the device's own calendar day (`Date.localISO` on iOS, local `iso()` on web) | `test_clients_send_the_persons_own_calendar_day_when_wearing` (static guard); browser suites re-run. Not exercised against a device clock in another time zone |
| D2 | Account deletion ignored folder-removal errors | `shutil.rmtree(..., ignore_errors=True)` with no check | `config.purge_user_dir` retries, verifies the folder is gone, refuses paths outside `users/`, logs an error and audits `account_deleted_residue` if anything is left | `test_purge_user_dir_removes_everything_and_refuses_other_paths` |

| D3 | Charcoal, ivory, taupe, camel, stone were treated as accent colours | NEUTRAL list too short; "Navy shirt + Charcoal trousers" was described as a charcoal accent | Added to NEUTRAL; all suites re-run | test_advice_is_grounded_and_anchor_led |

## Known and unchanged (see UNRESOLVED_ISSUES_5_0.md)

Original photographs are stored re-encoded, not byte-for-byte. Style Me does not use jackets, coats or traditional clothing. iOS has never been compiled. No real HTTP run (FastAPI, uvicorn and argon2 cannot be installed here: the package index is unreachable from this sandbox). Nothing deployed.

## Not done and why

Items in the master brief that need things this environment does not have: Xcode build, signing, IPA, TestFlight, devices, iOS and iPad screenshots, deployed-backend HTTP tests, a public Privacy Policy URL on the production domain, App Store Connect entries, legal sign-off, and a licensed recognition model. Owner actions are in RELEASE_GATE_5_0.md and IOS_BUILD_GUIDE.md.
