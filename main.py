"""卢恩符文占卜：本地解读版。

解读完全由本地知识库生成，不调用 AI。
每枚符文包含：神话背景、象征物、正逆位深意、分场景启示、可操作建议。
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .buttons import build_keyboard, is_own_button, send_with_buttons
from .runes_deep import RUNES_DEEP

PLUGIN_DIR = Path(__file__).parent
RUNES_FILE = PLUGIN_DIR / "runes.json"

# 北欧神话中的符文族群，用于给出领域说明。
CATEGORY_HINT = {
    "弗蕾雅族": "弗蕾雅族是二十四符文的第一组，"
                "与丰饶、财富、情感和日常生计相关，"
                "它们多指向你生活中具体可感的部分。",
    "海姆达尔族": "海姆达尔族是第二组，"
                  "与秩序、防护和外界变化相关，"
                  "它们常在你需要应对环境或守护自身时出现。",
    "提尔族": "提尔族是第三组，"
              "与意志、抉择和公正相关，"
              "它们往往指向需要你做出判断或承担责任的时刻。",
    "特殊": "空白符文不属于传统二十四符文，"
            "它代表命运本身——那张由三位女神共同纺织、尚未织完的网。",
}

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
        "value": "/卢恩占卜 单符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "three",
        "label": "三符",
        "action": "command",
        "value": "/卢恩占卜 三符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "five",
        "label": "五符",
        "action": "command",
        "value": "/卢恩占卜 五符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "nine",
        "label": "九符",
        "action": "command",
        "value": "/卢恩占卜 九符",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "table",
        "label": "符文表",
        "action": "command",
        "value": "/卢恩占卜 符文表",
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
        return json.load(handle).get("runes", [])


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

    def _deep(self, rune: dict[str, Any]) -> dict[str, Any]:
        """取符文的深度资料；没有就返回空字典。"""
        return RUNES_DEEP.get(rune.get("english_name", ""), {})

    def _rune_block(self, rune: dict[str, Any], upright: bool) -> str:
        """单个符文的完整解读，尽可能铺满信息。"""
        name = rune.get("name", "")
        symbol = rune.get("symbol", "")
        english = rune.get("english_name", "")
        category = rune.get("category", "")
        meaning = rune.get("meaning", "")
        reversed_meaning = rune.get("reversed_meaning", "")
        keywords = rune.get("keywords") or []
        deep = self._deep(rune)

        lines: list[str] = []

        # 1. 标题
        lines.append(f"{symbol} {name}（{english}）")
        lines.append(f"状态：{'正位' if upright else '逆位'}\u3000符文族：{category}")
        lines.append("")

        # 2. 神话背景
        myth = deep.get("myth", "")
        if myth:
            lines.append("【神话背景】")
            lines.append(myth)
            lines.append("")

        # 3. 象征与核心含义
        lines.append("【核心含义】")
        symbol_desc = deep.get("symbol", "")
        if symbol_desc:
            lines.append(f"象征物：{symbol_desc}")
        hint = CATEGORY_HINT.get(category, "")
        if hint:
            lines.append(hint)
        deep_text = deep.get("up_deep" if upright else "down_deep", "")
        if deep_text:
            lines.append(deep_text)
        else:
            lines.append(f"字面含义：{meaning if upright else reversed_meaning}")
        lines.append("")

        # 4. 分场景启示
        scenes = deep.get("scenes") or {}
        if scenes:
            lines.append("【分场景启示】")
            for scene, text in scenes.items():
                lines.append(f"· {scene}：{text}")
            lines.append("")

        # 5. 关键词对照（正逆都列，方便理解变化方向）
        lines.append("【关键词】")
        lines.append(f"正位：{meaning}")
        lines.append(f"逆位：{reversed_meaning}")
        if keywords:
            lines.append(f"延伸：{'、'.join(keywords)}")
        lines.append("")

        # 6. 建议
        advice = deep.get("advice_up" if upright else "advice_down", "")
        if not advice:
            advice = (
                "顺着这股势头往前推进一步。"
                if upright
                else "先停下来辨认阻力来自哪里，放慢比硬推更有效。"
            )
        lines.append("【建议】")
        lines.append(advice)

        return "\n".join(lines)

    def _brief(self, rune: dict[str, Any], upright: bool) -> str:
        """牌阵用的精简条目：位置 + 符文 + 深意一句话。"""
        deep = self._deep(rune)
        meaning = rune.get("meaning" if upright else "reversed_meaning", "")
        core = deep.get("up_deep" if upright else "down_deep", "")
        # 取深意里第一句，作为这个位置的注解
        first = core.split("。")[0] + "。" if core else ""
        return (
            f"{rune.get('symbol', '')} {rune.get('name', '')}"
            f"（{'正位' if upright else '逆位'}）\n"
            f"\u3000\u3000{meaning}\n"
            f"\u3000\u3000{first}"
        )

    def _spread_summary(
        self,
        runes: list[dict[str, Any]],
        status: list[bool],
        labels: list[str],
        question: str,
    ) -> str:
        """多符组合的整体解读。"""
        parts: list[str] = []
        if question:
            parts.append(f"所问：{question}")
            parts.append("")

        parts.append("【各位置解读】")
        for index, rune in enumerate(runes):
            label = labels[index] if index < len(labels) else f"第{index + 1}位"
            parts.append(f"{label}：{self._brief(rune, status[index])}")
            parts.append("")

        # 能量分布
        upright_count = sum(1 for s in status if s)
        reversed_count = len(status) - upright_count
        parts.append("【整体倾向】")
        if upright_count > reversed_count:
            parts.append(
                f"共 {len(status)} 枚符文，正位 {upright_count} 枚、逆位 {reversed_count} 枚。"
                "整体能量偏向顺畅，当前条件对你有利，适合主动推进。"
            )
        elif upright_count < reversed_count:
            parts.append(
                f"共 {len(status)} 枚符文，正位 {upright_count} 枚、逆位 {reversed_count} 枚。"
                "整体能量偏向受阻，与其硬闯不如先调整，等条件松动再动。"
            )
        else:
            parts.append(
                f"共 {len(status)} 枚符文，正位与逆位各 {upright_count} 枚。"
                "能量处于拉扯状态，事情走向取决于你接下来的选择。"
            )
        parts.append("")

        # 符文族构成
        groups: dict[str, int] = {}
        for rune in runes:
            key = rune.get("category", "其他")
            groups[key] = groups.get(key, 0) + 1
        parts.append("【符文构成】")
        parts.append(
            "、".join(f"{k} {v} 枚" for k, v in groups.items())
            + "。不同族群的符文同时出现，说明这件事牵涉的层面不止一个。"
        )
        parts.append("")

        # 首尾呼应
        first, last = runes[0], runes[-1]
        parts.append("【路径提示】")
        parts.append(
            f"从「{first.get('name', '')}」到「{last.get('name', '')}」，"
            f"这条路径的关键在于把最初的动机坚持到最后，中途的反复是正常的。"
        )
        parts.append("")

        # 汇总建议
        advices = []
        for rune, upright in zip(runes, status):
            deep = self._deep(rune)
            item = deep.get("advice_up" if upright else "advice_down", "")
            if item:
                advices.append(f"· {rune.get('name', '')}：{item}")
        if advices:
            parts.append("【行动建议】")
            parts.extend(advices[:5])  # 最多列 5 条，避免过长

        return "\n".join(parts)

    def _draw(self, count: int) -> list[dict[str, Any]]:
        return random.sample(self.runes, min(count, len(self.runes)))

    # ---------- 指令 ----------

    @filter.command("卢恩占卜")
    async def runes_divination(self, event: AstrMessageEvent, method: str = "", question: str = ""):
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
            yield event.plain_result("无效的占卜方式，请使用：单符/三符/五符/九符/符文表")
            return

        question = (question or "").strip() or "我想知道关于未来的指引"

        try:
            if method == "单符":
                rune = self._draw(1)[0]
                upright = random.random() < 0.5
                text = (
                    f"🔮 卢恩单符占卜\n所问：{question}\n\n"
                    f"{self._rune_block(rune, upright)}"
                )
                sent = await send_with_buttons(
                    event,
                    text,
                    self.config.get("buttons"),
                    callback_prefix="runes",
                    fallback=DEFAULT_BUTTONS,
                    log=logger.warning,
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

            text = (
                f"🔮 卢恩{method}占卜\n\n"
                + self._spread_summary(runes, status, labels, question)
            )
            sent = await send_with_buttons(
                event,
                text,
                self.config.get("buttons"),
                callback_prefix="runes",
                fallback=DEFAULT_BUTTONS,
                log=logger.warning,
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
        chunks = [text[i:i + limit] for i in range(0, len(text), limit)] or [text]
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
