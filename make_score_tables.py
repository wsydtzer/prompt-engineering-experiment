# -*- coding: utf-8 -*-
"""根据 result_raw.csv 生成两个人工打分表。"""

import csv
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RAW_FILE = BASE_DIR / "result_raw.csv"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main():
    if not RAW_FILE.exists():
        raise SystemExit("还没有 result_raw.csv，请先运行 1_运行实验.bat。")

    with RAW_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    success_rows = [r for r in rows if r.get("status") == "success" and r.get("output", "").strip()]
    if not success_rows:
        raise SystemExit("result_raw.csv 中还没有成功的模型回答。")

    fieldnames = [
        "编号", "题目", "提示词类型", "提示词名称", "模型回答",
        "准确性(0-5)", "完整性(0-5)", "清晰度(0-5)", "总分(0-15)", "评语"
    ]

    for evaluator in ["A", "B"]:
        out_file = BASE_DIR / f"打分表{evaluator}.csv"
        if out_file.exists():
            print(f"{out_file.name} 已存在，为避免覆盖你的打分，本次不重新生成。")
            continue

        with out_file.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in success_rows:
                writer.writerow({
                    "编号": r.get("id", ""),
                    "题目": r.get("question", ""),
                    "提示词类型": r.get("prompt_type", ""),
                    "提示词名称": r.get("prompt_name", ""),
                    "模型回答": r.get("output", ""),
                    "准确性(0-5)": "",
                    "完整性(0-5)": "",
                    "清晰度(0-5)": "",
                    "总分(0-15)": "",
                    "评语": ""
                })
        print(f"已生成：{out_file.name}，共 {len(success_rows)} 条。")

    print("请两位同学分别打开打分表A.csv和打分表B.csv，独立打分并保存。")
    print("打分完成后，运行 3_合并统计画图.bat。")


if __name__ == "__main__":
    main()
