# Web3 Security Academy — Advanced Edition 2.0

Mobile-first Bengali Web3 security learning platform. Stack: FastAPI + SQLite + HTML/CSS/JavaScript.

## Included features

- Student registration/login, signed expiring bearer sessions, PBKDF2 password hashing and password change.
- 12 modules / 60 lessons with explanations, examples, code samples, practice tasks, quizzes and mini projects.
- Per-user lesson progress and quiz scores, learning analytics and leaderboard.
- Five guided defensive security labs using fictional scenarios (access control, reentrancy, oracle, signatures, upgradeability).
- Solidity text editor with local browser save, copy and simple static keyword hints. It does **not** compile or execute code.
- Bengali learning assistant with built-in answers. Optional OpenAI-compatible API configuration for live AI responses.
- Printable completion certificate after 80% lesson completion.
- Admin user overview, student/admin role changes, lesson editor, dashboard statistics and recent audit log.
- Responsive premium dark UI for Android and desktop.

## Run in Termux (Android)

```bash
pkg update && pkg upgrade
pkg install python
cd ~/storage/downloads
unzip web3-security-academy-v2.zip
cd web3-security-academy
pip install -r requirements.txt
export ADMIN_PASSWORD='Use-A-Strong-Unique-Password'
export ACADEMY_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in the phone browser. If the ZIP is stored elsewhere, change the `cd` path accordingly.

## First admin login

- Email: `admin@academy.local` (or set `ADMIN_EMAIL` before first launch)
- Password: the `ADMIN_PASSWORD` value set before first launch.
- If `ADMIN_PASSWORD` is not set on a brand-new database, the legacy starter default is `ChangeMe123!`. Do not use that for deployment.

The admin account is created only once. Changing `ADMIN_PASSWORD` after the database already exists will not reset the saved password. Password can be changed from My Account after login.

## Optional live AI tutor

By default, the tutor uses built-in Bengali learning responses. To connect an OpenAI-compatible chat-completions provider, set these before starting the server:

```bash
export AI_API_KEY='your-provider-api-key'
export AI_BASE_URL='https://api.openai.com/v1/chat/completions'
export AI_MODEL='gpt-4o-mini'
```

Keep provider keys on the server; never place them in frontend JavaScript or publish them in GitHub. Provider usage may incur charges.

## Main API routes

- `GET /api/health`, `POST /api/register`, `POST /api/login`, `GET /api/me`
- `POST /api/account/password`
- `GET /api/curriculum`, `POST /api/progress/{lesson_id}`, `GET /api/analytics`
- `GET /api/leaderboard`, `GET /api/certificate`
- `GET /api/labs`, `POST /api/labs/{lab_id}/submit`, `POST /api/tutor`
- Admin: `GET /api/admin/users`, `PATCH /api/admin/users/{user_id}/role`, `PUT /api/admin/lessons/{lesson_id}`, `GET /api/admin/stats`, `GET /api/admin/audit-logs`

## Security and production limitations

This is an educational MVP, not a production-hardened SaaS or a formal security certification. Before public deployment, add HTTPS/reverse proxy, login and tutor rate limits, CSRF strategy, email verification, password reset, stronger session revocation/rotation, database migrations/backups, automated security tests, monitoring, and a privacy policy. Use PostgreSQL for larger concurrent workloads. Configure a unique high-entropy `ACADEMY_SECRET` and a strong admin password. Do not expose the development server directly to the public internet.

The Solidity playground only edits text and runs lightweight browser-side keyword checks; it does not compile or execute submitted code. Labs are fixed fictional multiple-choice exercises and do not connect to a blockchain, wallet, RPC endpoint or external target. Certificates are locally generated printable completion records, not externally accredited credentials. AI tutor output may be inaccurate; verify security-critical conclusions independently.

Practice only on contracts, wallets, systems and environments you own or have explicit written permission to test.
