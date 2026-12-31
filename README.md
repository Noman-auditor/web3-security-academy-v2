# Web3 Security Academy — Advanced Edition 2.0

Mobile-first Bengali Web3 security learning platform. Stack: FastAPI + PostgreSQL (Neon on Vercel) / SQLite (local development) + HTML/CSS/JavaScript.

## Included features

- Public learning access: no login, registration, or account page in the website UI.
- PostgreSQL support for Vercel deployments; SQLite is retained for local-only development.
- One-time SQLite-to-PostgreSQL migration helper.
- 12 modules / 60 lessons with explanations, examples, code samples, practice tasks, quizzes and mini projects.
- Per-user lesson progress and quiz scores, learning analytics and leaderboard.
- Five guided defensive security labs using fictional scenarios (access control, reentrancy, oracle, signatures, upgradeability).
- Solidity text editor with local browser save, copy and simple static keyword hints. It does **not** compile or execute code.
- Bengali learning assistant with built-in answers. Optional OpenAI-compatible API configuration for live AI responses.
- Printable completion certificate after 80% lesson completion.
- Admin panel and account-management pages are removed from the public website.
- Responsive premium dark UI for Android and desktop.

## Run in Termux (Android)

```bash
pkg update && pkg upgrade
pkg install python
cd ~/storage/downloads
unzip web3-security-academy-v2.zip
cd web3-security-academy
pip install -r requirements.txt
export ACADEMY_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in the phone browser. If the ZIP is stored elsewhere, change the `cd` path accordingly.

## Public learning mode

The website opens directly without login or registration. Lesson completion, quiz results, lab completion and Solidity editor drafts are saved in the visitor's browser local storage. This means progress is device/browser-specific and is not synced between devices. The admin panel, login page, registration page and account page are not part of the public frontend.

## Optional live AI tutor

By default, the tutor uses built-in Bengali learning responses. To connect an OpenAI-compatible chat-completions provider, set these before starting the server:

```bash
export AI_API_KEY='your-provider-api-key'
export AI_BASE_URL='https://api.openai.com/v1/chat/completions'
export AI_MODEL='gpt-4o-mini'
```

Keep provider keys on the server; never place them in frontend JavaScript or publish them in GitHub. Provider usage may incur charges.

## Main API routes

- `GET /api/health`, `GET /api/public/curriculum`, `GET /api/public/labs`, `POST /api/public/labs/{lab_id}/submit`, `POST /api/public/tutor`
- `POST /api/account/password`
- `GET /api/curriculum`, `POST /api/progress/{lesson_id}`, `GET /api/analytics`
- `GET /api/leaderboard`, `GET /api/certificate`
- `GET /api/labs`, `POST /api/labs/{lab_id}/submit`, `POST /api/tutor`
- Legacy authenticated endpoints remain server-side but are not exposed by the public frontend.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for Vercel root-directory setup, required environment variables, and the SQLite persistence limitation. Vercel uses managed PostgreSQL when `DATABASE_URL` is configured. See `DEPLOYMENT.md` for setup and optional SQLite data migration.

## Security and production limitations

This is an educational MVP, not a production-hardened SaaS or a formal security certification. Before accepting real student accounts, still add distributed login/tutor rate limits, email verification, password reset, stronger session revocation/rotation, formal schema migrations, automated security tests, monitoring, and a privacy policy. Enable database backups in the managed database provider. Use PostgreSQL for larger concurrent workloads. Configure a unique high-entropy `ACADEMY_SECRET`. Do not expose the development server directly to the public internet.

The Solidity playground only edits text and runs lightweight browser-side keyword checks; it does not compile or execute submitted code. Labs are fixed fictional multiple-choice exercises and do not connect to a blockchain, wallet, RPC endpoint or external target. Certificates are locally generated printable completion records, not externally accredited credentials. AI tutor output may be inaccurate; verify security-critical conclusions independently.

Practice only on contracts, wallets, systems and environments you own or have explicit written permission to test.
# Cyber-Security-
