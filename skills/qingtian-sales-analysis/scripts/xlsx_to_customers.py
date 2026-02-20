#!/usr/bin/env python3
"""
xlsx_to_customers.py - Excel聊天记录转JSON数据清洗脚本

从 references/exclusion-lists.md 读取剔除名单，不硬编码任何业务数据。

Usage:
    python xlsx_to_customers.py \
        --excel "/path/to/聊天记录.xlsx" \
        --sales "董安妮" \
        --output "/path/to/progress/all_customers.json" \
        --config "/path/to/references/"
"""

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


def parse_exclusion_list(config_dir: Path, sales_name: str) -> dict[str, Any]:
    """
    从 exclusion-lists.md 解析剔除名单

    文件格式约定：
    ## 销售名
    ### 内部人员（关键词匹配）
    - 关键词1
    - 关键词2
    ### 历史成交客户
    - 客户名1
    ### 本周期成交客户
    | 客户名 | 成交金额 | 产品 |
    """
    exclusion_file = config_dir / "exclusion-lists.md"
    if not exclusion_file.exists():
        print(f"⚠️ 剔除名单不存在: {exclusion_file}")
        return {
            "internal_keywords": [],
            "converted_customers": [],
            "sales_nickname": "",
        }

    content = exclusion_file.read_text(encoding="utf-8")

    internal_keywords: list[str] = []
    converted_customers: list[str] = []
    sales_nickname = ""

    current_sales = None
    current_section = None
    in_table = False

    for line in content.split("\n"):
        line = line.strip()

        if line.startswith("## ") and not line.startswith("## 使用说明"):
            current_sales = line[3:].strip()
            current_section = None
            in_table = False
            continue

        if current_sales != sales_name:
            continue

        if line.startswith("### 内部人员"):
            current_section = "internal"
            in_table = False
            continue
        elif line.startswith("### 历史成交") or line.startswith("### 本周期成交"):
            current_section = "converted"
            in_table = False
            continue
        elif line.startswith("### "):
            current_section = None
            in_table = False
            continue

        if line.startswith("| 客户名"):
            in_table = True
            continue
        if line.startswith("|---"):
            continue

        if current_section == "internal" and line.startswith("- "):
            keyword = line[2:].strip()
            if keyword:
                internal_keywords.append(keyword)

        elif current_section == "converted":
            if in_table and line.startswith("|"):
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 2 and parts[1]:
                    converted_customers.append(parts[1])
            elif line.startswith("- "):
                customer = line[2:].strip()
                if customer:
                    converted_customers.append(customer)

    return {
        "internal_keywords": internal_keywords,
        "converted_customers": converted_customers,
    }


def parse_sales_config(config_dir: Path) -> dict[str, str]:
    """
    从 sales-config.md 解析销售配置（微信昵称映射）
    如果文件不存在，返回空字典（从Excel自动提取）
    """
    config_file = config_dir / "sales-config.md"
    if not config_file.exists():
        return {}

    content = config_file.read_text(encoding="utf-8")
    nickname_map: dict[str, str] = {}

    in_table = False
    for line in content.split("\n"):
        line = line.strip()
        if "| 销售名 |" in line or "| 姓名 |" in line:
            in_table = True
            continue
        if line.startswith("|---"):
            continue
        if in_table and line.startswith("|"):
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3 and parts[1] and parts[2]:
                nickname_map[parts[1]] = parts[2]

    return nickname_map


def is_enterprise_service(name: str) -> bool:
    """检查是否为企业服务号"""
    if "@" in name and "青甜" not in name:
        return True
    return False


def is_broadcast_no_response(messages: list[dict[str, Any]]) -> bool:
    """检查是否为群发无响应"""
    if not messages:
        return False
    first_msg = messages[0]
    if first_msg.get("sender") == "sales":
        content = first_msg.get("content", "")
        if "群发助手" in content or "通过群发" in content:
            for msg in messages:
                if msg.get("sender") == "customer":
                    return False
            return True
    return False


def is_internal_person(name: str, internal_keywords: list[str]) -> bool:
    """检查是否为内部人员"""
    for keyword in internal_keywords:
        if keyword in name:
            return True
    return False


def is_converted_customer(name: str, converted_list: list[str]) -> bool:
    """检查是否为已成交客户"""
    return name in converted_list


