#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
week_comparator.py - 跨周对比脚本

对比上周和本周的分析结果，识别意向变化和沉默客户。

Usage:
    python week_comparator.py \
        --last-week "/path/to/历史结果/2026-W04_result.json" \
        --this-week "/path/to/progress/layer2_verified.json" \
        --output "/path/to/week_comparison.json"

Version: 1.0.0
"""

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any


# ============================================================
# 对比逻辑
# ============================================================

LEVEL_ORDER: dict[str, int] = {"A级": 1, "B级": 2, "C级": 3, "D级": 4}


def load_result_file(path: Path) -> dict[str, dict[str, Any]]:
    """加载结果文件，返回以客户名为key的字典
    
    兼容三种格式：
    1. layer1_result.json: customers[] + layer1_level
    2. layer2_verified.json: customers[] + final_level  
    3. 历史verified结果: verified_customers[] + verified_level
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    customers_dict: dict[str, dict[str, Any]] = {}
    
    # 兼容不同格式的客户数组字段名
    customers_list = (
        data.get("customers") or 
        data.get("verified_customers") or 
        []
    )
    
    for customer in customers_list:
        name = customer.get("name", "")
        if name:
            # 兼容不同格式的级别字段名（按优先级）
            level = (
                customer.get("verified_level") or  # 历史验证结果
                customer.get("final_level") or     # layer2验证结果
                customer.get("layer1_level") or    # layer1预处理结果
                "C级"
            )
            
            # 排除"剔除"状态的客户
            if level == "剔除":
                continue
                
            customers_dict[name] = {
                "level": level,
                "score": customer.get("score", 0),
                "signals": customer.get("signals", []),
                "last_contact": customer.get("last_contact", ""),
                "customer_type": customer.get("customer_type", ""),
                "intent_level": customer.get("intent_level", customer.get("reason", "")),
            }

    return customers_dict


