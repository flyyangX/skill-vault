#!/usr/bin/env python3
"""
layer1_processor.py - 批量预处理脚本（Layer 1）

从 references/scoring-rules.md 读取评分规则，不硬编码业务逻辑。

Usage:
    python layer1_processor.py \
        --input "/path/to/progress/all_customers.json" \
        --output "/path/to/progress/layer1_result.json" \
        --config "/path/to/references/"
"""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


def parse_scoring_rules(config_dir: Path) -> dict[str, Any]:
    """
    从 scoring-rules.md 解析评分规则

    返回:
    - signal_patterns: 信号关键词正则 {名称: (正则, 分数, 是否需验证)}
    - project_patterns: 项目属性正则 {名称: (正则, 分数)}
    - negative_patterns: 减分项正则 {名称: (正则, 分数)}
    - level_thresholds: 分层阈值 {A级: 10, B级: 6, ...}
    """
    rules_file = config_dir / "scoring-rules.md"

    if not rules_file.exists():
        print(f"⚠️ 评分规则文件不存在: {rules_file}")
        print("   使用默认规则")
        return get_default_rules()

    content = rules_file.read_text(encoding="utf-8")

    signal_patterns: dict[str, tuple[str, int, bool]] = {}
    project_patterns: dict[str, tuple[str, int]] = {}
    negative_patterns: dict[str, tuple[str, int]] = {}
    level_thresholds = {"A级": 10, "B级": 6}

    current_section = None
    in_table = False

    for line in content.split("\n"):
        line = line.strip()

        if "行为信号" in line or "信号关键词" in line:
            current_section = "signal"
            in_table = False
            continue
        elif "项目属性" in line:
            current_section = "project"
            in_table = False
            continue
        elif "减分" in line:
            current_section = "negative"
            in_table = False
            continue
        elif line.startswith("## ") or line.startswith("### "):
            if "分层" not in line and "验证" not in line:
                current_section = None
            in_table = False
            continue

        if "| 特征 |" in line or "| 信号类型 |" in line:
            in_table = True
            continue
        if line.startswith("|---"):
            continue

        if in_table and line.startswith("|") and current_section:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 3:
                continue

            name = parts[1].replace("🔥", "").replace("**", "").strip()
            if not name:
                continue

            score_str = parts[2].replace("+", "").replace("**", "").strip()
            try:
                score = int(score_str)
            except ValueError:
                continue

            if current_section == "signal":
                needs_verify = "需验证" in line or "✅" in line
                pattern = extract_regex_from_line(line, parts)
                if pattern:
                    signal_patterns[name] = (pattern, score, needs_verify)
            elif current_section == "project":
                project_patterns[name] = ("", score)
            elif current_section == "negative":
                negative_patterns[name] = ("", score)

    if not signal_patterns:
        return get_default_rules()

    return {
        "signal_patterns": signal_patterns,
        "project_patterns": project_patterns,
        "negative_patterns": negative_patterns,
        "level_thresholds": level_thresholds,
    }


def extract_regex_from_line(line: str, parts: list[str]) -> str:
    """从表格行提取正则表达式"""
    for part in parts:
        if "`" in part:
            match = re.search(r"`([^`]+)`", part)
            if match:
                return match.group(1)
    return ""


def get_default_rules() -> dict[str, Any]:
    """返回默认评分规则"""
    return {
        "signal_patterns": {
            "问付款": (
                r"怎么付[款费]?|收款码|转[哪到]|支付宝还是微信|付款方式",
                5,
                True,
            ),
            "约时间": (r"周[六日末]|下周|明[天后]|什么时候|[几哪]号|约个时间", 4, True),
            "问流程": (r"怎么报名|操作流程|怎么参加|如何报名", 3, False),
            "带人": (r"带[合伙人家人朋友]|和.*一起[来去]", 2, False),
        },
        "project_patterns": {
            "已有项目": (r"[开运]营.*[几\d]+年|已建成", 2),
            "已投入多": (r"投[入资].*[几百\d]+万", 2),
            "在亏损": (r"亏[损了]|不赚钱", 2),
            "问价格": (r"多少钱|什么价|价格|费用", 2),
            "有场地": (r"[几\d]+亩|有[块一]地", 2),
        },
        "negative_patterns": {
            "先了解": (r"先了解|先看看|了解一下", -1),
            "暂时不考虑": (r"暂时不考虑|不太合适|再说吧", -2),
            "问便宜": (r"能便宜|打折|优惠|太贵", -1),
        },
        "level_thresholds": {"A级": 10, "B级": 6},
    }


