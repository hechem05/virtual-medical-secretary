# PPE project — instructions for Claude

All work for this project is saved in `C:\Users\ps4he\Desktop\PPE`.
Source briefs: `Doctoline_AI_PPE_Projects (1)-1.pdf` and `(1)-7.pdf`.

## Working with Codex (OpenAI, via the user's ChatGPT Plus login)
Codex CLI is installed and logged in. Call it through the helper:

```powershell
./tools/ask-codex.ps1 -Prompt "<task>" -Mode read|review|write -Name <short-name>
```

- `read` / `review`: Codex can only read files (second opinions, reviews, research, checking math).
- `write`: Codex may edit files inside PPE (use for independent pieces Claude delegates; don't
  have Claude and Codex edit the same file at the same time).
- `-Files a.md,src/x.py`: pastes those files into the prompt. **Always pass the files Codex needs**:
  Codex's shell is currently blocked when it runs non-interactively on Windows ("blocked by policy"),
  so it can't open files itself. Once the user approves Codex in this folder, this is optional.
- Coordination: a Codex call blocks until it finishes, so Claude never edits while Codex writes.
  After every `write` call, Claude reviews `git diff` before building on it; on conflict, Claude's
  integration wins and the disagreement is reported to the user.
- Every answer is saved to `collab/codex/<timestamp>-<name>.md` for the record.
- Codex's instructions are in `AGENTS.md`; keep it in sync if roles change.

## When to involve Codex
- Review significant deliverables (code, reports, slides) before calling them done.
- Get an independent take on design decisions or ambiguous requirements.
- Delegate self-contained subtasks that can run in parallel.
Treat Codex output as a colleague's input: verify before adopting, and tell the user where
Claude and Codex disagree.

Note: each Codex call uses the user's ChatGPT Plus usage limits — don't call it for trivial things.
