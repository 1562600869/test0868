#!/usr/bin/env python3
import argparse
import json
import os
import sys
from datetime import datetime

DATA_FILE = os.path.expanduser("~/.hanfu_atelier.json")

VALID_STYLES = ["汉制", "唐制", "宋制", "明制", "清制", "创新改良"]
VALID_STEPS = ["打版", "裁布", "绣花", "缝制", "熨烫", "成品"]
STEP_ORDER = {step: i for i, step in enumerate(VALID_STEPS)}


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"orders": [], "next_id": 1}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def find_order(data, order_id):
    for order in data["orders"]:
        if order["id"] == order_id:
            return order
    return None


def format_money(fen):
    return "¥{:.2f}".format(fen / 100)


def cmd_add(args):
    if args.style not in VALID_STYLES:
        print(f"错误：风格必须是以下之一：{'/'.join(VALID_STYLES)}", file=sys.stderr)
        sys.exit(1)

    data = load_data()
    order = {
        "id": data["next_id"],
        "name": args.name,
        "style": args.style,
        "fabric": args.fabric,
        "colorway": args.colorway,
        "client": args.client,
        "deposit": args.deposit,
        "final_payment": None,
        "current_step": None,
        "progress_history": [],
        "status": "in_progress",
        "created_date": datetime.now().strftime("%Y-%m-%d"),
        "delivered_date": None,
    }
    data["orders"].append(order)
    data["next_id"] += 1
    save_data(data)
    print(f"订单已创建，ID: {order['id']}")
    print(f"  名称: {order['name']}")
    print(f"  风格: {order['style']}")
    print(f"  面料: {order['fabric']}")
    print(f"  配色: {order['colorway']}")
    print(f"  客户: {order['client']}")
    print(f"  订金: {format_money(order['deposit'])}")


def cmd_progress(args):
    if args.step not in VALID_STEPS:
        print(f"错误：步骤必须是以下之一：{'/'.join(VALID_STEPS)}", file=sys.stderr)
        sys.exit(1)

    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print("错误：日期格式必须是 YYYY-MM-DD", file=sys.stderr)
        sys.exit(1)

    data = load_data()
    order = find_order(data, args.id)
    if not order:
        print(f"错误：找不到订单 ID {args.id}", file=sys.stderr)
        sys.exit(1)

    if order["status"] == "delivered":
        print(f"错误：订单 {args.id} 已交付，无法更新进度", file=sys.stderr)
        sys.exit(1)

    current_idx = STEP_ORDER[order["current_step"]] if order["current_step"] else -1
    new_idx = STEP_ORDER[args.step]
    if new_idx < current_idx:
        print(f"错误：步骤只能向后推进，当前步骤「{order['current_step']}」，不能回退到「{args.step}」", file=sys.stderr)
        print(f"步骤顺序：{' → '.join(VALID_STEPS)}", file=sys.stderr)
        sys.exit(1)
    if new_idx == current_idx:
        print(f"提示：订单已在「{args.step}」步骤，无需重复更新")
        return

    order["current_step"] = args.step
    order["progress_history"].append({"step": args.step, "date": args.date})
    save_data(data)
    print(f"订单 {args.id} 进度已更新")
    print(f"  当前步骤: {args.step}")
    print(f"  日期: {args.date}")


def cmd_deliver(args):
    data = load_data()
    order = find_order(data, args.id)
    if not order:
        print(f"错误：找不到订单 ID {args.id}", file=sys.stderr)
        sys.exit(1)

    if order["status"] == "delivered":
        print(f"错误：订单 {args.id} 已交付", file=sys.stderr)
        sys.exit(1)

    if order["current_step"] != "成品":
        current = order["current_step"] if order["current_step"] else "未开始"
        print(f"错误：订单 {args.id} 当前步骤为「{current}」，必须完成「成品」步骤后才能交付", file=sys.stderr)
        print(f"步骤顺序：{' → '.join(VALID_STEPS)}", file=sys.stderr)
        sys.exit(1)

    order["final_payment"] = args.final_payment
    order["status"] = "delivered"
    order["delivered_date"] = datetime.now().strftime("%Y-%m-%d")
    save_data(data)

    total = order["deposit"] + args.final_payment
    print(f"订单 {args.id} 已完成交付")
    print(f"  客户: {order['client']}")
    print(f"  订金: {format_money(order['deposit'])}")
    print(f"  尾款: {format_money(args.final_payment)}")
    print(f"  合计: {format_money(total)}")