def detect_signals(
    messages: list[dict[str, Any]], signal_patterns: dict
) -> dict[str, Any]:
    """检测客户消息中的信号"""
    customer_messages = [m for m in messages if m["sender"] == "customer"]

    signals: list[str] = []
    signal_details: list[dict[str, Any]] = []
    signal_score = 0
    needs_verify = False

    for signal_name, (pattern, score, verify) in signal_patterns.items():
        if not pattern:
            continue
        for msg in customer_messages:
            if re.search(pattern, msg["content"]):
                if signal_name not in signals:
                    signals.append(signal_name)
                    signal_score += score
                    if verify:
                        needs_verify = True
                signal_details.append(
                    {
                        "type": signal_name,
                        "text": msg["content"][:100],
                        "time": msg["time"],
                    }
                )
                break

    return {
        "signals": signals,
        "signal_details": signal_details,
        "signal_score": signal_score,
        "needs_verify_from_signal": needs_verify,
    }


def calculate_project_score(
    messages: list[dict[str, Any]], project_patterns: dict
) -> dict[str, Any]:
    """计算项目属性分数"""
    customer_messages = [m for m in messages if m["sender"] == "customer"]
    all_text = " ".join([m["content"] for m in customer_messages])

    score = 0
    breakdown: dict[str, int] = {}

    for attr_name, (pattern, attr_score) in project_patterns.items():
        if pattern and re.search(pattern, all_text):
            score += attr_score
            breakdown[attr_name] = attr_score

    return {"project_score": score, "project_breakdown": breakdown}


def calculate_negative_score(
    messages: list[dict[str, Any]], negative_patterns: dict
) -> dict[str, Any]:
    """计算减分项"""
    customer_messages = [m for m in messages if m["sender"] == "customer"]
    all_text = " ".join([m["content"] for m in customer_messages])

    score = 0
    breakdown: dict[str, int] = {}

    for neg_name, (pattern, neg_score) in negative_patterns.items():
        if pattern and re.search(pattern, all_text):
            score += neg_score
            breakdown[neg_name] = neg_score

    return {"negative_score": score, "negative_breakdown": breakdown}