def parse_excel(excel_path: Path, sales_nickname: str) -> dict[str, Any]:
    """
    解析Excel文件，按客户分组消息

    Excel列映射（云客格式，共11列）:
    - 列C (3): 员工微信昵称
    - 列E (5): 好友昵称
    - 列G (7): 好友备注名
    - 列I (9): 发送人
    - 列J (10): 消息内容
    - 列K (11): 聊天时间
    """
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("错误: 请先安装 openpyxl: pip install openpyxl")
        exit(1)

    wb = load_workbook(excel_path, read_only=True, data_only=True)
    ws = wb.active

    customers_data: dict[str, list[dict[str, Any]]] = defaultdict(list)
    total_raw = 0
    first_time: str | None = None
    last_time: str | None = None
    detected_sales_nickname = ""

    for row in ws.iter_rows(min_row=2, values_only=True):
        total_raw += 1

        employee_nickname = str(row[2]) if row[2] else ""
        friend_nickname = str(row[4]) if row[4] else ""
        friend_remark = str(row[6]) if row[6] else ""
        sender = str(row[8]) if row[8] else ""
        content = str(row[9]) if row[9] else ""
        chat_time = row[10]

        if not detected_sales_nickname and employee_nickname:
            detected_sales_nickname = employee_nickname

        customer_name = (
            friend_remark.strip() if friend_remark.strip() else friend_nickname.strip()
        )
        if not customer_name:
            continue

        effective_nickname = sales_nickname or detected_sales_nickname
        is_sales = (sender == employee_nickname) or (sender == effective_nickname)
        sender_type = "sales" if is_sales else "customer"

        if isinstance(chat_time, datetime):
            time_str = chat_time.strftime("%Y-%m-%d %H:%M")
        else:
            time_str = str(chat_time) if chat_time else ""

        if time_str:
            if first_time is None or time_str < first_time:
                first_time = time_str
            if last_time is None or time_str > last_time:
                last_time = time_str

        customers_data[customer_name].append(
            {
                "time": time_str,
                "sender": sender_type,
                "content": content,
            }
        )

    wb.close()

    data_period = f"{first_time[:10] if first_time else 'N/A'} 至 {last_time[:10] if last_time else 'N/A'}"

    return {
        "raw_data": dict(customers_data),
        "total_raw": total_raw,
        "data_period": data_period,
        "detected_nickname": detected_sales_nickname,
    }


def process_customers(
    raw_data: dict[str, list[dict[str, Any]]],
    internal_keywords: list[str],
    converted_list: list[str],
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    """处理客户数据，应用剔除规则"""
    customers: list[dict[str, Any]] = []
    excluded: dict[str, list[str]] = {
        "internal": [],
        "converted": [],
        "non_customer": [],
    }

    for name, messages in raw_data.items():
        if is_internal_person(name, internal_keywords):
            excluded["internal"].append(name)
            continue

        if is_converted_customer(name, converted_list):
            excluded["converted"].append(name)
            continue

        if is_enterprise_service(name):
            excluded["non_customer"].append(name)
            continue

        if is_broadcast_no_response(messages):
            excluded["non_customer"].append(name)
            continue

        total_messages = len(messages)
        customer_messages = sum(1 for m in messages if m["sender"] == "customer")

        times = [m["time"] for m in messages if m["time"]]
        first_contact = min(times)[:10] if times else ""
        last_contact = max(times)[:10] if times else ""

        customers.append(
            {
                "name": name,
                "messages": messages,
                "total_messages": total_messages,
                "customer_messages": customer_messages,
                "first_contact": first_contact,
                "last_contact": last_contact,
            }
        )

    customers.sort(key=lambda x: x["total_messages"], reverse=True)

    return customers, excluded


def main():
    parser = argparse.ArgumentParser(
        description="将云客Excel聊天记录转换为按客户分组的JSON（从配置文件读取剔除名单）",
    )

    parser.add_argument("--excel", "-e", type=str, required=True, help="Excel文件路径")
    parser.add_argument("--sales", "-s", type=str, required=True, help="销售人员姓名")
    parser.add_argument(
        "--output", "-o", type=str, required=True, help="输出JSON文件路径"
    )
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="配置目录路径（默认：脚本同级的references/）",
    )

    args = parser.parse_args()

    excel_path = Path(args.excel)
    if not excel_path.exists():
        print(f"错误: Excel文件不存在: {excel_path}")
        exit(1)

    script_dir = Path(__file__).parent
    config_dir = Path(args.config) if args.config else script_dir.parent / "references"

    if not config_dir.exists():
        print(f"⚠️ 配置目录不存在: {config_dir}")
        print("   将使用空的剔除名单")
        config_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"📂 读取Excel: {excel_path}")
    print(f"👤 销售人员: {args.sales}")
    print(f"⚙️ 配置目录: {config_dir}")

    exclusion_config = parse_exclusion_list(config_dir, args.sales)
    print(f"   - 内部关键词: {len(exclusion_config['internal_keywords'])}个")
    print(f"   - 已成交客户: {len(exclusion_config['converted_customers'])}个")

    sales_config = parse_sales_config(config_dir)
    sales_nickname = sales_config.get(args.sales, "")

    parsed = parse_excel(excel_path, sales_nickname)
    print(f"📊 原始消息数: {parsed['total_raw']}")
    print(f"📅 数据周期: {parsed['data_period']}")

    effective_nickname = sales_nickname or parsed["detected_nickname"]
    print(f"   - 销售昵称: {effective_nickname}")

    customers, excluded = process_customers(
        parsed["raw_data"],
        exclusion_config["internal_keywords"],
        exclusion_config["converted_customers"],
    )

    result = {
        "sales_name": args.sales,
        "sales_nickname": effective_nickname,
        "data_period": parsed["data_period"],
        "customers": customers,
        "excluded": excluded,
        "stats": {
            "total_raw": parsed["total_raw"],
            "total_customers": len(customers),
            "excluded_count": sum(len(v) for v in excluded.values()),
        },
        "config_source": str(config_dir),
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 处理完成!")
    print(f"   - 有效客户: {len(customers)}")
    print(f"   - 剔除内部人员: {len(excluded['internal'])}")
    print(f"   - 剔除已成交: {len(excluded['converted'])}")
    print(f"   - 剔除非客户: {len(excluded['non_customer'])}")
    print(f"   - 输出文件: {output_path}")


if __name__ == "__main__":
    main()
