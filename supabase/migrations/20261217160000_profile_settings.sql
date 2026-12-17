-- Settings > Profile (FR-10.9): company, country and language. The country sets the default
-- currency; the language is for emails and reports. Drafts choose their own language.

alter table public.profiles
  add column company text check (char_length(company) <= 200),
  add column country text check (country ~ '^[A-Z]{2}$'),
  add column language text not null default 'en' check (language in ('en', 'ur', 'ur_latn'));
comment on column public.profiles.country is 'ISO 3166-1 alpha-2. PK means PKR by default.';
comment on column public.profiles.language is 'en, ur (Urdu script) or ur_latn (Roman Urdu).';
