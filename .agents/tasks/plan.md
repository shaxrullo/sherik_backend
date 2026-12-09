# Implementation Plan: Telegram Mini App HMAC Verification & Admin URL Randomization

**Baseline Test Count**: 29 tests (from `pytest --collect-only -q`)

---

## Overview

This plan implements 2 critical security fixes for the backend_sherik project:
1. Telegram Mini App initData signature verification using HMAC-SHA256
2. Admin URL randomization via environment configuration

The user is integrating a web-based Telegram client (not Flutter) with server-side verification of Telegram signatures.

**Current Status**: TelegramAuthView accepts only `telegram_id` directly (insecure). The endpoint is at `POST /api/v1/auth/telegram/`.

---

## Design Decisions

### 1. Telegram Verification Implementation
- **Decision**: Use HMAC-SHA256 with WebAppData key per Telegram official docs
- **Rationale**: This is the standard Telegram Bot API signature verification; it prevents spoofed telegram_id values and replay attacks
- **Input Format**: Client sends `initData` as a URL-encoded query string containing: `query_id`, `user`, `auth_date`, `hash`, and other fields
- **Validation**: Extract hash, sort remaining fields alphabetically, build data_check_string with `\n` separator, compute HMAC-SHA256, compare with hmac.compare_digest
- **Auth Date Window**: 24 hours (industry standard for time-based challenges)

### 2. Admin URL Configuration
- **Decision**: Store ADMIN_URL in .env, strip trailing slashes at runtime for consistency
- **Rationale**: This prevents hardcoded "admin/" paths in version control and allows per-environment customization
- **Implementation**: Already partially done in settings.py; we complete it by using the env variable consistently

### 3. Backward Compatibility
- **Decision**: Remove the old telegram_id-only authentication path entirely
- **Rationale**: User explicitly asked to remove it ("Eski telegram_id-only kirish yo'lini butunlay olib tashla")

---

## Implementation Steps

- [ ] 1. Add `verify_telegram_webapp_data()` function to `users/services.py`
      
      Implement HMAC-SHA256 verification following Telegram official specification:
      - Parse initData query string using urllib.parse.parse_qsl
      - Extract and remove 'hash' field from fields dict
      - Validate auth_date is within 24 hours of now (using timezone-aware datetime comparison)
      - Compute secret_key = HMAC_SHA256(key=b'WebAppData', msg=BOT_TOKEN.encode())
      - Build data_check_string: sorted keys, format as 'key=value', join with '\n'
      - Compute expected_hash = HMAC_SHA256(key=secret_key, msg=data_check_string.encode()).hexdigest()
      - Use hmac.compare_digest to safely compare hashes
      - Return verified_data dict on success; raise ValueError with descriptive message on failure
      
      Files: `users/services.py`
      Verify: `python -m pytest users/tests.py::TelegramAuthTestCase -v` — no errors expected (test file not yet created but function should be importable)

- [ ] 2. Update `TelegramAuthView` in `users/views.py` to use initData signature verification
      
      Replace current telegram_id-only logic:
      - Change endpoint to accept 'initData' string in request body (not 'telegram_id' directly)
      - Call verify_telegram_webapp_data(initData, settings.TELEGRAM_BOT_TOKEN)
      - On ValueError -> return Response with error message, status 401 (Unauthorized)
      - Extract telegram_id, first_name, last_name, username from verified_data dict
      - Continue with existing authenticate_or_create_telegram_user() logic using extracted fields
      - Keep the existing response format (access, refresh, user data)
      
      Files: `users/views.py`
      Verify: Code inspection (endpoint signature updated, old telegram_id parameter removed)

- [ ] 3. Add TELEGRAM_BOT_TOKEN configuration to `config/settings.py`
      
      Add two lines after the existing ADMIN_URL env var definition (around line 17):
      - TELEGRAM_BOT_TOKEN = env.str('TELEGRAM_BOT_TOKEN', '')
      - Ensure it is read from .env
      
      Files: `config/settings.py`
      Verify: Restart Django shell and confirm settings.TELEGRAM_BOT_TOKEN is populated from .env

- [ ] 4. Verify ADMIN_URL configuration is complete in `config/settings.py`
      
      Current code (line 69-71) already has:
      ```
      ADMIN_URL = env('ADMIN_URL', default='admin/').strip('/') + '/'
      LOGIN_REDIRECT_URL = '/' + ADMIN_URL
      LOGOUT_REDIRECT_URL = '/' + ADMIN_URL
      ```
      Verify this correctly reads from .env and strips/normalizes the URL. No changes needed if it works.
      
      Files: `config/settings.py` (read-only verification)
      Verify: Restart Django shell, confirm settings.ADMIN_URL matches .env value with trailing slash

- [ ] 5. Verify `config/urls.py` uses settings.ADMIN_URL dynamically
      
      Current code (line 25) already has:
      ```
      path(settings.ADMIN_URL, admin.site.urls),
      ```
      This correctly uses the env-based ADMIN_URL. No changes needed.
      
      Files: `config/urls.py` (read-only verification)
      Verify: Code inspection confirms dynamic admin URL path

