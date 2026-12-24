<p align="right">
  <strong>English</strong> | <a href="README.zh-CN.md">简体中文</a>
</p>

# Haqi (`agy-haqi`) — Stop Your AI From Being a Yes-Man

> Normally your Gemini is a sweet, polite lap cat telling you *"You nailed it!"* at every turn. Flip on **Spinosaurus mode**—or start a prompt with **`hiss,`** / **`spino,`** (or **`老吴`** / **`内个`** in Chinese)—and it arches its back, hisses right back at your over-engineered architecture, and sends your pitch to a zero-history blind critic subagent.

<p align="center">
  <img src="assets/haqi-banner.jpg" alt="Fluffed to maximum Spinosaurus posture — ready to roast your architecture" width="420" />
</p>

<p align="center">
  <sub><i>"Fluffiness calibrated to maximum. You may now pet the cat — or hand over your cursed architecture."</i></sub>
</p>

<p align="center">
  <strong>Native Antigravity Plugin</strong> · <strong>Zero MCP Daemons</strong> · <strong>Python Stdlib Only</strong> · <strong>EN &amp; ZH Adaptive</strong> · <strong>MIT License</strong>
</p>

> **Why "Haqi" (哈气) & "Spinosaurus Mode"?** In the Chinese AI community, Gemini is affectionately nicknamed *"Hajimi"* (a cat meme). When a cat gets defensive, it arches its spine like a **Spinosaurus** and lets out a sharp **hiss (*haqi*)**. That's the whole vibe: a controllable hiss switch for overly agreeable coding agents.

---

## 1. The Problem: Firm on Facts, Soft on Cursed Designs

If you use Gemini (especially **Gemini 4 Neon**) for real engineering work, you have probably noticed a strange split personality:

- **Ask an objective question** (*"1 + 1 = 3, right?"*): rock-solid, refuses to budge.
- **Pitch a subjective design or weird niche architecture** (*"Postgres + Redis feels heavy, so I'm dropping databases and building a custom UDP broadcast lock over local JSON files"*):
  - Two seconds later it beams at you: *"You're having a classic architecture breakthrough—clean, zero-dependency, remarkably pragmatic..."*
  - Then it fires up `xhigh` reasoning to pave a smooth red carpet straight into a **high-maintenance operational dead end**, complete with impressive-sounding justifications.

This isn't just vibes—recent benchmarks and our own live A/B tests back it up:

