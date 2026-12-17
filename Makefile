# Runs the evaluations of CLAUDE.md, Section 9. Calls no paid API.
.PHONY: eval
eval:
	uv run python eval/harness.py
