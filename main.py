"""卢恩符文占卜：本地解读版。

解读完全由本地知识库生成，不调用 AI。
按本次抽到的方向、阵位和问题给出象征含义、现实对照和行动建议。
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .buttons import (
    is_own_button,
    resolve_wake_prefix,
    send_with_buttons,
)
from . import rune_reading

PLUGIN_DIR = Path(__file__).parent
RUNES_FILE = PLUGIN_DIR / "runes.json"

POSITIONS_3 = ["过去", "现在", "未来"]
POSITIONS_5 = ["中心(现状)", "上方(挑战)", "下方(建议)", "左方(助力)", "右方(结果)"]
WORLDS_9 = [
    "阿斯加德(神之国/最终结果)",
    "华纳海姆(华纳神族/情感关系)",
    "亚尔夫海姆(光之精灵/精神指引)",
    "米德加尔特(人类世界/现状)",
    "约顿海姆(巨人国度/挑战)",
    "瓦特阿尔海姆(黑暗精灵/物质基础)",
    "尼福尔海姆(雾之国/潜意识)",
    "穆斯贝尔海姆(火之国/创造力)",
    "赫尔海姆(死之国/隐藏力量)",
]

# 默认按钮：换一种占卜方式，或查看符文表
DEFAULT_BUTTONS = [
    {
        "__template_key": "button",
        "id": "single",
        "label": "单符",
        "action": "command",
        "value": "卢恩占卜 单符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "three",
        "label": "三符",
        "action": "command",
        "value": "卢恩占卜 三符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "five",
        "label": "五符",
        "action": "command",
        "value": "卢恩占卜 五符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "nine",
        "label": "九符",
        "action": "command",
        "value": "卢恩占卜 九符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "table",
        "label": "符文表",
        "action": "command",
        "value": "卢恩占卜 符文表",
        "style": "default",
        "row": 1,
    },
    {
        "__template_key": "button",
        "id": "ask",
        "label": "帮我细解",
        "action": "input",
        "value": "帮我详细解读一下这次占卜",
        "style": "success",
        "row": 1,
    },
]


def load_runes() -> list[dict[str, Any]]:
    with open(RUNES_FILE, "r", encoding="utf-8") as handle:
        runes = json.load(handle).get("runes", [])
        # 空白石没有传统字形，不能用 Ingwaz 的异体代替。
        for rune in runes:
            if rune.get("english_name") == "Wyrd":
                rune["symbol"] = "□"
        return runes


@register(
    "runes_divination",
    "雨爲/yuweitk",
    "卢恩符文占卜插件（本地解读）",
    "1.2.0",
    "https://github.com/yuweitk/astrbot_plugin_runes",
)
class RunesDivinationPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None):
        super().__init__(context)
        # 框架在插件没有配置文件时只传 context，这里必须允许 config 为空。
        self.config = config if config is not None else {}
        self.runes = load_runes()
        logger.info(f"[卢恩占卜] 加载符文 {len(self.runes)} 枚")

    # ---------- 工具 ----------

    def _rune_block(
        self, rune: dict[str, Any], upright: bool, question: str = ""
    ) -> str:
        return rune_reading.single(rune, upright, question)

    def _spread_summary(
        self,
        runes: list[dict[str, Any]],
        status: list[bool],
        labels: list[str],
        question: str,
    ) -> str:
        return rune_reading.spread(runes, status, labels, question)

    def _draw(self, count: int) -> list[dict[str, Any]]:
        return random.sample(self.runes, min(count, len(self.runes)))

    # ---------- 指令 ----------

    @filter.command("卢恩占卜")
    async def runes_divination(
        self, event: AstrMessageEvent, method: str = "", question: str = ""
    ):
        """卢恩符文占卜。用法：/卢恩占卜 单符|三符|五符|九符|符文表 [问题]"""
        event.stop_event()
        method = (method or "").strip()

        if not method:
            yield event.plain_result(
                "请指定占卜方式：单符 / 三符 / 五符 / 九符 / 符文表\n"
                "示例：/卢恩占卜 单符 我近期运势如何"
            )
            return

        if method == "符文表":
            async for item in self.show_runes_table(event):
                yield item
            return

        if method not in {"单符", "三符", "五符", "九符"}:
            yield event.plain_result(
                "无效的占卜方式，请使用：单符/三符/五符/九符/符文表"
            )
            return

        raw = (getattr(event, "message_str", "") or "").strip().split(maxsplit=2)
        if len(raw) == 3 and raw[1] == method and raw[2].startswith(question or ""):
            question = raw[2]
        question = (question or "").strip()

        try:
            if method == "单符":
                rune = self._draw(1)[0]
                upright = random.random() < 0.5
                text = f"🔮 卢恩单符占卜\n\n{self._rune_block(rune, upright, question)}"
                sent = await send_with_buttons(
                    event,
                    text,
                    self.config.get("buttons"),
                    callback_prefix="runes",
                    fallback=DEFAULT_BUTTONS,
                    log=logger.warning,
                    wake_prefix=resolve_wake_prefix(self.context, event),
                )
                if not sent:
                    yield event.plain_result(text)
                return

            count_map = {"三符": 3, "五符": 5, "九符": 9}
            labels_map = {"三符": POSITIONS_3, "五符": POSITIONS_5, "九符": WORLDS_9}
            count = count_map[method]
            runes = self._draw(count)
            status = [random.random() < 0.5 for _ in range(count)]
            labels = labels_map[method]

            text = f"🔮 卢恩{method}占卜\n\n" + self._spread_summary(
                runes, status, labels, question
            )
            sent = await send_with_buttons(
                event,
                text,
                self.config.get("buttons"),
                callback_prefix="runes",
                fallback=DEFAULT_BUTTONS,
                log=logger.warning,
                wake_prefix=resolve_wake_prefix(self.context, event),
            )
            if not sent:
                yield event.plain_result(text)
        except Exception as exc:
            logger.error(f"[卢恩占卜] 失败：{exc}")
            yield event.plain_result(f"占卜失败：{exc}")

    async def show_runes_table(self, event: AstrMessageEvent):
        """按族群分组列出全部符文。"""
        groups: dict[str, list[dict[str, Any]]] = {}
        for rune in self.runes:
            groups.setdefault(rune.get("category", "其他"), []).append(rune)

        lines = ["📜 卢恩符文总表", ""]
        for category, items in groups.items():
            lines.append(f"【{category}】共 {len(items)} 枚")
            for rune in items:
                lines.append(
                    f"{rune.get('symbol', '')} {rune.get('name', '')}"
                    f"（{rune.get('english_name', '')}）"
                )
                lines.append(f"  正位：{rune.get('meaning', '')}")
                lines.append(f"  逆位：{rune.get('reversed_meaning', '')}")
            lines.append("")

        text = "\n".join(lines).strip()
        # 单条消息过长时分段发送，避免被平台截断。
        # 只在最后一段挂按钮，中间段不带，否则每段都重复一排按钮。
        limit = 1800
        chunks = [text[i : i + limit] for i in range(0, len(text), limit)] or [text]
        for index, chunk in enumerate(chunks):
            is_last = index == len(chunks) - 1
            if not is_last:
                yield event.plain_result(chunk)
                continue
            sent = await send_with_buttons(
                event,
                chunk,
                self.config.get("buttons"),
                callback_prefix="runes",
                fallback=DEFAULT_BUTTONS,
                log=logger.warning,
                wake_prefix=resolve_wake_prefix(self.context, event),
            )
            if not sent:
                yield event.plain_result(chunk)

    @filter.button_action()
    async def on_button(self, event: AstrMessageEvent):
        """处理本插件按钮的 callback 动作。"""
        interaction = event.get_button_interaction()
        if interaction is None:
            return
        if not is_own_button(interaction.action_id, "runes"):
            return
        event.stop_event()
        data = interaction.data or {}
        value = str(data.get("c") or "").strip()
        if not value:
            return
        try:
            parts = value.lstrip("/").split(maxsplit=1)
            cmd = parts[0] if parts else ""
            rest = parts[1] if len(parts) > 1 else ""
            if cmd == "卢恩占卜":
                sub = rest.split(maxsplit=1)
                method = sub[0] if sub else ""
                question = sub[1] if len(sub) > 1 else ""
                async for item in self.runes_divination(event, method, question):
                    yield item
            else:
                yield event.plain_result(f"未知动作：{value}")
        except Exception as exc:
            logger.error(f"[卢恩占卜] 按钮处理失败：{exc}")
            yield event.plain_result(f"执行失败：{exc}")

    async def terminate(self):
        logger.info("[卢恩占卜] 插件已卸载")