def calculate_stats(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """计算统计数据"""
    total_messages = len(messages)
    customer_messages = sum(1 for m in messages if m["sender"] == "customer")

    dates = set()
    for m in messages:
        if m["time"]:
            try:
                dates.add(m["time"][:10])
            except Exception:
                pass

    return {
        "total_messages": total_messages,
        "customer_messages": customer_messages,
        "active_days": len(dates),
    }


def check_rejection_or_silent(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """检查是否明确拒绝或长期无响应"""
    customer_messages = [m for m in messages if m["sender"] == "customer"]
    all_text = " ".join([m["content"] for m in customer_messages])

    rejection_patterns = [r"不[需要用考虑]", r"不做了", r"放弃了", r"没兴趣"]
    has_rejection = any(re.search(p, all_text) for p in rejection_patterns)

    last_time = None
    for m in reversed(messages):
        if m["sender"] == "customer" and m["time"]:
            try:
                last_time = datetime.strptime(m["time"][:10], "%Y-%m-%d")
                break
            except Exception:
                pass

    days_since = (datetime.now() - last_time).days if last_time else 0

    return {"has_rejection": has_rejection, "days_since_last": days_since}


def classify_customer(
    signals: list[str],
    total_score: int,
    has_rejection: bool,
    days_since: int,
    customer_messages: int,
    thresholds: dict,
) -> tuple[str, str, bool]:
    """分层逻辑"""
    if "问付款" in signals:
        return "A级", "问付款信号", True
    if "约时间" in signals:
        return "A级", "约时间信号", True

    a_threshold = thresholds.get("A级", 10)
    b_threshold = thresholds.get("B级", 6)

    if total_score >= a_threshold:
        return "A级", f"总分{total_score}", True
    if total_score >= b_threshold:
        return "B级", f"总分{total_score}", True

    if has_rejection:
        return "D级", "明确拒绝", False
    if days_since > 30:
        return "D级", f"无响应{days_since}天", False

    if customer_messages > 30 and len(signals) == 0:
        return "C级", f"争议-消息{customer_messages}条无信号", True

    return "C级", f"总分{total_score}", False


def process_customer(customer: dict[str, Any], rules: dict) -> dict[str, Any]:
    """处理单个客户"""
    messages = customer["messages"]

    signal_result = detect_signals(messages, rules["signal_patterns"])
    project_result = calculate_project_score(messages, rules["project_patterns"])
    negative_result = calculate_negative_score(messages, rules["negative_patterns"])
    stats = calculate_stats(messages)
    rejection_result = check_rejection_or_silent(messages)

    high_freq_bonus = 2 if stats["total_messages"] > 50 else 0

    total_score = (
        signal_result["signal_score"]
        + project_result["project_score"]
        + negative_result["negative_score"]
        + high_freq_bonus
    )

    level, reason, needs_verify = classify_customer(
        signals=signal_result["signals"],
        total_score=total_score,
        has_rejection=rejection_result["has_rejection"],
        days_since=rejection_result["days_since_last"],
        customer_messages=stats["customer_messages"],
        thresholds=rules["level_thresholds"],
    )

    if signal_result["needs_verify_from_signal"]:
        needs_verify = True

    return {
        "name": customer["name"],
        "layer1_level": level,
        "layer1_reason": reason,
        "needs_verify": needs_verify,
        "signals": signal_result["signals"],
        "signal_details": signal_result["signal_details"],
        "score": total_score,
        "score_breakdown": {
            "行为信号": signal_result["signal_score"],
            "项目属性": project_result["project_score"],
            "减分项": negative_result["negative_score"],
            "高频互动": high_freq_bonus,
        },
        "stats": stats,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Layer 1批量预处理（从配置文件读取评分规则）",
    )

    parser.add_argument("--input", "-i", type=str, required=True, help="输入JSON文件")
    parser.add_argument("--output", "-o", type=str, required=True, help="输出JSON文件")
    parser.add_argument("--config", "-c", type=str, default=None, help="配置目录路径")

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误: 输入文件不存在: {input_path}")
        exit(1)

    script_dir = Path(__file__).parent
    config_dir = Path(args.config) if args.config else script_dir.parent / "references"

    print(f"📂 读取: {input_path}")
    print(f"⚙️ 配置目录: {config_dir}")

    rules = parse_scoring_rules(config_dir)
    print(f"   - 信号规则: {len(rules['signal_patterns'])}个")

    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    customers = data["customers"]
    print(f"📊 客户数: {len(customers)}")

    results: list[dict[str, Any]] = []
    level_counts = {"A级": 0, "B级": 0, "C级": 0, "D级": 0}
    verify_count = 0

    for customer in customers:
        result = process_customer(customer, rules)
        results.append(result)
        level_counts[result["layer1_level"]] += 1
        if result["needs_verify"]:
            verify_count += 1

    level_order = {"A级": 0, "B级": 1, "C级": 2, "D级": 3}
    results.sort(key=lambda x: (level_order[x["layer1_level"]], -x["score"]))

    output = {
        "summary": {
            "total": len(customers),
            **level_counts,
            "needs_verify": verify_count,
        },
        "customers": results,
        "config_source": str(config_dir),
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Layer 1 完成!")
    print(f"   - 🔴 A级: {level_counts['A级']}")
    print(f"   - 🟡 B级: {level_counts['B级']}")
    print(f"   - ⚪ C级: {level_counts['C级']}")
    print(f"   - ⚫ D级: {level_counts['D级']}")
    print(f"   - 📋 待验证: {verify_count}")
    print(f"   - 输出: {output_path}")


if __name__ == "__main__":
    main()
