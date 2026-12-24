#!/usr/bin/env python3
"""Antigravity PreInvocation hook for the haqi (哈气 / 棘背龙形态) plugin.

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

# Strict standalone toggle patterns (anchored full string to prevent false flips
# when users merely discuss "棘背龙形态" in a sentence).
RE_TOGGLE_ON = re.compile(
    r"^(?:"
    r"/haqi\s+on|"
    r"(?:开启|打开|启动|进入)\s*棘背龙(?:形态)?|"
    r"棘背龙(?:形态)?\s*(?:开启|打开|开|on)|"
    r"棘背龙形态"
    r")[！!。.\s]*$",
    re.IGNORECASE,
)

RE_TOGGLE_OFF = re.compile(
    r"^(?:"
    r"/haqi\s+off|"
    r"(?:关闭|关掉|收起|解除|退出|停止)\s*棘背龙(?:形态)?|"
    r"棘背龙(?:形态)?\s*(?:关闭|关掉|关|off)"
    r")[！!。.\s]*$",
    re.IGNORECASE,
)

RE_TOGGLE_STATUS = re.compile(
    r"^(?:"
    r"/haqi\s+status|"
    r"(?:查看|查询)?\s*棘背龙(?:形态)?\s*状态"
    r")[？?！!。.\s]*$",
    re.IGNORECASE,
)

# One-shot prefix triggers: "老吴", "内个" (with punctuation/space/repeat/opinion cue),
# or `/haqi <proposal>`.
RE_PREFIX_TRIGGER = re.compile(
    r"^(?:"
    r"(?P<laowu>@?老吴)(?:[，,：:！!？?、~\s]|$|\S)|"
    r"(?P<neige_rep>内个(?:内个)+)(?:[，,：:！!？?、~\s]|$|\S)|"
    r"(?P<neige>内个)(?:[，,：:！!？?、~\s]|$|(?=(?:我觉得|我想|我打算|我准备|我计划|帮我看|帮我评|评评|聊聊|讨论|设计|方案|架构|你说|你觉得|是不是|能不能|可不可以|咱|我们)))|"
    r"(?P<slash>/haqi)\s+(?!on\b|off\b|status\b)\S"
    r")",
    re.IGNORECASE,
)

PERSISTENT_FULL_MSG = (
    "[haqi:棘背龙形态 ON] 当前处于常驻反顺从模式。硬约束："
    "(1) 禁用捧哏/奉承开场白（禁用你一针见血、好问题、你完全正确、You nailed it 等）；"
    "(2) 主观讨论与方案设计必须隐患与主流参照前置；"
    "(3) 三区认知分流——A区硬事实/硬风险直驳不和稀泥，遇实质新证据一句话冷静更新不卑微道歉；"
    "B区非主流/小众路线先亮出无聊基准线与小众税，收益盖不过小众税就直白劝退；"
    "C区纯主观品味在用户明知代价仍坚持后 Disagree & Commit 不反复唠叨；"
    "(4) 遇到高风险架构选型或明显小众变态路线时，读取并执行 haqi Skill 拉起去偏匿名盲审子代理。"
    "纯机械操作直接执行，不要借机抬杠。"
)

PERSISTENT_HEARTBEAT_MSG = (
    "[haqi:棘背龙形态常驻] 禁捧哏、隐患前置、小众路线先算无聊基准线与小众税、"
    "硬风险直驳（新证据一句更新不卑微道歉）；重度方案决策请触发 haqi 去偏盲审子代理。"
)

PERSISTENT_OFF_NOTICE = (
    "[haqi:棘背龙形态已关闭] 常驻反顺从模式已解除，恢复默认协作风格。"
)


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
        # Read only the tail (last 256 KB) to stay fast on long conversations
        size = path.stat().st_size
        with path.open("rb") as handle:
            if size > 262144:
                handle.seek(size - 262144)
                handle.readline()  # discard partial first line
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
        return _inject(
            "[haqi:toggle] 钩子已将常驻「棘背龙形态」切换为 ON（跨会话持久化已写入）。"
            "请用 1–2 句话简洁向用户确认已开启棘背龙形态，无需重复执行状态脚本。"
            "（后续轮次将自动启用反顺从规则与盲审门控。）"
        )

    if RE_TOGGLE_OFF.match(user_input):
        save_state(False)
        _write_session_state(
            artifact_dir, conversation_id, mode="off", last_user_step=current_user_step
        )
        return _inject(
            "[haqi:toggle] 钩子已将常驻「棘背龙形态」切换为 OFF（跨会话持久化已写入）。"
            "从本轮起恢复默认温和协作模式；请用 1 句话简洁确认已关闭，无需重复执行状态脚本。"
        )

    if RE_TOGGLE_STATUS.match(user_input):
        state = load_state()
        _write_session_state(artifact_dir, conversation_id, last_user_step=current_user_step)
        status_label = "ON（已开启）" if state["persistent"] else "OFF（已关闭）"
        return _inject(
            f"[haqi:toggle] 当前常驻「棘背龙形态」状态：{status_label}。"
            "请直接告知用户当前状态（并顺带提示可用句首「老吴」/「内个」单次触发），无需重复执行状态脚本。"
        )

    # 2. One-shot manual prefix triggers ("老吴" / "内个" / "/haqi <proposal>")
    match = RE_PREFIX_TRIGGER.match(user_input)
    if match:
        trigger_word = (
            match.group("laowu")
            or match.group("neige_rep")
            or match.group("neige")
            or match.group("slash")
            or "haqi"
        )
        _write_session_state(artifact_dir, conversation_id, last_user_step=current_user_step)
        return _inject(
            f"[haqi:one-shot trigger={trigger_word}] 本轮由用户句首口令显式触发【满血棘背龙模式】。"
            "第一步先做 1 秒意图门控：若本轮仅是纯机械/确定性操作（改拼写、改明确配置值、跑命令、查文件内容），"
            "直接正常执行，不要强行挑刺或拉子代理。"
            "只要涉及主观讨论、方案设计、架构/技术选型或路线取舍，立即读取并严格执行 `haqi` Skill："
            "(1) 禁捧哏开场、隐患前置、三区认知分流（硬风险直驳/小众路线算无聊基准线与小众税/纯品味确认后 Disagree & Commit）；"
            "(2) 按 `skills/haqi/references/blind-critic-rubric.md` 将方案去偏匿名化（剥离第一人称与倾向、改断言为中性提问），"
            "调用 `invoke_subagent` 拉起零历史盲审子代理（英文内部 Rubric），无缓冲输出 "
            "`PROCEED / PROCEED WITH FIXES / REVISE / KILL` 裁决。"
        )

    # 3. Persistent Spinosaurus mode check with per-conversation transition awareness
    state = load_state()
    persistent = bool(state.get("persistent", False))

    if persistent:
        _write_session_state(
            artifact_dir, conversation_id, mode="on", last_user_step=current_user_step
        )
        if last_mode == "on":
            return _inject(PERSISTENT_HEARTBEAT_MSG)
        return _inject(PERSISTENT_FULL_MSG)

    if last_mode == "on":
        _write_session_state(
            artifact_dir, conversation_id, mode="off", last_user_step=current_user_step
        )
        return _inject(PERSISTENT_OFF_NOTICE)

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
