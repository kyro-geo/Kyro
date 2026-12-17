-- D-043: Anthropic's terms and the web search tool were read on 18 December 2026. The terms let
-- one answer serve several customers, so the engine may use the shared cache; the cache itself
-- stays behind its own flag and covers only generic questions (D-008).
-- Without ANTHROPIC_API_KEY no question is sent to it.
update public.engines set enabled = true, may_cache = true where id = 'claude';
