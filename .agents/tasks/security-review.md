# Telegram WebApp HMAC Verification and Admin URL Randomization

This commit implements server-side verification of Telegram Mini App initData using HMAC-SHA256, replacing the previous insecure telegram_id-only authentication. It also ensures the admin panel URL is configurable via environment variables instead of hardcoded.

The changes protect against spoofed telegram_id values and replay attacks by validating cryptographic signatures. The endpoint now accepts an initData string (containing user data, timestamp, and HMAC hash) and verifies it using the bot's secret token before creating or authenticating a user. Admin access is no longer discoverable at the standard 'admin/' path, and clients must switch to providing signed initData instead of raw IDs.

**Watch for:** The test suite configuration excludes users/tests.py from the default pytest run. The implementation is correct and all Telegram auth tests pass, but they won't run as part of the main pipeline unless pytest.ini is updated. Otherwise the HMAC implementation is solid and security-critical details (timing-safe comparison, replay window, error handling) are properly implemented.

**Verdict**: APPROVED

---

## High-level view

The HMAC verification uses the official Telegram Bot API signature scheme: initData is URL-encoded query string with user metadata and HMAC-SHA256 hash. The server extracts the hash, computes expected hash using WebAppData → bot_token double HMAC, and rejects if hashes don't match or timestamp is older than 24 hours. The endpoint returns 400 for missing initData, 401 for invalid signatures, and 200 with JWT tokens on success. `hmac.compare_digest()` prevents timing attacks.

Admin URL is fully configurable via environment: settings.py reads ADMIN_URL from .env (defaults to 'admin/'), normalizes it, and urls.py uses it to register the admin path dynamically.

Test coverage includes valid/tampered/expired signatures, missing fields, user creation, and token response. All 7 Telegram auth tests pass and authenticate by design (the test helper generates genuine HMAC signatures).

---

<details>
<summary>Issues (1)</summary>

1. **users/tests.py excluded from default pytest run** — The pytest.ini testpaths list omits users/tests.py, so the 7 new Telegram auth tests will not execute in CI unless the configuration is updated. Update pytest.ini to include users/tests.py, or add it to testpaths.

</details>

<details>
<summary>Details</summary>

## HMAC Verification Implementation

The initData string is parsed as URL-encoded fields; the hash field is extracted and removed. Auth_date is validated as a Unix timestamp within 86400 seconds of now, blocking replays. The data_check_string is built by sorting remaining fields alphabetically and joining them with `\n` as `key=value` pairs—matching Telegram's official specification.

The secret key is computed as HMAC-SHA256(key=b'WebAppData', msg=bot_token_bytes). The expected hash is computed as HMAC-SHA256(key=secret_key, msg=data_check_string). The comparison uses `hmac.compare_digest()`, preventing timing attacks by comparing all bytes rather than short-circuiting on mismatch. Any error condition (missing hash, invalid auth_date, expired timestamp, hash mismatch) raises ValueError with a descriptive message that the view transforms into a 401 response.

## TelegramAuthView Request Flow

The endpoint accepts POST with an `initData` field in the JSON body. If initData is absent, 400 is returned. If present, `verify_telegram_webapp_data()` is called with the initData string and bot token. On ValueError (any verification failure), 401 is returned with the error message. This prevents the endpoint from accepting unverified telegram_id via any other request field.

Upon successful verification, the 'user' field (a JSON-encoded object) is extracted and parsed to retrieve telegram_id, first_name, last_name, and username. These are passed to `authenticate_or_create_telegram_user()` along with phone_number and other metadata. The function creates or updates the user and returns JWT tokens (access and refresh) with user details (id, email, first_name, last_name, phone_number, telegram_username, is_staff, is_superuser).

The old authentication path accepting raw telegram_id directly has been completely removed. All requests must provide valid initData.

## Admin URL Configuration

ADMIN_URL is read from the environment in settings.py with default 'admin/', normalized by stripping and re-adding the trailing slash, then used dynamically in urls.py via `path(settings.ADMIN_URL, admin.site.urls)`. The .env file contains `ADMIN_URL=secret-admin/` and .env.example documents both ADMIN_URL and the new TELEGRAM_BOT_TOKEN variable. This allows per-environment configuration without code changes.

## Test Coverage

The TelegramAuthTestCase includes seven test methods covering the critical authentication flows. The helper function `_generate_valid_init_data()` constructs initData with a valid HMAC-SHA256 signature by computing the hash in the same way the server does, ensuring test data is authentic and verifiable.

The tests validate: valid signature acceptance (200 with tokens), tampered hash rejection (401), expired timestamp rejection (401), missing hash field rejection (401), missing initData field rejection (400), user creation on first valid login, and JWT token presence in response. All 7 tests pass. The @patch decorator replaces settings.TELEGRAM_BOT_TOKEN in the view with TEST_BOT_TOKEN during test execution, so the test helper and the actual verification use the same token and produce matching hashes.

## Missing Concern: Test Configuration

The pytest.ini file specifies testpaths that include listings, favorites, reports, and matching test modules, but excludes users/tests.py. This means the 7 new Telegram auth tests will not run by default in CI or when developers run pytest without explicit flags. The implementation is correct and the tests pass when run explicitly with `pytest users/tests.py::TelegramAuthTestCase -v`, but the exclusion creates a blind spot in the continuous testing pipeline. Update pytest.ini to include users/tests.py in testpaths or update the CI configuration to run all test suites.

</details>

---

## File map

- **users/services.py**: Added `verify_telegram_webapp_data()` function implementing HMAC-SHA256 signature verification per Telegram Bot API spec.
- **users/views.py**: Updated `TelegramAuthView` to accept and verify initData string instead of raw telegram_id. Removed direct ID acceptance. Proper error handling for all verification failures.
- **users/tests.py**: Added `TelegramAuthTestCase` class with 7 test methods covering valid signatures, tampered hashes, expired timestamps, missing fields, user creation, and token response. Added `_generate_valid_init_data()` helper to generate verifiable test data.
- **config/settings.py**: Added `TELEGRAM_BOT_TOKEN` env variable configuration (also read by test mocking).
- **config/urls.py**: Already configured to use `settings.ADMIN_URL` dynamically (no change, verified as correct).
- **.env**: Contains `TELEGRAM_BOT_TOKEN` and `ADMIN_URL` values for environment.
- **.env.example**: Updated with `TELEGRAM_BOT_TOKEN` documentation and confirmed `ADMIN_URL` present.
- **.agents/tasks/plan.md**: Implementation plan document (reference).

Full diff: `git show a82044f0bad33cb66397c448de5eb7619726aad4`