def compare_customers(
    last_week: dict[str, dict[str, Any]],
    this_week: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """对比两周客户数据"""
    changes: dict[str, list[dict[str, Any]]] = {
        "升温": [],  # 等级提升
        "降温": [],  # 等级下降
        "新增": [],  # 本周新出现
        "持平": [],  # 等级不变
        "沉默": [],  # 上周A/B级但本周无数据
    }

    all_customers = set(last_week.keys()) | set(this_week.keys())

    for name in all_customers:
        last_data = last_week.get(name)
        this_data = this_week.get(name)

        if last_data and this_data:
            # 两周都有数据，对比等级
            last_level = last_data["level"]
            this_level = this_data["level"]

            last_order = LEVEL_ORDER.get(last_level, 5)
            this_order = LEVEL_ORDER.get(this_level, 5)

            change_record = {
                "name": name,
                "last_week_level": last_level,
                "this_week_level": this_level,
                "last_week_score": last_data.get("score", 0),
                "this_week_score": this_data.get("score", 0),
                "this_week_signals": this_data.get("signals", []),
            }

            if this_order < last_order:
                changes["升温"].append(change_record)
            elif this_order > last_order:
                changes["降温"].append(change_record)
            else:
                changes["持平"].append(change_record)

        elif this_data and not last_data:
            # 本周新出现
            changes["新增"].append(
                {
                    "name": name,
                    "this_week_level": this_data["level"],
                    "this_week_score": this_data.get("score", 0),
                    "this_week_signals": this_data.get("signals", []),
                }
            )

        elif last_data and not this_data:
            # 上周有但本周无（沉默客户）
            # 只关注A/B级客户的沉默
            if last_data["level"] in ["A级", "B级"]:
                # 计算沉默天数
                last_contact = last_data.get("last_contact", "")
                silent_days = 0
                if last_contact:
                    try:
                        last_date = datetime.strptime(last_contact[:10], "%Y-%m-%d")
                        silent_days = (datetime.now() - last_date).days
                    except Exception:
                        pass

                changes["沉默"].append(
                    {
                        "name": name,
                        "last_week_level": last_data["level"],
                        "last_week_score": last_data.get("score", 0),
                        "last_contact": last_contact,
                        "silent_days": silent_days,
                        "suggested_action": get_silent_action(
                            last_data["level"], silent_days
                        ),
                    }
                )

    return changes


def get_silent_action(level: str, silent_days: int) -> str:
    """根据等级和沉默天数建议行动"""
    if level == "A级":
        if silent_days <= 7:
            return "🔴 今天必须跟进"
        elif silent_days <= 14:
            return "🟠 本周内跟进"
        else:
            return "🟡 发消息激活"
    elif level == "B级":
        if silent_days <= 7:
            return "🟡 本周内跟进"
        elif silent_days <= 14:
            return "⚪ 发消息激活"
        else:
            return "⚪ 朋友圈维护"
    return "⚪ 观察"


def generate_summary(changes: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """生成对比摘要"""
    return {
        "升温客户数": len(changes["升温"]),
        "降温客户数": len(changes["降温"]),
        "新增客户数": len(changes["新增"]),
        "持平客户数": len(changes["持平"]),
        "沉默客户数": len(changes["沉默"]),
        "A级沉默": len([c for c in changes["沉默"] if c["last_week_level"] == "A级"]),
        "B级沉默": len([c for c in changes["沉默"] if c["last_week_level"] == "B级"]),
        "今日必跟": len(
            [
                c
                for c in changes["沉默"]
                if "今天必须跟进" in c.get("suggested_action", "")
            ]
        ),
    }


def main():
    parser = argparse.ArgumentParser(
        description="跨周对比：识别意向变化和沉默客户",
    )

    parser.add_argument(
        "--last-week",
        "-l",
        type=str,
        required=True,
        help="上周结果JSON文件路径",
    )

    parser.add_argument(
        "--this-week",
        "-t",
        type=str,
        required=True,
        help="本周结果JSON文件路径（layer2_verified.json）",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=str,
        required=True,
        help="输出对比结果JSON文件路径",
    )

    args = parser.parse_args()

    last_week_path = Path(args.last_week)
    this_week_path = Path(args.this_week)

    if not last_week_path.exists():
        print(f"⚠️ 上周结果不存在: {last_week_path}")
        print("   这是首次分析，跳过跨周对比。")
        # 创建空的对比结果
        output = {
            "status": "no_comparison",
            "reason": "首次分析，无上周数据",
            "summary": {},
            "changes": {},
        }
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        print(f"   输出: {output_path}")
        return

    if not this_week_path.exists():
        print(f"错误: 本周结果不存在: {this_week_path}")
        exit(1)

    print(f"📂 上周结果: {last_week_path}")
    print(f"📂 本周结果: {this_week_path}")

    last_week_data = load_result_file(last_week_path)
    this_week_data = load_result_file(this_week_path)

    print(f"📊 上周客户数: {len(last_week_data)}")
    print(f"📊 本周客户数: {len(this_week_data)}")

    changes = compare_customers(last_week_data, this_week_data)
    summary = generate_summary(changes)

    output = {
        "status": "compared",
        "last_week_file": str(last_week_path),
        "this_week_file": str(this_week_path),
        "comparison_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "summary": summary,
        "changes": {
            "升温": sorted(
                changes["升温"], key=lambda x: LEVEL_ORDER.get(x["this_week_level"], 5)
            ),
            "降温": sorted(
                changes["降温"], key=lambda x: LEVEL_ORDER.get(x["this_week_level"], 5)
            ),
            "新增": sorted(
                changes["新增"], key=lambda x: LEVEL_ORDER.get(x["this_week_level"], 5)
            ),
            "沉默": sorted(
                changes["沉默"],
                key=lambda x: (
                    -1 if x["last_week_level"] == "A级" else 0,
                    -x.get("silent_days", 0),
                ),
            ),
        },
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 跨周对比完成!")
    print(f"   - ⬆️ 升温: {summary['升温客户数']}人")
    print(f"   - ⬇️ 降温: {summary['降温客户数']}人")
    print(f"   - 🆕 新增: {summary['新增客户数']}人")
    print(f"   - ➡️ 持平: {summary['持平客户数']}人")
    print(f"   - ⚠️ 沉默: {summary['沉默客户数']}人")
    if summary["今日必跟"] > 0:
        print(f"   - 🔴 今日必跟: {summary['今日必跟']}人")
    print(f"   - 输出文件: {output_path}")


if __name__ == "__main__":
    main()
