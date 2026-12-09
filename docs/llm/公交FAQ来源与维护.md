# 公交FAQ来源与维护

适用体系：项目现有LTA DataMall、新加坡站码和NEA天气；公交FAQ以新加坡公共交通为范围，SBS Transit专属内容明确标运营商，不能外推到SMRT/Tower Transit/Go-Ahead。

数据：[transit_faq.json](../../backend/app/data/transit_faq.json)，24条，覆盖乘车、支付、票价、换乘、优惠资格、失物、无障碍、投诉咨询八主题。每条有id/主题/标准问题/相似问法/关键词/标准答案/地区运营方/官方URL/核验日期/复核日期/状态/维护说明。

## 本次正文核验（2026-12-09）

| 官方正文 | 使用内容 |
| --- | --- |
| [LTA Plan Your Journey](https://www.lta.gov.sg/content/ltagov/en/getting_around/public_transport/plan_your_journey.html) | 距离计费、计算器、换乘限制、优惠卡资格入口 |
| [SBS Fares and Concessions](https://www.sbstransit.com.sg/fares-and-concessions) | 上下车刷卡、提示音、现金准确金额与留票 |
| [SimplyGo Contactless Bank Cards FAQ](https://www.simplygo.com.sg/faqs/cards-and-charms/simplygo/contactless-bank-cards/) | 受支持卡种、手机钱包、同卡同设备、多卡冲突、银行卡报失 |
| [SimplyGo Child Fares](https://www.simplygo.com.sg/travel-fares/child-concessionary-fares/) | 年龄/身高、儿童优惠卡、基本服务与特殊服务边界 |
| [SimplyGo Student Fares](https://www.simplygo.com.sg/travel-fares/student-concessionary-fares/) | 有效学生卡、现金收费、月度通票覆盖边界 |
| [SBS Lost & Found](https://www.sbstransit.com.sg/lost-found) | 失物电话6383 7211及服务时段；未复用Safety页较旧失物电话 |
| [SBS Accessibility](https://www.sbstransit.com.sg/wheelchair-accessible-bus-services) | 轮椅公交、站点例外查询 |
| [SBS Feedback](https://www.sbstransit.com.sg/feedback) | 官方表单、1800 287 2727、每日7:30—20:00 |
| [SBS Safety](https://www.sbstransit.com.sg/safety) | 黄线、站外上下客、双层站立、饮食、追车、扶手 |

以上均打开官方页面正文核对，不用搜索摘要代替。中文为简要改写；不保存动态票价金额。资格不充分时指向申请入口；儿童页特殊服务的现金说明存在交叉表述，因此数据只保留“特殊服务不免费，核对官方”而不猜具体现金金额。

## 维护流程

1. 最迟2027-01-08复核；公告变更或用户反馈冲突时提前复核。维护者在URL打开最新正文，检查适用运营方、金额、年龄、时限、电话和生效日期。
2. 无法访问、存在冲突或无法核验时将verification_status设为unverified；有review_due过期的条目自动拒绝当现行规定回答。
3. 更新answer、verified_on、review_due、review_note，并保留来源。不得仅改核验日期而不核对正文。
4. 执行 `python -m pytest backend/tests/test_ai_domains.py -q`，检查每条标准问和相似问法、来源对应、过期/未核验、多匹配及未命中。
5. 当前按精确标准问/相似问最高优先，关键词最长命中其次；同分多条追问。需要新增问法时先增加测试，不通过模糊低置信度命中猜本地规则。

缺口：不提供个人资格认定、实时停运、具体行程票价、未知运营商的失物流程，也不自动联网更新。维护是人工审核后发布，不是搜索型Agent。
