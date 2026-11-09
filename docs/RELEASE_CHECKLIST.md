# Release checklist (v0.5.0)
- [ ] `./scripts/test.sh` on a machine with PyPI access (HTTP, auth, isolation, `test_style_me_api.py`). **Never run in the build environment.**
- [ ] `tests/frontend/run_e2e.sh` and axe audits (npm needed). **Never run here.**
- [ ] `./scripts/test_offline.sh` and `./scripts/test_browser_offline.sh` pass.
- [ ] Start the real server, create an account, add a wardrobe, use Style Me end to end by hand.
- [ ] Set `OFTLY_SUPPORT_CONTACT`; HTTPS in front; `OFTLY_COOKIE_SECURE=1`.
- [ ] Legal review of Privacy and Terms (`LEGAL_REVIEW.md`); remove the Draft banner only afterwards.
- [ ] Test on real iPhone, Android and a foldable.
- [ ] Decide Community, store apps, audit-log retention.
