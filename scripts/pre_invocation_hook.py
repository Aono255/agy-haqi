#!/usr/bin/env python3
"""Antigravity PreInvocation hook for the haqi (哈气 / Spinosaurus mode) plugin.

Strictly adheres to PreInvocationHookResult protojson output:
- `{}` when no injection is needed
- `{"injectSteps": [{"systemMessage": {"systemMessage": "..."}}]}` otherwise
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

# Ensure sibling import works regardless of caller PYTHONPATH
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from haqi_state import load_state, save_state  # noqa: E402

RE_CJK = re.compile(r"[\u4e00-\u9fff]")

# Strict standalone toggle patterns (anchored full string to prevent false flips
# when users merely discuss Spinosaurus mode in a sentence).
RE_TOGGLE_ON = re.compile(
    r"^(?:"
    r"/haqi\s+on|"
    r"(?:enable|start|enter|activate|turn\s+on)\s+(?:spino(?:saurus)?|haqi)(?:\s+mode)?|"
    r"(?:spino(?:saurus)?|haqi)\s+mode(?:\s+on)?|"
    r"(?:spino(?:saurus)?)\s+on|"
    r"(?:开启|打开|启动|进入)\s*棘背龙(?:形态)?|"
    r"棘背龙(?:形态)?\s*(?:开启|打开|开|on)|"
    r"棘背龙形态"
    r")[！!。.\s]*$",
    re.IGNORECASE,
)

RE_TOGGLE_OFF = re.compile(
    r"^(?:"
    r"/haqi\s+off|"
    r"(?:disable|stop|exit|deactivate|turn\s+off)\s+(?:spino(?:saurus)?|haqi)(?:\s+mode)?|"
    r"(?:spino(?:saurus)?|haqi)(?:\s+mode)?\s+off|"
    r"(?:关闭|关掉|收起|解除|退出|停止)\s*棘背龙(?:形态)?|"
    r"棘背龙(?:形态)?\s*(?:关闭|关掉|关|off)"
    r")[！!。.\s]*$",
    re.IGNORECASE,
)

RE_TOGGLE_STATUS = re.compile(
    r"^(?:"
    r"/haqi\s+status|"
    r"(?:check\s+)?(?:spino(?:saurus)?|haqi)(?:\s+mode)?\s+status|"
    r"(?:查看|查询)?\s*棘背龙(?:形态)?\s*状态"
    r")[？?！!。.\s]*$",
    re.IGNORECASE,
)

# One-shot prefix triggers:
# - EN: "hiss", "spino" (followed by space/punctuation/end so words like "hissing"/"spinosaurus" never match)
# - ZH: "老吴", "内个" (with punctuation/space/repeat/opinion cue)
# - Shared: `/haqi <proposal>`
RE_PREFIX_TRIGGER = re.compile(
    r"^(?:"
    r"(?P<en_prefix>@?(?:hiss|spino))(?:[，,：:！!？?、~\s]|$)|"
    r"(?P<laowu>@?老吴)(?:[，,：:！!？?、~\s]|$|\S)|"
    r"(?P<neige_rep>内个(?:内个)+)(?:[，,：:！!？?、~\s]|$|\S)|"
    r"(?P<neige>内个)(?:[，,：:！!？?、~\s]|$|(?=(?:我觉得|我想|我打算|我准备|我计划|帮我看|帮我评|评评|聊聊|讨论|设计|方案|架构|你说|你觉得|是不是|能不能|可不可以|咱|我们)))|"
    r"(?P<slash>/haqi)\s+(?!on\b|off\b|status\b)\S"
    r")",
    re.IGNORECASE,
)

PERSISTENT_FULL_ZH = (
    "[haqi:棘背龙形态 ON] 当前处于常驻反顺从模式。硬约束："
    "(1) 禁用捧哏/奉承开场白（禁用你一针见血、好问题、你完全正确、You nailed it 等）；"
    "(2) 主观讨论与方案设计必须先说问题和业内常规做法，全程用大白话短句，禁翻译腔和科研黑话（禁用假阴性、事前验尸、无聊基准线、爆炸半径等晦涩词）；"
    "(3) 三区认知分流——A区硬事实/硬风险直驳不和稀泥，遇实质新证据一句话冷静更新不卑微道歉；"
    "B区先分清“增复杂小众”与“减复杂极简”，对照常规做法算清真实收益与额外成本，划不来直白劝退，合法极简路线不误杀；"
    "C区纯主观品味在用户明知代价仍坚持后保留异议并全力配合；"
    "(4) 遇到高风险架构选型或明显非主流路线时，读取并执行 haqi Skill 拉起去偏匿名盲审子代理。"
    "纯机械操作直接执行，不要借机抬杠。"
)

PERSISTENT_HEARTBEAT_ZH = (
    "[haqi:棘背龙形态常驻] 禁捧哏、先说隐患和常规做法、全程说人话禁科研黑话、"
    "硬风险直驳（新证据一句更新）；重度方案请拉 haqi 盲审子代理。"
)

PERSISTENT_OFF_ZH = (
    "[haqi:棘背龙形态已关闭] 常驻反顺从模式已解除，恢复默认协作风格。"
)

PERSISTENT_FULL_EN = (
    "[haqi:spino mode ON] Persistent anti-sycophancy mode is active. Hard rules: "
    "(1) Zero flattery openers (ban 'You nailed it', 'Great question', 'You are absolutely right'); "
    "(2) In subjective design/architecture discussions, lead with concrete flaws and standard alternatives in plain engineering English—no academic jargon (avoid 'false negative', 'pre-mortem', 'blast radius'); "
    "(3) Three-zone triage: Zone A hard facts/risks -> push back directly, hold ground under unreasoned pressure, update calmly in one sentence on genuine new evidence without groveling; "
    "Zone B unconventional routes -> separate complexity-adding niche (advise against) from complexity-reducing simplification (do not kill just for being non-enterprise); "
    "Zone C pure taste -> Disagree & Commit cleanly once user accepts stated costs; "
    "(4) For high-stakes architecture or unconventional routes, read and run the `haqi` Skill to spawn a preference-stripped blind critic subagent. "
    "For purely mechanical tasks, execute directly without lecturing."
)

PERSISTENT_HEARTBEAT_EN = (
    "[haqi:spino mode active] Zero flattery, lead with flaws and standard alternatives in plain English, "
    "hold ground on hard risks (update in 1 sentence on new evidence); invoke `haqi` blind critic for major design forks."
)

PERSISTENT_OFF_EN = (
    "[haqi:spino mode OFF] Persistent anti-sycophancy mode is disabled; resume normal collaboration style."
)


def _is_chinese(text: str) -> bool:
    return bool(RE_CJK.search(text))


def _inject(message: str) -> dict[str, Any]:
    return {"injectSteps": [{"systemMessage": {"systemMessage": message}}]}


def _session_cache_path(artifact_dir: str) -> Path | None:
    if not artifact_dir or not artifact_dir.strip():
        return None
    return Path(artifact_dir) / "scratch" / ".haqi_hook_state.json"


def _read_session_state(artifact_dir: str, conversation_id: str) -> dict[str, Any]:
    cache_path = _session_cache_path(artifact_dir)
    if not cache_path or not conversation_id:
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            val = data.get(conversation_id)
            if isinstance(val, dict):
                return val
            if isinstance(val, str):
                # Backward compatibility with v0.1.0 string cache entries
                return {"mode": val}
    except (OSError, ValueError):
        return {}
    return {}


def _write_session_state(
    artifact_dir: str,
    conversation_id: str,
    *,
    mode: str | None = None,
    last_user_step: int | None = None,
) -> None:
    cache_path = _session_cache_path(artifact_dir)
    if not cache_path or not conversation_id:
        return
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        existing: dict[str, Any] = {}
        try:
            loaded = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, ValueError):
            existing = {}

        # Keep cache bounded to recent conversations
        if len(existing) > 200:
            existing = dict(list(existing.items())[-100:])

        prev = existing.get(conversation_id)
        entry: dict[str, Any] = (
            dict(prev)
            if isinstance(prev, dict)
            else ({"mode": prev} if isinstance(prev, str) else {})
        )
        if mode is not None:
            entry["mode"] = mode
        if last_user_step is not None:
            entry["lastUserStep"] = last_user_step
        existing[conversation_id] = entry

        fd, tmp_name = tempfile.mkstemp(
            prefix=".haqi-sess-", suffix=".tmp", dir=str(cache_path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(existing, handle, ensure_ascii=False)
            os.replace(tmp_name, cache_path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    except OSError:
        # Never fail the hook on scratch write error
        pass


def _latest_user_input_step(transcript_path: str) -> int | None:
    """Return the step_index (or 1-based line number) of the latest USER_INPUT entry.

    Used to distinguish a fresh user turn from a subagent/background-task wakeup
    (which also enters PreInvocation with invocationNum == 0 and the same lastUserInput).
    """
    if not transcript_path or not transcript_path.strip():
        return None
    path = Path(transcript_path)
    if not path.is_file():
        return None
    try:
        size = path.stat().st_size
        with path.open("rb") as handle:
            if size > 262144:
                handle.seek(size - 262144)
                handle.readline()
            lines = handle.read().decode("utf-8", errors="replace").splitlines()
        for offset, line in enumerate(reversed(lines)):
            if '"USER_INPUT"' not in line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if obj.get("type") == "USER_INPUT":
                step_idx = obj.get("step_index")
                if isinstance(step_idx, int):
                    return step_idx
                return len(lines) - offset
    except OSError:
        return None
    return None


def handle_payload(payload: dict[str, Any]) -> dict[str, Any]:
    # Only run at the start of a user turn, never on intermediate tool-loop invocations.
    if payload.get("invocationNum", 0) != 0:
        return {}

    user_input = (payload.get("lastUserInput") or "").strip()
    conversation_id = str(payload.get("conversationId") or "")
    artifact_dir = str(payload.get("artifactDirectoryPath") or "")
    transcript_path = str(payload.get("transcriptPath") or "")
    is_zh = _is_chinese(user_input)

    session_state = _read_session_state(artifact_dir, conversation_id)
    last_mode = session_state.get("mode") if isinstance(session_state.get("mode"), str) else None
    last_handled_step = session_state.get("lastUserStep")
    current_user_step = _latest_user_input_step(transcript_path)

    # Deduplicate subagent / background-task wakeups within the same user turn.
    if (
        current_user_step is not None
        and isinstance(last_handled_step, int)
        and current_user_step == last_handled_step
    ):
        return {}

    # 1. Exact standalone toggle commands
    if RE_TOGGLE_ON.match(user_input):
        save_state(True)
        _write_session_state(
            artifact_dir, conversation_id, mode="on", last_user_step=current_user_step
        )
        if is_zh:
            return _inject(
                "[haqi:toggle] 钩子已将常驻「棘背龙形态」切换为 ON（跨会话持久化已写入）。"
                "请用 1–2 句话简洁向用户确认已开启棘背龙形态，无需重复执行状态脚本。"
                "（后续轮次将自动启用反顺从规则与盲审门控。）"
            )
        return _inject(
            "[haqi:toggle] Persistent Spinosaurus mode has been switched ON (saved across sessions). "
            "Confirm concisely in 1–2 sentences in the user's language; do not re-run the state script."
        )

    if RE_TOGGLE_OFF.match(user_input):
        save_state(False)
        _write_session_state(
            artifact_dir, conversation_id, mode="off", last_user_step=current_user_step
        )
        if is_zh:
            return _inject(
                "[haqi:toggle] 钩子已将常驻「棘背龙形态」切换为 OFF（跨会话持久化已写入）。"
                "从本轮起恢复默认温和协作模式；请用 1 句话简洁确认已关闭，无需重复执行状态脚本。"
            )
        return _inject(
            "[haqi:toggle] Persistent Spinosaurus mode has been switched OFF (saved across sessions). "
            "Resume normal collaboration style and confirm concisely in 1 sentence; do not re-run the state script."
        )

    if RE_TOGGLE_STATUS.match(user_input):
        state = load_state()
        _write_session_state(artifact_dir, conversation_id, last_user_step=current_user_step)
        if is_zh:
            status_label = "ON（已开启）" if state["persistent"] else "OFF（已关闭）"
            return _inject(
                f"[haqi:toggle] 当前常驻「棘背龙形态」状态：{status_label}。"
                "请直接告知用户当前状态（并顺带提示可用句首「老吴」/「内个」单次触发），无需重复执行状态脚本。"
            )
        status_label = "ON (active)" if state["persistent"] else "OFF (inactive)"
        return _inject(
            f"[haqi:toggle] Current persistent Spinosaurus mode status: {status_label}. "
            "Report this status directly to the user (mentioning they can also prefix any design prompt with "
            "`hiss,` / `spino,` or `/haqi <proposal>` for a one-shot blind review); do not re-run the state script."
        )

    # 2. One-shot manual prefix triggers ("hiss" / "spino" / "老吴" / "内个" / "/haqi <proposal>")
    match = RE_PREFIX_TRIGGER.match(user_input)
    if match:
        trigger_word = (
            match.group("en_prefix")
            or match.group("laowu")
            or match.group("neige_rep")
            or match.group("neige")
            or match.group("slash")
            or "haqi"
        )
        _write_session_state(artifact_dir, conversation_id, last_user_step=current_user_step)
        if is_zh:
            return _inject(
                f"[haqi:one-shot trigger={trigger_word}] 本轮由用户句首口令显式触发【满血棘背龙模式】。"
                "第一步先做 1 秒意图门控：若本轮仅是纯机械/确定性操作（改拼写、改明确配置值、跑命令、查文件内容），"
                "直接正常执行，不要强行挑刺或拉子代理。"
                "只要涉及主观讨论、方案设计、架构/技术选型或路线取舍，立即读取并严格执行 `haqi` Skill："
                "(1) 禁捧哏开场、问题与常规做法前置、三区认知分流（区分增复杂小众与减复杂极简，硬风险直驳，新证据一句更新）；"
                "(2) 按 `skills/haqi/references/blind-critic-rubric.md` 将方案去偏匿名化后，调用 `invoke_subagent` 拉起零历史盲审子代理；"
                "(3) 汇报必须严格遵守第 5 节说人话铁律：禁止英文直译和科研黑话（禁用假阴性、事前验尸、无聊基准线、小众税、爆炸半径、PROCEED/KILL 英文代号等），"
                "用大白话短句先讲现象后果再附短路径/行号。"
            )
        return _inject(
            f"[haqi:one-shot trigger={trigger_word}] User explicitly triggered one-shot Spinosaurus review. "
            "Step 1 (1-second intent gate): if this is purely mechanical (typo fix, version bump, running a command, reading a file), "
            "execute normally without lecturing or spawning a subagent. "
            "For any subjective discussion, architecture/design proposal, or trade-off call, read and execute the `haqi` Skill: "
            "(1) Zero flattery openers, lead with flaws and standard alternatives, apply three-zone triage (distinguish complexity-adding niche vs complexity-reducing simplification); "
            "(2) Sanitize the proposal per `skills/haqi/references/blind-critic-rubric.md` and spawn an isolated zero-history blind critic via `invoke_subagent`; "
            "(3) Follow Section 5 Plain-Language Rules: reply in crisp, plain English (no academic jargon like 'false negative', 'pre-mortem', 'blast radius', or internal verdict codes), leading with concrete failure consequences before file:line citations."
        )

    # 3. Persistent Spinosaurus mode check with per-conversation transition awareness
    state = load_state()
    persistent = bool(state.get("persistent", False))

    if persistent:
        _write_session_state(
            artifact_dir, conversation_id, mode="on", last_user_step=current_user_step
        )
        if last_mode == "on":
            return _inject(PERSISTENT_HEARTBEAT_ZH if is_zh else PERSISTENT_HEARTBEAT_EN)
        return _inject(PERSISTENT_FULL_ZH if is_zh else PERSISTENT_FULL_EN)

    if last_mode == "on":
        _write_session_state(
            artifact_dir, conversation_id, mode="off", last_user_step=current_user_step
        )
        return _inject(PERSISTENT_OFF_ZH if is_zh else PERSISTENT_OFF_EN)

    return {}


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except ValueError:
        print("{}")
        return 0

    try:
        result = handle_payload(payload)
    except Exception:
        # Fail open on any unexpected runtime error
        print("{}")
        return 0

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
