"""通用 QQ 内联键盘构建模块。

供占卜类插件共用，支持多种按钮动作类型，配置来自 template_list。

支持的 action 类型：
  command   点击后直接发送指令（QQ 原生 type 2，enter=True）
  input     点击后填入输入框，由用户确认发送（QQ 原生 type 2，enter=False）
  link      打开链接（QQ 原生 type 0，仅 https）
  callback  插件内回调，点击后由插件处理（QQ 原生 type 1）
"""
from __future__ import annotations

import random
from typing import Any

from astrbot.api import logger

try:
    from astrbot.core.platform.button_interaction import encode_button_callback
except Exception:  # 老版本没有这个模块时降级
    encode_button_callback = None  # type: ignore

# action 类型
ACTION_COMMAND = "command"
ACTION_INPUT = "input"
ACTION_LINK = "link"
ACTION_CALLBACK = "callback"
ACTION_TYPES = {ACTION_COMMAND, ACTION_INPUT, ACTION_LINK, ACTION_CALLBACK}

# 样式映射到 QQ 原生 style 值。
# QQ 只有 4 档：0=灰色描边 1=蓝色描边 3=白底红字 4=蓝底白字。
# 语义对齐按钮插件的做法：primary→蓝底、success→蓝线框、default→灰框、danger→红字。
STYLE_MAP = {"default": 0, "primary": 4, "success": 1, "danger": 3}
STYLE_VALUES = {0, 1, 3, 4}

# 权限：QQ 原生支持 0=指定用户 1=管理员 2=所有人 3=指定角色
PERMISSION_MAP = {
    "all": 2,
    "admin": 1,
}

MAX_ROWS = 5
MAX_PER_ROW = 5


def group_buttons(raw: Any) -> list[list[dict[str, Any]]]:
    """把扁平按钮列表按 row 字段分组成二维数组。

    兼容两种写法：
      - template_list 扁平结构（推荐，每项带 row 字段）
      - 旧版嵌套数组 [[{...}], [{...}]]
    """
    if not isinstance(raw, list) or not raw:
        return []

    # 旧格式：二维数组，直接当行
    if isinstance(raw[0], list):
        return [list(row) for row in raw if row]

    grouped: dict[int, list[dict[str, Any]]] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            row_no = int(item.get("row", 0))
        except (TypeError, ValueError):
            row_no = 0
        grouped.setdefault(max(0, row_no), []).append(item)

    return [grouped[key] for key in sorted(grouped)]


def resolve_wake_prefix(context: Any, event: Any = None) -> str:
    """读取当前会话生效的 AstrBot 唤醒前缀（wake_prefix）。

    按钮里的 command / input 文本原本按 "/" 写死，但 AstrBot 的唤醒前缀
    可以在配置里改成 "#"、"*" 等，所以发送前要按当前配置动态替换。
    """
    conf: Any = None
    if context is not None:
        try:
            umo = getattr(event, "unified_msg_origin", None) if event is not None else None
            conf = context.get_config(umo=umo) if umo else context.get_config()
        except Exception:
            try:
                conf = context.get_config()
            except Exception:
                conf = None
    prefixes = conf.get("wake_prefix") if isinstance(conf, dict) else None
    if isinstance(prefixes, str):
        prefixes = [prefixes]
    if isinstance(prefixes, (list, tuple)) and prefixes:
        # 配置了空前缀表示任意消息都可唤醒，此时不需要前缀。
        if any(p == "" for p in prefixes):
            return ""
        for item in prefixes:
            if item:
                return str(item)
    if event is not None:
        try:
            consumed = event.get_extra("_consumed_wake_prefix")
            if isinstance(consumed, str):
                return consumed
        except Exception:
            pass
    return "/"


_PREFIX_CHARS = "/／#＃*＊!！"


def normalize_action_value(value: str, wake_prefix: str | None = None) -> str:
    """按钮只发送纯文本指令，不携带任何唤醒前缀。

    兼容旧配置：去掉 {wake_prefix} 占位符以及开头写死的 /、#、* 等前缀。
    """
    if not value:
        return value
    if value.startswith("{wake_prefix}"):
        value = value[len("{wake_prefix}"):]
    return value.lstrip(_PREFIX_CHARS)


