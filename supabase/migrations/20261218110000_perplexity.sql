-- D-042: Perplexity's terms and Agent API were read on 18 December 2026. Its answers are not
-- shared between customers until the team confirms that the terms allow it (Q-014).
-- Without PERPLEXITY_API_KEY no question is sent to it.
update public.engines set enabled = true where id = 'perplexity';
