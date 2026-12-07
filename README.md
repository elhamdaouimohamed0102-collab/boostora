# BOOSTORA — Flask + SQLite version (v1, for inspection)

Working prototype of the BOOSTORA marketplace. **Not production-ready and not deployed anywhere.**
This is the version to inspect before the planned PostgreSQL/FastAPI migration.

## Contents
- `app.py` — all routes (auth, services, orders, wallet, points, notifications, Cash Plus deposits, tickets, admin)
- `core.py` — wallet ledger, Cash Plus deposits, orders (integer minor units, idempotent credits)
- `services.py` — auth, tokens, roles, receipts, tickets, points, webhook signature helpers
- `templates/` — Jinja pages. **CSS and the one JavaScript snippet (live price total) are inline in `templates/base.html` and `templates/form.html`**; there are no separate .css/.js files.
- `schema_and_seed.sql` — reference dump of the tables and the seeded starter services (the app creates them itself; you do not need to run this file)
- `test_core.py`, `test_services.py`, `test_app.py` — tests (they use temporary databases and never touch yours)
- `requirements.txt`, `.env.example`, `.gitignore`

## Requirements
Python 3.10+ (developed on 3.12). Dependencies: Flask (and gunicorn, only needed for a production-style server).

## Local setup
```bash
unzip boostora-flask-sqlite-v1.zip && cd boostora
python3 -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                 # then edit SECRET_KEY
set -a; source .env; set +a          # load variables into this shell (the app does not read .env itself)
```
Windows PowerShell: set each variable instead, e.g. `$env:SECRET_KEY="..."; $env:DEV_MODE="1"`.

## Run the tests
```bash
python3 test_core.py && python3 test_services.py && python3 test_app.py
```
Expected output: `ALL TESTS PASSED`, `SERVICE TESTS PASSED`, `APP TESTS PASSED`.

## Create the admin account (exact command)
Run once, from the project folder, with the same `DATABASE_PATH` you will run the app with:
```bash
python3 app.py create-admin admin@example.com 'ChooseAStrongPassword1'
```
(password: 8+ characters). The admin is created already email-verified.

## Start the app
```bash
python3 app.py
```
Open http://127.0.0.1:5000 . Starting this way also seeds one placeholder service per category on first run (it only seeds if the services table is empty).

## Log in
1. Go to `/login`, enter the admin email and password. You land on the dashboard.
2. Click **Admin** in the top menu (shown to admin/finance/support roles).
3. Admin pages: `/admin` (stats), `/admin/deposits`, `/admin/orders`, `/admin/tickets`, `/admin/users` (roles), `/admin/services` (add/enable/disable), `/admin/settings`.
4. First thing to do: open `/admin/settings` and set the Cash Plus **recipient name** and **payment number**, plus points settings.

Regular users: `/register`. With `DEV_MODE=1` the verification link appears in a green banner after registering; with `DEV_MODE=0` it is printed in the terminal running the app (no email is sent).

## Try the Cash Plus flow
User: Deposit → enter amount, reference, upload PNG/JPG/PDF proof → status Pending. Admin: `/admin/deposits` → open Proof → Approve or Reject. On approval the wallet is credited once and a receipt appears under the user's Deposit list (printable page; "Save as PDF" via browser print).

## Create the ZIP
From the folder that CONTAINS `boostora/`:
```bash
zip -r boostora-flask-sqlite-v1.zip boostora -x "*/__pycache__/*" "*/.venv/*" "*/*.db" "*/uploads/*" "*/.env"
```
Windows: right-click the folder → Send to → Compressed folder (delete `.venv`, `*.db`, `uploads` and `.env` first). Never zip your real `.env` or database.

## Known bugs and limitations
- **Not deployed, not deployment-ready.** Only `python3 app.py` (Flask dev server) was run. gunicorn/Render/Cloudflare were never tried; under gunicorn the sample services would not be seeded (seeding only happens via `python3 app.py`).
- Flask + SQLite, not FastAPI + PostgreSQL. No migrations tool.
- `.env` is not loaded automatically. If `SECRET_KEY` is unset, a random one is generated each start, which logs everyone out on restart and breaks multi-worker use.
- **No email sending.** Verification/reset links appear on screen (`DEV_MODE=1`) or in the server log. Never use DEV_MODE=1 on a public server.
- **PayPal, Visa/Mastercard and crypto are NOT integrated.** Only a generic signed-webhook helper and idempotent credit function exist (unit-tested, no HTTP route uses them). No deposit fees/min/max limits (only a Cash Plus on/off setting).
- **Points can't be earned in the UI**: redemption works, but nothing awards points yet and admins have no grant screen. Promotions/campaigns are not implemented.
- Tickets: no file attachments, no priority/assignment UI (columns exist), no admin ticket filters/search.
- Admin: no charts, no audit log, no edit/delete for services (add and enable/disable only), no pricing/fee settings, no user suspend, no manual wallet adjustments.
- Orders: no real fulfillment/provider API; admin sets statuses by hand. "Partial" status gives no partial refund. Toggle buttons in Admin > Services are labelled "Save" (cosmetic).
- Receipts are printable HTML pages, not generated PDF files.
- Arabic covers only the main navigation, buttons and some labels; most other text stays English. Layout is RTL-aware but was never checked visually.
- Security: login lockout is per account only (no IP rate limiting); no CAPTCHA; security headers are minimal (no CSP); uploads are validated by file signature and size (5 MB) only, not virus-scanned.
- Never opened in a real browser or on a phone by the developer; mobile responsiveness is untested. Services seeded at first run are placeholders with placeholder prices.
- Legal/compliance: selling social-media engagement may breach platform terms and payment-provider rules; crypto and Cash Plus legality in Morocco has not been verified.

## Tested (automated, passing)
Wallet ledger, Cash Plus approval/reject/duplicate protection, orders and refunds, registration/verification/login/lockout/reset (service layer), roles, tickets, points redemption, webhook signature helper, and over HTTP: CSRF rejection, login/registration, 20 categories listed, RTL switch, admin-only access (403), proof upload validation, deposit approve-once, receipt access control, ordering/cancelling, ticket access control and replies, service add/toggle.
**Not covered by automated tests:** forgot/reset password pages over HTTP, admin users/role page, admin orders page beyond one status change, notification page rendering details, any browser/JS behaviour (including the live price total), gunicorn.

## Upload to a private GitHub repository named `boostora`
1. On github.com click **New repository**. Name: `boostora`. Visibility: **Private**. Do NOT tick "Add a README", ".gitignore" or a license (the project already has them).
2. In a terminal, from inside the extracted `boostora/` folder:
```bash
git init -b main
git add .
git status          # check: no .env, no *.db, no uploads/, no .venv in the list
git commit -m "BOOSTORA Flask + SQLite v1"
git remote add origin https://github.com/YOUR-USERNAME/boostora.git
git push -u origin main
```
3. Sign in when prompted (GitHub needs a personal access token or the GitHub CLI/credential manager, not your account password).
4. Keep the repository private: it will later hold deployment settings. Never commit `.env`, a real `SECRET_KEY`, the SQLite database or the `uploads/` folder (all are already in `.gitignore`).

This only stores the code on GitHub. It does not deploy anything, and this version is not production-ready or deployment-ready.