def _build_action(
    item: dict[str, Any],
    button_id: str,
    callback_prefix: str,
    wake_prefix: str | None = None,
) -> dict[str, Any] | None:
    """构造 action 对象，字段顺序与 AstrBot 框架保持一致。"""
    # 兼容旧配置：老版本用 command 字段、没有 action 字段
    action = str(item.get("action") or "").strip().lower()
    value = str(item.get("value") or "").strip()
    if not value:
        value = str(item.get("command") or "").strip()
    if not action:
        action = ACTION_COMMAND

    if action not in ACTION_TYPES:
        logger.warning(f"[按钮] 未知动作类型 {action}，回退为 command")
        action = ACTION_COMMAND

    if action in (ACTION_COMMAND, ACTION_INPUT):
        value = normalize_action_value(value, wake_prefix)

    if action == ACTION_LINK:
        if not value.startswith("https://"):
            logger.warning(f"[按钮] 链接必须是 https：{value}")
            return None
        return {
            "type": 0,
            "data": value,
            "permission": {"type": 2},
            "unsupport_tips": "当前 QQ 版本暂不支持此按钮",
        }

    if action == ACTION_COMMAND:
        if not value:
            return None
        # 字段顺序照抄按钮插件
        return {
            "type": 2,
            "data": value,
            "enter": True,
            "permission": {"type": 2},
            "unsupport_tips": "当前 QQ 版本暂不支持此按钮",
        }

    if action == ACTION_INPUT:
        if not value:
            return None
        return {
            "type": 2,
            "data": value,
            "enter": False,
            "permission": {"type": 2},
            "unsupport_tips": "当前 QQ 版本暂不支持此按钮",
        }

    # callback：插件内处理，格式与框架 _parse_keyboard 完全一致
    if not value:
        return None
    if encode_button_callback is None:
        logger.warning("[按钮] 当前 AstrBot 不支持按钮回调，跳过")
        return None
    token = encode_button_callback(button_id, {"c": value})
    return {
        "type": 1,
        "permission": {"type": 2},
        "data": token,
        "unsupport_tips": "当前 QQ 版本暂不支持此按钮",
    }


def build_keyboard(
    raw_buttons: Any,
    *,
    callback_prefix: str = "btn",
    fallback: Any = None,
    wake_prefix: str | None = None,
) -> dict[str, Any]:
    """构建 QQ 原生键盘 payload，结构严格对齐框架 _parse_keyboard。"""
    rows = group_buttons(raw_buttons) or group_buttons(fallback)
    if not rows:
        return {"content": {"rows": []}}
    if len(rows) > MAX_ROWS:
        logger.warning(f"[按钮] 行数超过 {MAX_ROWS}，已截断")
        rows = rows[:MAX_ROWS]

    out_rows: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    for row_index, row in enumerate(rows):
        buttons: list[dict[str, Any]] = []
        for pos, item in enumerate(row[:MAX_PER_ROW]):
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").strip()
            if not label:
                continue

            base_id = str(item.get("id") or f"{row_index}_{pos}")
            button_id = f"{callback_prefix}_{base_id}"
            suffix = 1
            while button_id in used_ids:
                button_id = f"{callback_prefix}_{base_id}_{suffix}"
                suffix += 1
            used_ids.add(button_id)

            action = _build_action(item, button_id, callback_prefix, wake_prefix)
            if action is None:
                continue

            style = STYLE_MAP.get(str(item.get("style") or "default").strip(), 0)
            if style not in STYLE_VALUES:  # 兜底，避免传了 QQ 不认的档位导致渲染异常
                style = 0
            visited = str(item.get("visited_label") or label).strip() or label

            # 不加 unsupport_tips，框架也不加，多出来会被 QQ 拒绝
            buttons.append({
                "id": button_id,
                "render_data": {
                    "label": label[:20],
                    "visited_label": visited[:20],
                    "style": style,
                },
                "action": action,
            })

        if buttons:
            out_rows.append({"buttons": buttons})

    return {"content": {"rows": out_rows}}


def is_own_button(action_id: str, callback_prefix: str) -> bool:
    """判断这个按钮是不是本插件发出去的。"""
    return str(action_id or "").startswith(f"{callback_prefix}_")


