# -*- coding: utf-8 -*-
"""合并 A/B 两份人工打分，计算平均分，生成统计表和对比图。"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCORE_A = BASE_DIR / "打分表A.csv"
SCORE_B = BASE_DIR / "打分表B.csv"
FINAL_FILE = BASE_DIR / "score_final.csv"
SUMMARY_FILE = BASE_DIR / "score_summary.csv"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PROMPT_ORDER = ["base", "fewshot", "cot", "self_check"]
PROMPT_LABELS = {
    "base": "基础零样本",
    "fewshot": "少样本",
    "cot": "思维链",
    "self_check": "自我校验"
}


def find_column(headers, keyword):
    for h in headers:
        if keyword in h:
            return h
    return None


def parse_score(value, row_id, field_name):
    value = (value or "").strip()
    if value == "":
        return None
    try:
        score = float(value)
    except ValueError:
        raise SystemExit(f"第 {row_id} 行的{field_name}不是数字：{value}")
    if score < 0 or score > 5:
        raise SystemExit(f"第 {row_id} 行的{field_name}超出 0-5 范围：{score}")
    return score


def read_score_file(path, evaluator):
    if not path.exists():
        print(f"提示：未找到 {path.name}，将只使用另一份打分表。")
        return {}

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        col_id = find_column(headers, "编号")
        col_q = find_column(headers, "题目")
        col_type = find_column(headers, "提示词类型")
        col_name = find_column(headers, "提示词名称")
        col_output = find_column(headers, "模型回答")
        col_acc = find_column(headers, "准确性")
        col_comp = find_column(headers, "完整性")
        col_clarity = find_column(headers, "清晰度")
        col_comment = find_column(headers, "评语")

        missing = [name for name, col in [
            ("编号", col_id), ("提示词类型", col_type), ("准确性", col_acc),
            ("完整性", col_comp), ("清晰度", col_clarity)
        ] if not col]
        if missing:
            raise SystemExit(f"{path.name} 缺少列：{', '.join(missing)}")

        result = {}
        for row in reader:
            key = (row.get(col_id, "").strip(), row.get(col_type, "").strip())
            acc = parse_score(row.get(col_acc), key, "准确性")
            comp = parse_score(row.get(col_comp), key, "完整性")
            clarity = parse_score(row.get(col_clarity), key, "清晰度")
            result[key] = {
                "id": key[0],
                "question": row.get(col_q, "").strip() if col_q else "",
                "prompt_type": key[1],
                "prompt_name": row.get(col_name, "").strip() if col_name else PROMPT_LABELS.get(key[1], key[1]),
                "output": row.get(col_output, "").strip() if col_output else "",
                "acc": acc,
                "comp": comp,
                "clarity": clarity,
                "comment": row.get(col_comment, "").strip() if col_comment else ""
            }
        print(f"已读取 {path.name}：{len(result)} 条。")
        return result


def average_values(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def main():
    score_a = read_score_file(SCORE_A, "A")
    score_b = read_score_file(SCORE_B, "B")

    if not score_a and not score_b:
        raise SystemExit("没有找到打分数据，请先填写打分表A.csv或打分表B.csv。")

    all_keys = sorted(set(score_a) | set(score_b), key=lambda x: (x[0], PROMPT_ORDER.index(x[1]) if x[1] in PROMPT_ORDER else 99))
    final_rows = []

    for key in all_keys:
        a = score_a.get(key)
        b = score_b.get(key)
        base = a or b

        acc = average_values([a["acc"] if a else None, b["acc"] if b else None])
        comp = average_values([a["comp"] if a else None, b["comp"] if b else None])
        clarity = average_values([a["clarity"] if a else None, b["clarity"] if b else None])

        if acc is None or comp is None or clarity is None:
            print(f"跳过未完成打分的记录：{key}")
            continue

        total = acc + comp + clarity
        final_rows.append({
            "id": base["id"],
            "question": base["question"],
            "prompt_type": base["prompt_type"],
            "prompt_name": base["prompt_name"],
            "accuracy": round(acc, 3),
            "completeness": round(comp, 3),
            "clarity": round(clarity, 3),
            "total_score": round(total, 3),
            "comment_A": a["comment"] if a else "",
            "comment_B": b["comment"] if b else ""
        })

    if not final_rows:
        raise SystemExit("没有可统计的完整打分记录，请检查三个维度是否都填了分数。")

    final_fields = [
        "id", "question", "prompt_type", "prompt_name", "accuracy",
        "completeness", "clarity", "total_score", "comment_A", "comment_B"
    ]
    with FINAL_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=final_fields)
        writer.writeheader()
        writer.writerows(final_rows)

    groups = defaultdict(list)
    for row in final_rows:
        groups[row["prompt_type"]].append(row)

    summary_rows = []
    summary = {}
    for ptype in PROMPT_ORDER:
        rows = groups.get(ptype, [])
        if not rows:
            continue
        item = {
            "prompt_type": ptype,
            "prompt_name": PROMPT_LABELS.get(ptype, ptype),
            "sample_count": len(rows),
            "accuracy": average_values([r["accuracy"] for r in rows]),
            "completeness": average_values([r["completeness"] for r in rows]),
            "clarity": average_values([r["clarity"] for r in rows]),
            "total_score": average_values([r["total_score"] for r in rows])
        }
        summary[ptype] = item
        summary_rows.append({
            "提示词类型": item["prompt_name"],
            "样本数": item["sample_count"],
            "准确性均分(0-5)": round(item["accuracy"], 3),
            "完整性均分(0-5)": round(item["completeness"], 3),
            "清晰度均分(0-5)": round(item["clarity"], 3),
            "总分均分(0-15)": round(item["total_score"], 3)
        })

    with SUMMARY_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    print("\n统计结果：")
    for row in summary_rows:
        print(row)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Arial Unicode MS"]
        plt.rcParams["axes.unicode_minus"] = False

        labels = [PROMPT_LABELS[p] for p in PROMPT_ORDER if p in summary]
        totals = [summary[p]["total_score"] for p in PROMPT_ORDER if p in summary]
        colors = ["#9AA5B1", "#6EA8FE", "#51CF66", "#FF922B"]

        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.bar(labels, totals, color=colors[:len(labels)])
        ax.set_ylim(0, 15)
        ax.set_ylabel("平均总分（0-15）")
        ax.set_title("四种提示词策略回答质量对比")
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2,
                    f"{bar.get_height():.2f}", ha="center", va="bottom", fontsize=11)
        plt.tight_layout()
        plt.savefig(BASE_DIR / "prompt_compare.png", dpi=300)
        plt.close(fig)

        acc = [summary[p]["accuracy"] for p in PROMPT_ORDER if p in summary]
        comp = [summary[p]["completeness"] for p in PROMPT_ORDER if p in summary]
        clarity = [summary[p]["clarity"] for p in PROMPT_ORDER if p in summary]
        x = list(range(len(labels)))
        width = 0.25

        fig, ax = plt.subplots(figsize=(9, 5.2))
        ax.bar([i - width for i in x], acc, width, label="准确性", color="#4C6EF5")
        ax.bar(x, comp, width, label="完整性", color="#37B24D")
        ax.bar([i + width for i in x], clarity, width, label="清晰度", color="#F08C00")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylim(0, 5)
        ax.set_ylabel("平均得分（0-5）")
        ax.set_title("四种提示词策略各维度得分对比")
        ax.legend()
        plt.tight_layout()
        plt.savefig(BASE_DIR / "prompt_dimensions.png", dpi=300)
        plt.close(fig)

        print("\n图表已生成：prompt_compare.png、prompt_dimensions.png")
    except ImportError:
        print("\n未安装 matplotlib，统计表已生成。如需图表，请运行：python -m pip install matplotlib")

    print(f"最终打分明细：{FINAL_FILE}")
    print(f"汇总统计表：{SUMMARY_FILE}")


if __name__ == "__main__":
    main()
