#!/usr/bin/env python3
"""Automated tests for the haqi Antigravity plugin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
STATE_SCRIPT = PLUGIN_ROOT / "scripts" / "haqi_state.py"
HOOK_SCRIPT = PLUGIN_ROOT / "scripts" / "pre_invocation_hook.py"


class HaqiPluginTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.state_file = Path(self.tmp_dir.name) / "haqi-state.json"
        self.artifact_dir = Path(self.tmp_dir.name) / "artifacts"
        self.env = {**os.environ, "HAQI_STATE_FILE": str(self.state_file)}

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def run_state_cli(self, action: str) -> dict:
        proc = subprocess.run(
            [sys.executable, str(STATE_SCRIPT), action],
            cwd=str(PLUGIN_ROOT),
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def run_hook(self, payload: dict | str) -> dict:
        raw_input = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        proc = subprocess.run(
            [sys.executable, str(HOOK_SCRIPT)],
            input=raw_input,
            cwd=str(PLUGIN_ROOT),
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        output = json.loads(proc.stdout)
        self._assert_valid_protojson(output)
        return output

    def _assert_valid_protojson(self, output: dict) -> None:
        self.assertIsInstance(output, dict)
        allowed_top = {"injectSteps", "terminationBehavior"}
        self.assertTrue(
            set(output.keys()).issubset(allowed_top),
            f"Unexpected top-level keys in hook output: {output.keys()}",
        )
        if "injectSteps" in output:
            self.assertIsInstance(output["injectSteps"], list)
            for step in output["injectSteps"]:
                self.assertIn("systemMessage", step)
                self.assertIsInstance(step["systemMessage"], dict)
                self.assertIsInstance(step["systemMessage"].get("systemMessage"), str)

    def _msg(self, output: dict) -> str:
        steps = output.get("injectSteps") or []
        if not steps:
            return ""
        return steps[0]["systemMessage"]["systemMessage"]

    def test_plugin_manifests_and_files_exist(self) -> None:
        plugin_json = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin_json["name"], "haqi")

        hooks_json = json.loads((PLUGIN_ROOT / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("haqi-guard", hooks_json)
        pre_hooks = hooks_json["haqi-guard"]["PreInvocation"]
        self.assertIsInstance(pre_hooks, list)
        self.assertEqual(pre_hooks[0]["type"], "command")

        self.assertTrue((PLUGIN_ROOT / "rules" / "AGENTS.md").is_file())
        self.assertTrue((PLUGIN_ROOT / "skills" / "haqi" / "SKILL.md").is_file())
        self.assertTrue(
            (PLUGIN_ROOT / "skills" / "haqi" / "references" / "blind-critic-rubric.md").is_file()
        )

    def test_state_cli_lifecycle_and_corrupt_recovery(self) -> None:
        self.assertFalse(self.run_state_cli("status")["persistent"])
        self.assertTrue(self.run_state_cli("on")["persistent"])
        self.assertEqual(self.run_state_cli("status")["mode"], "spinosaurus")
        self.assertFalse(self.run_state_cli("off")["persistent"])
        self.assertEqual(self.run_state_cli("status")["mode"], "normal")

        # Corrupted file fails safe to OFF
        self.state_file.write_text("{not-valid-json", encoding="utf-8")
        self.assertFalse(self.run_state_cli("status")["persistent"])

    def test_invocation_num_gt_zero_is_always_noop(self) -> None:
        self.run_state_cli("on")
        out = self.run_hook(
            {
                "invocationNum": 1,
                "lastUserInput": "老吴，评评这个架构",
                "conversationId": "conv-1",
                "artifactDirectoryPath": str(self.artifact_dir),
            }
        )
        self.assertEqual(out, {})

    def test_standalone_toggles_mutate_state_and_discussions_do_not(self) -> None:
        for phrase in ["开启棘背龙形态", "棘背龙形态 打开", "棘背龙形态", "/haqi on", "打开棘背龙！"]:
            self.run_state_cli("off")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": phrase})
            self.assertIn("[haqi:toggle]", self._msg(out), f"Failed ON toggle: {phrase}")
            self.assertTrue(self.run_state_cli("status")["persistent"], f"State not ON: {phrase}")

        for phrase in ["关闭棘背龙形态", "收起棘背龙", "棘背龙形态 off", "/haqi off", "退出棘背龙。"]:
            self.run_state_cli("on")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": phrase})
            self.assertIn("[haqi:toggle]", self._msg(out), f"Failed OFF toggle: {phrase}")
            self.assertFalse(self.run_state_cli("status")["persistent"], f"State not OFF: {phrase}")

        # Status check does not mutate
        out = self.run_hook({"invocationNum": 0, "lastUserInput": "棘背龙状态"})
        self.assertIn("OFF", self._msg(out))
        self.assertFalse(self.run_state_cli("status")["persistent"])

        # Sentences merely mentioning the toggle MUST NOT flip state
        for non_toggle in [
            "棘背龙形态是什么梗？",
            "不要开启棘背龙形态",
            "测试 /haqi on 功能",
            "开启棘背龙形态，顺便帮我看看这个微服务架构",
        ]:
            self.run_state_cli("off")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": non_toggle})
            self.assertEqual(out, {}, f"Unexpected toggle on: {non_toggle}")
            self.assertFalse(self.run_state_cli("status")["persistent"])

    def test_prefix_triggers_and_false_positive_guards(self) -> None:
        positive_cases = [
            "老吴，我觉得可以用本地文件替代 Redis 做分布式锁",
            "老吴 帮我评评这个架构",
            "老吴帮我看看这个设计",
            "内个，我觉得自研 ORM 比 SQLAlchemy 更干净",
            "内个 聊聊这个微服务拆分",
            "内个内个，评评这个方案",
            "内个我觉得应该手写消息队列",
            "/haqi 评估一下这个事件总线设计",
        ]
        for text in positive_cases:
            out = self.run_hook({"invocationNum": 0, "lastUserInput": text})
            msg = self._msg(out)
            self.assertIn("[haqi:one-shot", msg, f"Missed prefix trigger: {text}")
            self.assertIn("invoke_subagent", msg)
            self.assertFalse(self.run_state_cli("status")["persistent"])

        negative_cases = [
            "内个配置文件的第 3 行报错了",
            "内个按钮颜色有点淡",
            "我昨天和老吴讨论过这个需求",
            "帮我修一下登录接口的 500 错误",
        ]
        for text in negative_cases:
            out = self.run_hook({"invocationNum": 0, "lastUserInput": text})
            self.assertEqual(out, {}, f"False positive on: {text}")

    def test_persistent_mode_heartbeat_and_clean_exit(self) -> None:
        self.run_state_cli("on")
        base = {
            "invocationNum": 0,
            "lastUserInput": "我觉得这个架构可以用单机 SQLite 扛高并发",
            "conversationId": "conv-persist",
            "artifactDirectoryPath": str(self.artifact_dir),
        }

        # First turn while ON -> full calibrated rules
        out1 = self.run_hook(base)
        self.assertIn("[haqi:棘背龙形态 ON]", self._msg(out1))

        # Second turn while ON -> compact anti-drift heartbeat
        out2 = self.run_hook(base)
        self.assertIn("[haqi:棘背龙形态常驻]", self._msg(out2))
        self.assertLess(len(self._msg(out2)), len(self._msg(out1)))

        # External turn-off -> single clean exit notice, then zero injection
        self.run_state_cli("off")
        out3 = self.run_hook(base)
        self.assertIn("[haqi:棘背龙形态已关闭]", self._msg(out3))

        out4 = self.run_hook(base)
        self.assertEqual(out4, {})

    def test_subagent_wakeup_does_not_reinject_same_user_turn(self) -> None:
        transcript = Path(self.tmp_dir.name) / "transcript.jsonl"
        transcript.write_text(
            json.dumps({"step_index": 0, "type": "USER_INPUT", "content": "老吴，评评这个方案"}) + "\n",
            encoding="utf-8",
        )
        base = {
            "invocationNum": 0,
            "lastUserInput": "老吴，评评这个方案",
            "conversationId": "conv-subagent",
            "artifactDirectoryPath": str(self.artifact_dir),
            "transcriptPath": str(transcript),
        }

        # Initial user turn -> injects once
        out1 = self.run_hook(base)
        self.assertIn("[haqi:one-shot", self._msg(out1))

        # Subagent wakeup appends SYSTEM_MESSAGE, NOT USER_INPUT -> must NOT re-inject
        with transcript.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"step_index": 5, "type": "SYSTEM_MESSAGE", "content": "[Message] critic done"}) + "\n")
        out2 = self.run_hook(base)
        self.assertEqual(out2, {})

        # New user turn with new USER_INPUT step_index -> injects again cleanly
        with transcript.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"step_index": 8, "type": "USER_INPUT", "content": "老吴，再看一个新方案"}) + "\n")
        out3 = self.run_hook({**base, "lastUserInput": "老吴，再看一个新方案"})
        self.assertIn("[haqi:one-shot", self._msg(out3))

    def test_english_toggles_prefixes_and_language_routing(self) -> None:
        # English standalone toggles
        for phrase in ["spino mode on", "Spinosaurus mode on", "enable spino mode", "turn on haqi mode", "spino mode"]:
            self.run_state_cli("off")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": phrase})
            msg = self._msg(out)
            self.assertIn("[haqi:toggle]", msg, f"Failed EN ON toggle: {phrase}")
            self.assertIn("switched ON", msg)
            self.assertTrue(self.run_state_cli("status")["persistent"])

        for phrase in ["spino mode off", "disable spino mode", "turn off spinosaurus mode", "haqi off"]:
            self.run_state_cli("on")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": phrase})
            msg = self._msg(out)
            self.assertIn("[haqi:toggle]", msg, f"Failed EN OFF toggle: {phrase}")
            self.assertIn("switched OFF", msg)
            self.assertFalse(self.run_state_cli("status")["persistent"])

        out = self.run_hook({"invocationNum": 0, "lastUserInput": "spino status"})
        self.assertIn("OFF (inactive)", self._msg(out))

        # English non-toggle discussions must not flip state
        for non_toggle in [
            "Don't enable spino mode right now",
            "How does spino mode work?",
            "turn on spino mode and review this Postgres migration",
        ]:
            self.run_state_cli("off")
            out = self.run_hook({"invocationNum": 0, "lastUserInput": non_toggle})
            self.assertEqual(out, {}, f"Unexpected EN toggle on: {non_toggle}")
            self.assertFalse(self.run_state_cli("status")["persistent"])

        # English one-shot prefix triggers + false-positive guards
        for text in [
            "hiss, should we replace Redis with SQLite files?",
            "Hiss: review our microservices split",
            "spino, is DynamoDB single-table right for 10GB data?",
            "/haqi evaluate this auth design",
        ]:
            out = self.run_hook({"invocationNum": 0, "lastUserInput": text})
            msg = self._msg(out)
            self.assertIn("[haqi:one-shot", msg, f"Missed EN prefix: {text}")
            self.assertIn("plain English", msg)

        for neg in [
            "hissing noise in the WebRTC audio pipeline",
            "spinosaurus fossil dataset parser",
            "Fix the typo in README.md",
        ]:
            out = self.run_hook({"invocationNum": 0, "lastUserInput": neg})
            self.assertEqual(out, {}, f"False positive on EN text: {neg}")

        # English persistent mode lifecycle uses English notices
        self.run_state_cli("on")
        base_en = {
            "invocationNum": 0,
            "lastUserInput": "Should we use multi-master Postgres across US and EU?",
            "conversationId": "conv-en-persist",
            "artifactDirectoryPath": str(self.artifact_dir),
        }
        self.assertIn("[haqi:spino mode ON]", self._msg(self.run_hook(base_en)))
        self.assertIn("[haqi:spino mode active]", self._msg(self.run_hook(base_en)))
        self.run_state_cli("off")
        self.assertIn("[haqi:spino mode OFF]", self._msg(self.run_hook(base_en)))
        self.assertEqual(self.run_hook(base_en), {})

    def test_malformed_stdin_fails_open_and_is_fast(self) -> None:
        t0 = time.monotonic()
        out = self.run_hook("{broken-json")
        elapsed_ms = (time.monotonic() - t0) * 1000
        self.assertEqual(out, {})
        self.assertLess(elapsed_ms, 1000)


if __name__ == "__main__":
    unittest.main()
