"""现代卢恩象征解读。方向沿用插件的抽签规则，不按正逆票数判断吉凶。"""

import json
from pathlib import Path
from .runes_deep import RUNES_DEEP

BOOK = json.loads(
    Path(__file__).with_name("rune_context.json").read_text(encoding="utf-8")
)
TOPICS = {
    "学业": "学习 学业 考试 成绩 复习 上岸 升学 考研 考公 论文",
    "事业": "事业 工作 面试 跳槽 求职 项目 合作 职场 同事 升职 职业 入职 offer",
    "感情": "感情 情感 爱情 桃花 恋爱 喜欢 复合 对象 对方 关系 婚 前任 暧昧 分手 脱单 表白 他对我 她对我",
    "收支": "钱 收入 财运 财富 存款 消费 理财 工资 投资",
}
LENSES = {
    3: ("回看曾经的经历", "眼下值得观察", "若条件不变，后续留意"),
    5: (
        "当前的核心线索",
        "最需要处理的难点",
        "制定对策时要考虑",
        "可借用或需补足的条件",
        "行动后再看这种趋势是否出现",
    ),
    9: (
        "综合走向，仍取决于后续选择",
        "相处中值得留意",
        "帮助你厘清取舍的视角",
        "回到眼前能确认的事实",
        "需要应对的难题",
        "盘点手上的条件",
        "可能未说出口的顾虑或需要",
        "打开新思路时要留意",
        "尚未注意到的能力或缺口",
    ),
}


def focus(question: str) -> str:
    return next(
        (
            t
            for t, words in TOPICS.items()
            if any(w in question.lower() for w in words.split())
        ),
        "",
    )


def description(rune: dict, upright: bool) -> tuple[str, str, str, str]:
    k = rune["english_name"]
    theme, core, step = BOOK[k]["up" if upright else "down"]
    state = "正位" if upright else "逆位"
    return f"{rune['symbol']} {rune['name']}（{k} · {state}）", theme, core, step


def header(question: str) -> str:
    clean = " ".join(question.split())
    return "所问：" + clean[:120] + ("…" if len(clean) > 120 else "") if clean else ""


def single(rune: dict, upright: bool, question: str = "") -> str:
    title, theme, core, step = description(rune, upright)
    k = rune["english_name"]
    queries = BOOK[k]["questions"]
    topic = focus(question)
    parts = [
        title,
        header(question),
        f"意象：{RUNES_DEEP[k]['symbol']} · {rune['category']}",
        BOOK[k]["background"],
        f"【{theme}】\n{core}。",
    ]
    sign = BOOK[k]["up_sign" if upright else "down_sign"]
    parts.append(f"【可观察的迹象】\n{sign}。")
    if topic:
        parts.append(f"【结合{topic}看】\n{queries[topic]}？")
    else:
        parts.append(
            "【对照你的处境】\n"
            + "\n".join(f"· {t}：{q}？" for t, q in queries.items())
        )
    parts.append(f"【下一步】\n{step}。")
    return "\n\n".join(filter(None, parts))


def spread(
    runes: list[dict], status: list[bool], labels: list[str], question: str
) -> str:
    n = len(runes)
    topic = focus(question)
    rows = [description(r, s) for r, s in zip(runes, status, strict=True)]
    # 位置顺序来自 main.py；九界的结果在首位，现状在第四位。
    now, result, action = {3: (1, 2, 1), 5: (0, 4, 2), 9: (3, 0, 7)}[n]
    parts = [header(question)]
    for i, (label, lens, row) in enumerate(zip(labels, LENSES[n], rows, strict=True)):
        title, theme, core, step = row
        block = f"【{label}】{title}\n{lens}：{theme}。{core}。"
        if i == action:
            block += f"\n可以这样做：{step}。"
        elif (n, i) in {(5, 3), (9, 5)}:
            block += f"\n具体准备：{step}。"
        parts.append(block)
    themes = [r[1] for r in rows]
    if n == 3:
        link = f"先分清「{themes[0]}」有哪些影响还在，再处理眼下的「{themes[1]}」。随后观察是否出现「{themes[2]}」的迹象。"
    elif n == 5:
        link = f"面对「{themes[1]}」这道难题，先检查助力位的「{themes[3]}」，再尝试建议位的做法。用「{themes[4]}」作为事后观察的线索。"
    else:
        link = f"把现状「{themes[3]}」和内心的「{themes[6]}」分开看。遇到「{themes[4]}」时，先盘点物质条件，再尝试创造力位的办法，最后对照首位的「{themes[0]}」。"
    parts.append("【合起来看】\n" + link)
    if topic:

        def ask(idx: int) -> str:
            return BOOK[runes[idx]["english_name"]]["questions"][topic] + "？"

        parts.append(
            f"【{topic}·核对两件事】\n眼下：{ask(now)}\n后续复盘：{ask(result)}"
        )
    return "\n\n".join(filter(None, parts))