# ---------- 带按钮的发送 ----------

SUPPORTED_PLATFORMS = {"qq_official", "qq_official_webhook"}


def supports_keyboard(event: Any) -> bool:
    """当前会话是否支持内联键盘。"""
    try:
        return event.get_platform_name() in SUPPORTED_PLATFORMS
    except Exception:
        return False


async def send_with_buttons(
    event: Any,
    text: str,
    raw_buttons: Any,
    *,
    callback_prefix: str = "btn",
    fallback: Any = None,
    as_markdown: bool = False,
    log: Any = None,
    wake_prefix: str | None = None,
) -> bool:
    """发送文本并附带内联键盘。

    qq_official 走原生 API（支持 command/input/link/callback 四类动作），
    其他平台退化为纯文本，不影响原有功能。

    Returns:
        True 表示已用原生接口发送，False 表示调用方应回退到 plain_result。
    """
    try:
        uid = str(event.get_sender_id() or "")
        if uid and f"<@{uid}>" not in text:
            text = f"<@{uid}>\n{text}"
    except Exception:
        pass
    if not supports_keyboard(event):
        if log:
            log("[按钮] 当前平台不支持键盘，跳过")
        return False

    raw = getattr(getattr(event, "message_obj", None), "raw_message", None)
    if raw is None:
        if log:
            log("[按钮] 取不到 raw_message，跳过")
        return False
    bot = getattr(event, "bot", None)
    api = getattr(bot, "api", None)
    if api is None:
        if log:
            log("[按钮] 取不到 bot.api，跳过")
        return False

    keyboard = build_keyboard(
        raw_buttons,
        callback_prefix=callback_prefix,
        fallback=fallback,
        wake_prefix=wake_prefix,
    )
    if log:
        log(f"[按钮] 键盘行数={len(keyboard['content']['rows'])}")

    group_openid = getattr(raw, "group_openid", None)
    author = getattr(raw, "author", None)
    user_openid = getattr(raw, "user_openid", None) or getattr(
        author, "user_openid", None
    )

    payload: dict[str, Any] = {"msg_seq": random.randint(1, 10000)}
    # QQ 内联键盘只在 markdown 消息（msg_type=2）下渲染，
    # 用纯文本 content 发出去按钮会被丢弃，所以默认走 markdown。
    payload["markdown"] = {
        "content": text,
        "force_verify_image_resource": True,
    }
    payload["msg_type"] = 2

    # 被动回复优先用 msg_id（5 分钟内有效）；event_id 只在没有 msg_id 时使用。
    # 注意 BaseMessage 也带 event_id 属性，若优先用它，QQ 会拒绝：
    # "请求参数event_id对应事件不能回复消息"。
    message_id = str(
        getattr(getattr(event, "message_obj", None), "message_id", None)
        or getattr(raw, "id", None)
        or ""
    )
    if message_id:
        payload["msg_id"] = message_id
    else:
        event_id = str(getattr(raw, "event_id", None) or "")
        if event_id:
            payload["event_id"] = event_id

    if keyboard["content"]["rows"]:
        payload["keyboard"] = keyboard

    if log:
        log(f"[按钮] 即将发送 group={bool(group_openid)} user={bool(user_openid)} "
            f"msg_id={'msg_id' in payload} keyboard={'keyboard' in payload}")
    try:
        if group_openid:
            result = await api.post_group_message(group_openid=group_openid, **payload)
        elif user_openid:
            result = await api.post_c2c_message(openid=user_openid, **payload)
        else:
            if log:
                log("[按钮] 无会话标识，跳过")
            return False
        if log:
            rows = len(keyboard["content"]["rows"])
            count = sum(len(r["buttons"]) for r in keyboard["content"]["rows"])
            log(
                f"[按钮] 发送返回 scene={'群聊' if group_openid else '私聊'} "
                f"rows={rows} buttons={count} result={result}"
            )
    except Exception as exc:
        if log:
            log(f"[按钮] 原生发送失败，回退纯文本：{exc}")
        return False

    try:
        event._has_send_oper = True
    except Exception:
        pass
    return True

