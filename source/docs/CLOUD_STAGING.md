# Cloud staging setup (not public deployment)

The default remains SQLite. A separate, dedicated Supabase project is required. Do not apply the schema to unrelated projects. Run `source/database/roadsight_schema.sql` in the new project's SQL editor once. Verify grants and RLS before any real data.

Configure environment variables privately in the Mac terminal; never put the secret key in GitHub, frontend JavaScript, screenshots, or chat. Use the project's server secret key (sb_secret_...), not its publishable key. Start from source/ with the existing venv active.

    export ROADSIGHT_SUPABASE_URL='https://YOUR_PROJECT_REF.supabase.co'
    # Enter secret without echo (zsh)
    read -rs 'ROADSIGHT_SUPABASE_SECRET_KEY?Supabase secret key: '; export ROADSIGHT_SUPABASE_SECRET_KEY; echo
    ROADSIGHT_REPORT_STORAGE=supabase ROADSIGHT_LOCAL_REPORTS=1 python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000. Verify cloud banner, use synthetic/non-sensitive evidence and public or fictional coordinates, save a test report, check dashboard filters, evidence, status and delete. To return to SQLite stop the server and launch without the cloud storage setting. Existing SQLite data is not copied automatically.

The table has RLS enabled and no anon/authenticated access. Only the backend server secret is used. No public access or Supabase Auth setup is enabled. This is a local-only staging adapter, not a production security boundary. Never expose this backend to the internet or behind a proxy in its present form. A 1,000-report database cap and 100 KiB compressed JPEG cap keep staging usage small; images use base64 text (roughly 133 KiB maximum each before database overhead). Video summaries have no stored video. Counts use bounded result queries, evidence is loaded on demand. No promise of unlimited use, uptime or free hosting. No external data migrated.

See https://supabase.com/pricing and https://supabase.com/docs/guides/api/api-keys.
