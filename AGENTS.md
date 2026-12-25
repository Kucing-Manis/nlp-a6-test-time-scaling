# Repository instructions

## Start here for extension work

Branch `extension/local-verifiers`. Read [docs/extension-plan.md](docs/extension-plan.md) first: it records the current phase, the decisions already taken, and what is blocked. Phase 1 is specified in [docs/extension-phase1-scoring-task.md](docs/extension-phase1-scoring-task.md). The core experiments and their frozen evaluation policy are unchanged by this branch.

## Research context

Read [docs/decisions.md](docs/decisions.md) before implementing experimental methods. Treat provisional choices as configurable, not finalized. Ask before changing the research protocol or expanding the requested scope.

## Implementation

- Keep generation, answer evaluation, selection, verification, and resource accounting separable. Prefer simple, testable interfaces and avoid unnecessary dependencies.
- Preserve stable question, run, candidate, and configuration identifiers; keep raw responses and request metadata separate from derived results.
- Never provide reference answers to generators, refiners, or verifiers. Use reference answers only for evaluation and oracle analysis.
- Preserve shared candidate pools, predetermined ordering, and the documented failure policy. Do not silently regenerate invalid answers or discard failed questions from accuracy denominators.
- Use mocked API calls in automated tests. Do not make paid requests, launch large experiments, or modify held-out test configurations without explicit approval.
- Read credentials from environment variables; never commit, print, or log secrets. Avoid committing large raw artifacts unless explicitly agreed.
- Run relevant tests and report changes, test results, assumptions, and unresolved issues. Do not claim results that were not measured.

## Windows sandbox testing

Run pytest directly in the workspace-write PowerShell session with the [README procedure](README.md#windows-workspace-write-sandbox). Disable the cache provider and use a fresh `artifacts/pytest-<GUID>` directory on every run. Leave prior test directories in place.

## Documentation

When creating or editing a research log, read the [research log guide](docs/research-logs/README.md) and use the [entry template](docs/research-logs/TEMPLATE.md). Check existing entries and linked artifacts before describing outcomes. Label proposed work and unverified results explicitly. Preserve earlier findings and document substantive corrections as described in the guide.

Update durable decisions only when agreed; record rationale and link supporting evidence. Keep public documentation research-focused; use `personal/` for informal notes. Do not create commits or push changes unless requested.
