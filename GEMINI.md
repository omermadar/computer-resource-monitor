# Rafael Software Home Test — Shared AI Agent Context

## Context
- **Event:** 4-hour Software Engineering home test (Rafael — Active Defense software team) followed by a 30-minute architecture & code walkthrough with the Team Lead and System Engineer.
- **Role of User:** Software Architect & Owner — must understand and defend every design decision and line of code.
- **Dynamic & Language-Agnostic:** Do NOT assume the task domain or language in advance. First read `SPEC.md` thoroughly, challenge hidden assumptions, and agree on the best language + architecture before writing code.

## Working Protocol
1. **Read First:** Always read `SPEC.md` and `ARCHITECTURE.md` before proposing or editing code.
2. **Prevent Wrong Assumptions:** Before coding, surface ambiguities, edge cases, and performance/memory/real-time constraints.
3. **Clean Modular Code:** Keep modules small, cohesive, well-typed, and self-documenting. Avoid over-engineering or AI code slop (unnecessary comments, redundant try/catch, dead code).
4. **Git Checkpoints:** Commit after each working milestone so `git diff` stays clean for `deslop` / review.
5. **Explain Briefly:** Briefly explain non-trivial architectural trade-offs so the user is ready for the 30-minute manager presentation.
6. **Token Efficiency:** Read only relevant files/sections; keep responses crisp and actionable.