- [ ] 6. Update `.env` with new TELEGRAM_BOT_TOKEN variable and confirm ADMIN_URL
      
      Ensure .env contains (already present):
      - TELEGRAM_BOT_TOKEN=9272714946:AAGXukpStiOGBLnXRVOmhNQaXHMsmYxwY8U (actual bot token)
      - ADMIN_URL=secret-admin/ (or any desired secret path)
      
      Files: `.env`
      Verify: File inspection confirms both variables present

- [ ] 7. Update `.env.example` with TELEGRAM_BOT_TOKEN documentation
      
      Add or update this line with helpful comment:
      ```
      # Telegram Bot Settings
      TELEGRAM_BOT_TOKEN=your-telegram-bot-token-from-botfather  # Required for Mini App initData verification
      ```
      
      Already has ADMIN_URL=secret-admin/ line.
      
      Files: `.env.example`
      Verify: File inspection confirms both variables and comments present

- [ ] 8. Write comprehensive TelegramAuthTestCase in `users/tests.py`
      
      Add test class with 7 test methods:
      
      Helper method `_generate_valid_init_data(telegram_id, overrides=None)`:
      - Create initData dict with valid HMAC-SHA256 hash
      - Use BOT_TOKEN from settings
      - Build data_check_string per Telegram spec
      - Compute correct hash
      - Return URL-encoded initData string
      
      Test methods:
      - `test_telegram_auth_valid_init_data()` — successful auth with valid signature
      - `test_telegram_auth_invalid_hash()` — rejects tampered hash
      - `test_telegram_auth_expired_auth_date()` — rejects auth_date > 24 hours old
      - `test_telegram_auth_missing_hash()` — rejects request without hash field
      - `test_telegram_auth_no_initdata()` — returns 400 when initData not provided
      - `test_telegram_auth_creates_user_on_first_login()` — user created with verified telegram_id
      - `test_telegram_auth_returns_tokens()` — response includes access and refresh tokens
      
      Files: `users/tests.py`
      Verify: `python -m pytest users/tests.py::TelegramAuthTestCase -v` — all 7 new tests pass

- [ ] 9. Run full test suite and verify test count increased by 7
      
      After adding new tests, expected count should be 29 + 7 = 36 tests total.
      
      Files: (verification only)
      Verify: `python -m pytest --collect-only -q` shows 36 tests; `python -m pytest -x` runs all tests with no failures

- [ ] 10. Review all changes for security best practices
      
      Checklist:
      - verify_telegram_webapp_data uses hmac.compare_digest (timing-safe comparison) ✓
      - auth_date validation prevents replay attacks with 24-hour window ✓
      - Errors do not leak internal details (generic "unauthorized" message) ✓
      - BOT_TOKEN read from env, never hardcoded in code ✓
      - ADMIN_URL not hardcoded, dynamically configured ✓
      - Old telegram_id-only endpoint removed ✓
      
      Files: Review all changed files
      Verify: Code inspection; no hardcoded secrets or logic paths identified

---

## Verification Summary

After completing all items:

1. **Test Count**: `pytest --collect-only -q` returns 36 tests (baseline 29 + 7 new)
2. **Full Test Run**: `python -m pytest -x` passes all tests without failures
3. **Endpoint Behavior**:
   - `POST /api/v1/auth/telegram/` with valid initData → 200 OK with tokens
   - `POST /api/v1/auth/telegram/` with invalid hash → 401 Unauthorized
   - `POST /api/v1/auth/telegram/` with expired auth_date → 401 Unauthorized
   - Old telegram_id-only requests → no longer accepted
4. **Configuration**:
   - TELEGRAM_BOT_TOKEN loaded from .env
   - ADMIN_URL dynamically configurable, defaults to 'admin/'
5. **Security**:
   - All signature verification done server-side using HMAC-SHA256
   - No hardcoded secrets in code
   - Timing-safe comparison used for hash verification
   - 24-hour replay window prevents old signatures being reused

---

## Files Modified/Created

| File | Action | Reason |
|------|--------|--------|
| `users/services.py` | Modify | Add `verify_telegram_webapp_data()` function |
| `users/views.py` | Modify | Update `TelegramAuthView` to use signature verification |
| `config/settings.py` | Modify | Add TELEGRAM_BOT_TOKEN env var (ADMIN_URL already present) |
| `.env` | Verify/Update | Ensure TELEGRAM_BOT_TOKEN and ADMIN_URL present |
| `.env.example` | Modify | Add TELEGRAM_BOT_TOKEN with documentation |
| `users/tests.py` | Modify | Add `TelegramAuthTestCase` with 7 test methods |

---

## Implementation Notes

- All datetime comparisons must use timezone-aware UTC (Django's default with USE_TZ=True)
- The verify_telegram_webapp_data function should be pure and testable (no side effects)
- TelegramAuthView should maintain backward-compatible response format for client code
- The admin URL path will change at runtime only on server restart (normal Django behavior)
- After deployment, clients must switch from sending telegram_id to sending initData string
