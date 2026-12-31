# Vercel + Neon deployment

## Architecture

- GitHub stores the source and triggers Vercel deployments.
- Vercel hosts the FastAPI app and static frontend at the free `*.vercel.app` URL.
- Neon PostgreSQL stores persistent users, progress, quiz/lab attempts, lesson overrides and audit logs.
- SQLite is for local Termux development only. Do not use it for Vercel production data.

## 1. Create the Neon database

1. Create a Neon project and database.
2. Copy the **pooled** PostgreSQL connection string from Neon.
3. Keep it private. Do not commit it to GitHub or put it in frontend JavaScript.

## 2. Configure Vercel

1. Import `Noman-auditor/web3-security-academy-v2` in Vercel.
2. Set Root Directory to `web3-security-academy` if this folder is the repository root's child. If the repository itself contains `main.py` at root, use `.` instead.
3. Add Environment Variables for Production (and Preview if desired):
   - `DATABASE_URL`: Neon pooled connection string.
   - `ACADEMY_SECRET`: unique random secret, at least 32 random bytes.
4. Generate a secret locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
5. Redeploy after saving environment variables.

The app creates its tables on startup. Check `https://YOUR-PROJECT.vercel.app/api/health`. It should report `status: ok` and `database: connected`.

## 3. Optional SQLite data migration

If the old SQLite database contains accounts/progress to preserve:

1. Download/copy the old `data/academy.db` to your local project folder.
2. Set `DATABASE_URL` to the Neon connection string in your local shell.
3. Start the app once with `DATABASE_URL` set so PostgreSQL tables are created.
4. Run `SQLITE_SOURCE=data/academy.db python scripts/migrate_sqlite_to_postgres.py`.
5. Verify row counts and verify the public curriculum and practice lab endpoints after deployment.

Do not run the migration repeatedly against live data without first taking a database backup. The script uses conflict-ignore semantics and is intended for a one-time initial copy.

## 4. Local Termux development

Without `DATABASE_URL`, the app uses local SQLite:

```bash
pkg update && pkg install python
python -m pip install -r requirements.txt
export ACADEMY_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

## Important production limits

This is an educational MVP, not a fully audited SaaS. The code still needs distributed rate limiting, email verification, password reset, session revocation/rotation, schema migration tooling, automated security tests, monitoring, backup/restore drills, privacy/terms pages and a professional security review. Do not treat the static Solidity keyword hints as an audit. The learning curriculum also needs subject-matter review and lesson-by-lesson original content before representing it as a professional certification course.
