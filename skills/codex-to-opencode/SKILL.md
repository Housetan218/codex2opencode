---
name: codex-to-opencode
description: Use when the user wants Codex to ask local Opencode for a review, second opinion, or follow-up, including prompts like ask Opencode, ask oc, send to Opencode, 问问oc, 给oc看看, 让oc review一下, or continue the Opencode thread.
---

# Codex To Opencode

This skill is a thin wrapper around the local `codex2opencode` bridge.

## Use Cases

- `ask Opencode about this`
- `send this to Opencode`
- `let Opencode review this`
- `give this to Opencode`
- `continue the Opencode thread`
- `start a fresh Opencode conversation for this workspace`
- `ask oc`
- `send this to oc`
- `let oc review this`
- `问问 Opencode`
- `问问oc`
- `给 Opencode 看看`
- `给oc看看`
- `让 Opencode review 一下`
- `让oc review一下`
- `发给 Opencode`
- `发给oc`

Treat `oc` as `Opencode` when the request clearly means an Opencode handoff or review.
Do not treat bare `opencode` alone as a trigger.
Do not treat bare `oc` alone as a trigger.
The request should clearly include ask, review, check, continue, send, or look intent.

## Rules

- Keep this skill thin.
- Do not parse Opencode JSONL in the skill.
- Do not manage Opencode session files in the skill.
- Do not implement retries in the skill.
- Let `codex2opencode` own session state, timeout handling, export verification, and error translation.

## Commands

Default ask in current workspace thread:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD"
```

Named thread:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --thread "<THREAD_NAME>"
```

Fresh thread:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --new
```

Fork the current mapped session:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --fork
```

Fork with an Opencode title:

```bash
codex2opencode ask --prompt "<USER_PROMPT>" --workspace "$PWD" --fork --title "<TITLE>"
```

Status:

```bash
codex2opencode status --workspace "$PWD"
```

Forget:

```bash
codex2opencode forget --workspace "$PWD"
```

Garbage collection:

```bash
codex2opencode gc --max-age-days 7
```

Doctor:

```bash
codex2opencode doctor --workspace "$PWD"
```

## Behavior

1. Collect the user prompt.
2. Decide whether default thread, named thread, `--new`, or `--fork` is requested.
3. Invoke `codex2opencode`.
4. Return stdout as Opencode's answer.
5. If the bridge exits non-zero, surface stderr clearly.
6. Do not mutate bridge state outside the bridge itself.
