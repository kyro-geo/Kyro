-- D-039, D-041: the team keeps Gemini, and its current terms were read again on 18 December 2026.
-- Its answers are never shared between customers: the terms bar caching, so may_cache stays off.
-- Without GEMINI_API_KEY no question is sent to it.
update public.engines set enabled = true where id = 'gemini';
