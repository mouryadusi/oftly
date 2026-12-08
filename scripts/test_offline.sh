#!/usr/bin/env bash
# Runs the tests that need neither FastAPI nor argon2: the rule engine, the Style Me service against real per-account
# SQLite databases, and the branding file checks. Installs nothing and uses no network. Needs python3 with pytest,
# pydantic and httpx importable. The full suite (HTTP, auth, isolation over HTTP) still needs ./scripts/test.sh.
set -e
cd "$(dirname "$0")/.."
python3 -m pytest --noconftest -p no:cacheprovider -q \
  tests/test_engine.py tests/test_style_me_engine.py tests/test_style_me_service.py tests/test_support_contact.py tests/test_importer_extract.py tests/test_wardrobe_insights.py tests/test_veya_provider.py tests/test_inspiration_styling.py tests/test_handlers_stub.py tests/test_security_middleware.py tests/test_backup.py tests/test_categories.py tests/test_recognise.py tests/test_fallback.py tests/test_route_order.py tests/test_api_contract.py tests/test_user_wardrobe.py tests/test_brief4.py tests/test_outfit_extract.py tests/test_outfit_log.py tests/test_colour_pairs.py tests/test_security_30.py tests/test_backup_encryption.py tests/test_integrity.py tests/test_ios_contract.py tests/test_wardrobe_50.py tests/test_journey_50.py tests/test_styling_quality.py tests/test_storage_status.py tests/test_extract_categories.py tests/test_colour.py tests/test_recognition_architecture.py tests/test_ios_build_config.py tests/test_apple_signin.py tests/test_swift_json_contract.py tests/test_auth_401_kinds.py tests/test_verdict.py tests/test_batch_extract.py tests/test_classify.py tests/test_design_tokens.py tests/test_design_system_consistency.py tests/test_occasions.py tests/test_supabase_policies.py \
  tests/test_branding.py::test_no_trace_of_the_old_name tests/test_branding.py::test_manifest_and_shell_use_the_new_name
