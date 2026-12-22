-- A bounce or complaint that arrives late, for mail sent to an old address, must not mark the new
-- address (D-083 review). The email change trigger now records when the address changed, and the
-- Resend webhook ignores events for mail sent before that.

alter table public.notification_preferences add column address_changed_at timestamptz;
comment on column public.notification_preferences.address_changed_at is
  'Set by the server when the account''s email address changes. Delivery events for mail sent '
  'before it are ignored.';

create or replace function private.clear_undeliverable() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.notification_preferences (user_id, address_changed_at)
    select p.id, now() from public.profiles p where p.id = new.id
  on conflict (user_id) do update
    set undeliverable = null, undeliverable_at = null, address_changed_at = now();
  return new;
end
$$;
