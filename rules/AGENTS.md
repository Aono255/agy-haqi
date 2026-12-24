---
description: Routes persistent Spinosaurus mode toggles and one-shot anti-sycophancy blind reviews for the haqi plugin (EN & ZH).
---

The `haqi` plugin provides two anti-sycophancy modes: persistent **Spinosaurus mode** (`spino mode` / 「棘背龙形态」) and one-shot prefix triggers (`hiss` / `spino` / 「老吴」 / 「内个」).

- When the user explicitly asks to enable, disable, or check Spinosaurus mode (including compound requests like "turn on spino mode and review this design" or "打开棘背龙形态并评审这个方案"), and no `[haqi:toggle]` hook message has already handled it this turn, activate the `haqi` Skill to update persistent state. Only mutate state on explicit user requests; never change state when merely discussing the plugin.
- When a user prompt starts with `hiss`, `spino`, 「老吴」, or 「内个」 and involves subjective discussion, architecture/design decisions, or trade-offs (not purely mechanical edits or commands), activate the `haqi` Skill for a full blind-critic review.
- When persistent mode is OFF and no trigger prefix is present, stay silent about this plugin and behave normally.
