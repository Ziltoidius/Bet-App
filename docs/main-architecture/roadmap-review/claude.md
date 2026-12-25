# Claude review handoff

**Pending owner execution.** No Claude findings have been recorded.
This review can wait until P4 evidence is frozen. It does not block P4.

1. Use the same snapshot and sanitized archive described in the
   [review brief](README.md). Record the branch, commit, local file
   manifest, archive checksum and UTC cutoff used by Codex.
2. From the repository root run `claude` and use `/login` if prompted.
   Start a fresh conversation. Keep access read-only and exclude secrets,
   production services and the other reviewer's conclusions.
3. Paste the prompt below with the baseline identifiers. Provide isolated
   test results if the reviewer cannot run them safely.
4. Save the response unchanged as `claude-YYYY-MM-DD.md` in this folder.
   Link it here and in the [register](register.md). Record the model,
   review date, evidence and any checks that could not run.
5. After both independent reports are saved, compare findings by requirement.
   Reproduce disputed issues before assigning severity or changing code.
   Keep each original report intact.

## Prompt

> Independently review the supplied Bet App baseline from P0 through P4.
> Read CLAUDE.md, the shared project requirements, roadmap v2.3 including
> §15, phase evidence and the architecture change record. Follow the review
> brief in docs/main-architecture/roadmap-review/README.md. Do not read
> Codex findings or consolidated conclusions. Do not modify files, contact
> providers, send messages or change schedules. Return Markdown with the
> baseline, scope, as-built flow, requirement-by-requirement verdicts,
> reproducible findings with file and function references, severity, impact,
> proposed fixes and retests. Separate observed failures from hypotheses.
> Identify missing evidence, design risks and blockers to P5. Include the
> commands actually run and their results. Do not approve gates.
