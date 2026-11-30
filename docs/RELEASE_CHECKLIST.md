# Release checklist (4.0 supersedes the v0.5.0 list below)

The 4.0 gate with per-item status is `RELEASE_GATE.md`. Before submitting, the owner must complete, in order: (1) generate the Xcode project and fix first-build errors; (2) set bundle id, team, domain; (3) deploy and verify the back end (`PRODUCTION_DEPLOYMENT.md`); (4) run `./scripts/test.sh` and the offline suites; (5) legal approval of Privacy and Terms; (6) create the review demo account; (7) Release archive, TestFlight, device tests (`DEVICE_TESTING_REPORT.md`); (8) real screenshots; (9) App Store Connect questionnaires; (10) restore drill.

---
# Release checklist (v0.5.0)
- [ ] `./scripts/test.sh` on a machine with PyPI access (HTTP, auth, isolation, `test_style_me_api.py`). **Never run in the build environment.**
- [ ] `tests/frontend/run_e2e.sh` and axe audits (npm needed). **Never run here.**
- [ ] `./scripts/test_offline.sh` and `./scripts/test_browser_offline.sh` pass.
- [ ] Start the real server, create an account, add a wardrobe, use Style Me end to end by hand.
- [ ] Set `OFTLY_SUPPORT_CONTACT`; HTTPS in front; `OFTLY_COOKIE_SECURE=1`.
- [ ] Legal review of Privacy and Terms (`LEGAL_REVIEW.md`); remove the Draft banner only afterwards.
- [ ] Test on real iPhone, Android and a foldable.
- [ ] Decide Community, store apps, audit-log retention.
