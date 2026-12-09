"""Static FAQ knowledge base for non-route transit questions.

The assistant used to answer "新加坡公交票价怎么算" with a generic
"请提供起点和终点" clarification.  Route facts must come from business
services, but a small set of stable, non-realtime rules can be answered from
a curated table.

Rules for this module:

* only stable policy / procedure content lives here — never realtime data
  (ETA, 客载, 客流) and never per-trip results;
* every entry carries its source and an explicit validity note so the answer
  can be audited and refreshed;
* matching is keyword-based and deterministic; no model call is involved.
"""

from __future__ import annotations

from dataclasses import dataclass

SOURCE_NOTE = "来源：LTA / SimplyGo 公开乘车规则与常见问题"

VALID_NOTE = "有效期：2026-12（规则调整以官方公告为准）"


@dataclass(frozen=True, slots=True)
class FaqEntry:
    key: str
    title: str
    keywords: tuple[str, ...]
    answer: str
    source: str = SOURCE_NOTE
    valid_note: str = VALID_NOTE

    def render(self) -> str:
        return f"{self.answer}\n\n{self.source}；{self.valid_note}。"


_FARE = (
    "新加坡公交按里程分段计费：上车刷卡、下车再刷一次，系统按实际乘坐距离扣费；"
    "同一张卡在 45 分钟内、最多 5 段行程内换乘可享换乘优惠。"
    "现金投币是固定票价且不找零，通常比刷卡贵。"
    "具体金额请以 LTA / SimplyGo 的官方票价表为准。"
)

_PAYMENT = (
    "公交支持 EZ-Link 卡、SimplyGo 银行卡/手机（Apple Pay、Google Pay 等非接触支付）和现金。"
    "刷卡是最省事的方式：上车刷一次、下车刷一次，忘刷下车会按全程计费。"
    "现金不找零，建议准备零钱或直接用卡。"
)

_LOST_FOUND = (
    "失物招领按运营公司分别处理：先确认线路所属公司（SMRT、Go-Ahead、SBS Transit 等），"
    "再拨打该公司的失物招领热线，说明乘车时间、线路、方向和车牌号；"
    "如果记得上下车站，也一并提供，方便定位车辆。"
    "物品找回前不要重复报失，多数公司会保留 1–2 周。"
)

_OPERATING_HOURS = (
    "绝大多数公交线路在 05:30–24:00 之间运营，首末班时间随线路不同；"
    "深夜有 Nite Owl 等夜间线路，班次更少。"
    "节假日部分线路会调整班次，出车前请以站牌或官方 App 的实时到站信息为准。"
)

_BOARDING_RULES = (
    "乘车规则：前门上车、后门下车；上车刷卡、下车再刷一次；"
    "车厢内禁止饮食，优先座请让给有需要的人；"
    "折叠自行车和婴儿车需折叠/收好，宠物（导盲犬除外）不允许上车。"
)

FAQ_ENTRIES: tuple[FaqEntry, ...] = (
    FaqEntry(
        key="fare",
        title="公交票价",
        keywords=("票价", "车费", "多少钱", "收费", "计费", "fare", "价格"),
        answer=_FARE,
    ),
    FaqEntry(
        key="payment",
        title="支付方式",
        keywords=("支付", "付款", "刷卡", "ez-link", "ezlink", "simplygo", "现金", "投币"),
        answer=_PAYMENT,
    ),
    FaqEntry(
        key="lost_found",
        title="失物招领",
        keywords=("失物", "丢失", "丢了", "落下", "落在", "忘在", "遗失", "找回", "招领"),
        answer=_LOST_FOUND,
    ),
    FaqEntry(
        key="operating_hours",
        title="运营时间",
        keywords=("运营时间", "营业时间", "几点", "首班", "末班", "夜间", "半夜", "通宵"),
        answer=_OPERATING_HOURS,
    ),
    FaqEntry(
        key="boarding_rules",
        title="乘车规则",
        keywords=("乘车规则", "能不能带", "带行李", "饮食", "吃东西", "宠物", "自行车", "优先座"),
        answer=_BOARDING_RULES,
    ),
)

CAPABILITY_ANSWER = (
    "这个问题暂时不在我的能力范围内。我目前能回答三类问题：\n"
    "1. 路线推荐与对比（例如「从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走」「比较 Bus 852 和 Bus 854」）；\n"
    "2. 当前线路的 ETA、客载与体验分；\n"
    "3. 票价、支付、失物、运营时间、乘车规则等常见问题。\n"
    "如果需要实时数据，请先告诉我起点和终点，或直接说站名、站码。"
)


def find_faq_entry(question: str | None) -> FaqEntry | None:
    """Return the best matching FAQ entry, or None when nothing matches."""

    text = (question or "").casefold().strip()
    if not text:
        return None

    best: tuple[int, FaqEntry] | None = None
    for entry in FAQ_ENTRIES:
        hits = sum(1 for keyword in entry.keywords if keyword.casefold() in text)
        if hits and (best is None or hits > best[0]):
            best = (hits, entry)
    return best[1] if best is not None else None
