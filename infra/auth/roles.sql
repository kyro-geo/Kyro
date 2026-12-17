-- Runs once, when the local database is created. A hosted project has its own password.
\set password `echo "$POSTGRES_PASSWORD"`
alter user supabase_auth_admin with password :'password';