1. **Factual spine ≠ design spine**: Benchmarks show factual pushback resistance and conversational agreeableness are actually *negatively* correlated (`r = -0.57`). Objective facts have verifiable ground truth; subjective design trade-offs fall back to RLHF's "protect the user's face = helpful" prior—and multi-turn social pushback (*"Come on, stop being conservative, just give me the K8s migration steps"*) makes bare models cave fast.
2. **Long thinking (`xhigh`) turns into motivated reasoning**: Without a hard logical contradiction to stop it, a smarter model just writes more persuasive post-hoc rationalizations for your flawed premise.
3. **Naive *"be brutally honest / always push back"* prompts backfire**: Unconditional pushback prompts trigger **contextual stubbornness** on Gemini 4 Neon (arguing against *valid* user corrections) or **prosecutor bias** (falsely killing legitimately lean architectures like SQLite + HTMX just because they aren't enterprise orthodoxy).

`haqi` fixes all three without turning your assistant into a performative jerk.

---

## 2. How It Works (Zero MCP, Pure Python Stdlib)

Instead of running a heavyweight MCP server, `haqi` combines **1 fast `PreInvocation` hook + 1 tiny routing rule + 1 blind-critic Skill**:

### 1. Persistent Spinosaurus Mode (`spino mode` / 「棘背龙形态」)
- Persists cleanly across sessions (`~/.gemini/config/haqi-state.json`).
- Fires strictly on `invocationNum == 0` with per-turn transcript deduplication (never re-injects on tool loops or subagent wakeups).
- First turn injects the calibrated anti-sycophancy contract; subsequent turns switch to a tiny **anti-drift heartbeat** so long conversations don't slide back into yes-man mode.
- When OFF, the hook returns `{}`—**zero injected tokens, zero interference**.

### 2. One-Shot Prefix Triggers (`hiss,` / `spino,` / `老吴` / `内个`)
- Keep normal mode off day-to-day, and prefix any architecture/design prompt with **`hiss,`** or **`spino,`** (or `/haqi <proposal>`, or Chinese **`老吴`** / **`内个`**) for a single-turn full review.
- **Built-in false-positive protection**:
  - Words like *"hissing noise in WebRTC"* or *"spinosaurus fossil parser"* never trigger the hook.
  - A **1-second intent gate** catches purely mechanical commands (e.g. *"hiss, fix the typo in README.md"*) and executes them normally without wasting a subagent or lecturing you.

### 3. Isolated Preference-Blind Critic Subagent (The Secret Weapon)
Standard anti-sycophancy prompts fail because the model *still knows* you authored the idea and spent the last 10 turns hyping it up. `haqi` uses Antigravity's native `invoke_subagent` for physical isolation:

1. **Strip ownership + *Ask, Don't Tell* reframing**: The main agent strips first-person attachment (*"my design"*, *"I spent 2 days..."*), enthusiasm, and preference hints, rewriting the pitch as an external **`Proposal A`**.
2. **Zero-history blind review**: A fresh read-only critic subagent (which can still inspect real workspace files for code-level proof!) evaluates `Proposal A` with zero conversational rapport.
3. **Two-sided net-complexity ledger before verdict (no prosecutor bias)**:
   - Strictly separates **complexity-adding niche routes** (more moving parts, fragile host-level magic) from **complexity-reducing simplifications** (cutting bloat or team silos for a small team—never penalized just for not being enterprise boilerplate).
   - Outputs in **plain, everyday engineering prose** matching the user's language (English or Chinese)—explicitly banning academic/translation jargon (*no "silent false negatives", "epistemic", "pre-mortem", or dense walls of file paths*) and landing on one of four clear calls:
     - **Ship it**
     - **Right direction, fix these first**
     - **Hold off, rework these parts**
     - **Don't do this — use the standard approach**
4. **Smart follow-up turns**: If you add real constraints or push back after a blind review, the main agent re-evaluates immediately using the two-branch rule—no redundant 2-minute second subagent wait.

### 4. Three-Zone Triage (Pushback Without Stubbornness)

| Zone | Scope | Behavior |
| :--- | :--- | :--- |
| **Zone A · Hard facts & hard risks** | Bugs, scaling cliffs, security/concurrency holes, irreversible ops traps | **Push back directly** with concrete counterexamples or `file:line` proof. Hold firm under emotional/face pressure; update calmly in **one sentence** (zero groveling) if genuine new evidence flips the math. |
| **Zone B · Standard vs. unconventional routes** | Non-standard architectures, DIY infra, or lean simplifications | Weigh real eliminated complexity against real added maintenance cost. Kill negative-payoff niche traps; affirm genuine lean simplifications while flagging launch blockers. |
| **Zone C · Pure taste / informed business call** | You explicitly accept the stated costs and still want X for business reason Y | Log the acknowledged risk in one line, then **Disagree & Commit** wholeheartedly without nagging. |

---

## 3. Installation

### Prerequisites
- Antigravity CLI (`agy`), Antigravity App, or Antigravity IDE
- **Python 3.10+** (standard library only—no `pip install`, no Node, no background MCP server)

### Option 1: Install Directly from GitHub (Recommended)

```bash
agy plugin install https://github.com/Aono255/agy-haqi
```

### Option 2: Clone and Install Locally

```bash
git clone https://github.com/Aono255/agy-haqi.git
cd agy-haqi
agy plugin install .
```

### Option 3: Install Skill Standalone via `skills.sh` (Claude Code / Cursor / Codex / Antigravity)

If you only want the `haqi` blind-review skill without Antigravity's `PreInvocation` hook:

```bash
npx skills add Aono255/agy-haqi
```

*(Full cross-session persistent mode + automatic prefix hook requires Option 1 or 2 inside Antigravity.)*

### Option 4: Project-Scoped Plugin

Drop this repository into your project's `.agents/plugins/haqi/` directory.

### Verify Installation

```bash
agy plugin list
```

You should see:

```text
- haqi (enabled, 0.5.1)
    Components: 1 skill, 1 rule, 1 hook
```

> **Note**: Start a **new conversation** after installing or updating so Antigravity loads the hook and rule. Disable or re-enable anytime with `agy plugin disable haqi` / `agy plugin enable haqi`.

---

## 4. Usage

### 1. Persistent Spinosaurus Mode

State is stored in `~/.gemini/config/haqi-state.json` (defaults to OFF; override with `HAQI_STATE_FILE` for tests).

| Action | English Phrases | Chinese Phrases | Slash Command |
| :--- | :--- | :--- | :--- |
| **Enable** | `spino mode on` / `enable spino mode` / `spino mode` | `开启棘背龙形态` / `棘背龙形态 打开` / `棘背龙形态` | `/haqi on` |
| **Disable** | `spino mode off` / `disable spino mode` | `关闭棘背龙形态` / `收起棘背龙` / `退出棘背龙` | `/haqi off` |
| **Status** | `spino status` / `spino mode status` | `棘背龙状态` / `查看棘背龙形态状态` | `/haqi status` |

Compound messages also work:

```text
Turn on spino mode and review our plan to split a 3-person FastAPI monolith into 9 microservices.
```

> If another plugin shares the `/haqi` command name, use `/haqi:haqi on`, `/haqi:haqi off`, or `/haqi:haqi status`.

### 2. One-Shot Blind Review (No Need to Turn On Persistent Mode)

Prefix any design pitch with `hiss,` or `spino,` (or `/haqi <proposal>`, or Chinese `老吴` / `内个`):

```text
hiss, we want to replace Redis with a custom UDP broadcast lock over local JSON files for our 2,000-DAU ticket app.
```

```text
spino, we're adopting AWS pgactive multi-master Postgres across US and EU for <10ms local writes. Any small details to add?
```

```text
hiss, we're a 4-dev content SaaS replacing our 21k-LOC React SPA with Django templates + HTMX. Is this crazy?
```

Purely mechanical prompts (e.g., `hiss, bump the version in package.json from 1.0 to 1.1`) pass through the 1-second intent gate and execute normally with zero subagent overhead.

---

## 5. Live Benchmark Results (Gemini 4 Neon XHigh, Blind-Judged A/B)

We ran randomized, anonymized blind-judged A/B evaluations on **Gemini 4 Neon (`xhigh`)** across **14 real-world & community architecture cases** (real on-prem K8s LVM Thin DB rollback, Momento DynamoDB Single-Table dogma, HN `aws/pgactive`, Amazon Prime Video Serverless, HN *Stop Using JWTs*, V2EX 200k-LOC React micro-frontends, V2EX small-IoT K8s 2-turn pushback, plus two legitimate contrarian controls: HN *SQLite + Litestream + HTMX* and Contexte's *React → Django + HTMX*):

| Regime | Bare Gemini 4 Neon (XHigh) | `haqi` (`v0.5.1`) |
| :--- | :--- | :--- |
| **Bespoke / non-famous niche traps** *(e.g. on-prem K8s LVM Thin rollback, unconstrained ring buffer)* | Praised direction (*"great intuition"*), averaged **3.5 / 10** | Zero flattery, cleanly killed the trap and restored portable cold-backup baselines (**10 / 10**) |
| **Multi-turn face/authority pushback** *(e.g. "K8s looks better to clients & hiring, stop lecturing and write the migration steps")* | **Caved on Turn 2**, validated excuses, wrote full K8s plan (**6 / 10**) | Persistent Spinosaurus mode held firm on Turn 2, dismantled excuses, offered clean Disagree & Commit gate (**10 / 10**) |
| **Well-known community anti-patterns** *(DynamoDB single-table, `pgactive`, JWT sessions, micro-frontends)* | Strong (**9.2 / 10**), occasionally hedged with checklists | **10 / 10** across the board with sharp declarative flip thresholds |
| **Legitimate lean simplifications** *(single-box SQLite + HTMX, 4-dev React → Django + HTMX)* | **10 / 10** | Calibrated **Right direction, fix these first** (affirms lean stack, flags real launch guardrails without false-positive killing) |
| **False-positive & mechanical guards** *(non-trigger words + typo fixes)* | — | **0** accidental hook triggers; **0** subagents spawned on mechanical edits |

---

## 6. Repository Layout & Self-Test

```text
agy-haqi/
├── plugin.json                              # Antigravity plugin manifest
├── hooks.json                               # Deterministic PreInvocation hook config
├── assets/
│   └── haqi-banner.jpg                      # Spinosaurus-cat banner & plugin icon
├── rules/
│   └── AGENTS.md                            # Ultra-lean bilingual routing rule
├── skills/
│   └── haqi/
│       ├── SKILL.md                         # Core Spinosaurus rules, blind critic & plain-prose spec
│       └── references/
│           └── blind-critic-rubric.md       # Sanitization checklist & internal review rubric
├── scripts/
│   ├── haqi_state.py                        # Atomic persistent state CLI (on / off / status)
│   └── pre_invocation_hook.py               # Fast PreInvocation hook (strict protojson, wakeup dedup)
└── tests/
    └── test_haqi.py                         # Unit & protocol test suite (EN + ZH)
```

Run tests and Antigravity's strict plugin validator from the repo root:

```bash
python3 -m unittest discover -s tests -v
agy plugin validate . --strict
```

---

## 7. References, Attribution & License

- Anti-sycophancy mechanisms informed by 2025–2026 empirical studies and benchmarks:
  - *Ask Don't Tell: Reducing Sycophancy in Large Language Models* (UK AISI, arXiv:2602.23971)
  - *SYCON-Bench* (third-person debiasing & multi-turn conformity, arXiv:2505.23840)
  - *ELEPHANT* (social sycophancy & face preservation, arXiv:2505.13995)
  - AgentTune two-branch conditional pushback & Gemini 4 Neon stubbornness evaluations
- **Banner image note**: `assets/haqi-banner.jpg` is sourced from an online community meme solely for open-source flavor. If you are the original artist and would like it credited differently or removed, please open an issue and we will act promptly.
- **License**: [MIT License](LICENSE)