def cmd_in_progress(args):
    data = load_data()
    in_progress_orders = [o for o in data["orders"] if o["status"] == "in_progress"]

    if not in_progress_orders:
        print("没有进行中的订单")
        return

    print(f"进行中的订单 ({len(in_progress_orders)} 个):")
    for order in in_progress_orders:
        step = order["current_step"] if order["current_step"] else "未开始"
        print(f"\n[订单 {order['id']}] {order['name']}")
        print(f"  客户: {order['client']}")
        print(f"  风格: {order['style']}")
        print(f"  当前步骤: {step}")
        if order["progress_history"]:
            print(f"  进度记录:")
            for entry in order["progress_history"]:
                print(f"    - {entry['date']}: {entry['step']}")


def cmd_revenue(args):
    try:
        year, month = map(int, args.month.split("-"))
        if not (1 <= month <= 12):
            raise ValueError
    except (ValueError, IndexError):
        print("错误：月份格式必须是 YYYY-MM", file=sys.stderr)
        sys.exit(1)

    data = load_data()
    total_revenue = 0
    delivered_in_month = []

    for order in data["orders"]:
        if order["status"] != "delivered" or not order["delivered_date"]:
            continue
        try:
            d = datetime.strptime(order["delivered_date"], "%Y-%m-%d")
        except ValueError:
            continue
        if d.year == year and d.month == month:
            total = order["deposit"] + (order["final_payment"] or 0)
            total_revenue += total
            delivered_in_month.append((order, total))

    print(f"{args.month} 月收入报告")
    print(f"交付订单数: {len(delivered_in_month)}")
    if delivered_in_month:
        print(f"\n订单明细:")
        for order, total in delivered_in_month:
            print(f"  [订单 {order['id']}] {order['name']} - {order['client']}: {format_money(total)}")
    print(f"\n总收入: {format_money(total_revenue)}")


def main():
    parser = argparse.ArgumentParser(description="汉服改良设计工作室订单追踪工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="添加新订单")
    add_parser.add_argument("name", help="作品名称")
    add_parser.add_argument("--style", required=True, help="汉服风格")
    add_parser.add_argument("--fabric", required=True, help="面料")
    add_parser.add_argument("--colorway", required=True, help="配色")
    add_parser.add_argument("--client", required=True, help="客户")
    add_parser.add_argument("--deposit", required=True, type=int, help="订金（整数分）")

    progress_parser = subparsers.add_parser("progress", help="更新进度")
    progress_parser.add_argument("id", type=int, help="订单 ID")
    progress_parser.add_argument("--step", required=True, help="当前步骤")
    progress_parser.add_argument("--date", required=True, help="日期 YYYY-MM-DD")

    deliver_parser = subparsers.add_parser("deliver", help="完成交付")
    deliver_parser.add_argument("id", type=int, help="订单 ID")
    deliver_parser.add_argument("--final-payment", required=True, type=int, help="尾款（整数分）")

    subparsers.add_parser("in-progress", help="列出所有未完成订单")

    revenue_parser = subparsers.add_parser("revenue", help="某月收入统计")
    revenue_parser.add_argument("--month", required=True, help="月份 YYYY-MM")

    args = parser.parse_args()

    if args.command == "add":
        cmd_add(args)
    elif args.command == "progress":
        cmd_progress(args)
    elif args.command == "deliver":
        cmd_deliver(args)
    elif args.command == "in-progress":
        cmd_in_progress(args)
    elif args.command == "revenue":
        cmd_revenue(args)


if __name__ == "__main__":
    main()
