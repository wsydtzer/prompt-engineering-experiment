# -*- coding: utf-8 -*-
"""
大模型提示词工程对比实验：批量调用智谱 GLM API。
只需要把 API Key 粘贴到 api_key.txt，然后运行本脚本。
"""

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
QUESTION_FILE = BASE_DIR / "test_questions.csv"
OUTPUT_FILE = BASE_DIR / "result_raw.csv"
KEY_FILE = BASE_DIR / "api_key.txt"
ENV_FILE = BASE_DIR / ".env"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def load_config():
    api_key = os.getenv("BIGMODEL_API_KEY") or os.getenv("API_KEY")
    base_url = os.getenv("BASE_URL", "https://open.bigmodel.cn/api/paas/v4")
    model = os.getenv("MODEL", "glm-4.7-flash")

    if KEY_FILE.exists():
        for line in KEY_FILE.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                api_key = line
                break

    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key == "API_KEY" and not api_key:
                api_key = value
            if key == "BASE_URL":
                base_url = value
            if key == "MODEL":
                model = value

    if not api_key or "请把" in api_key or "粘贴" in api_key:
        raise SystemExit("请先打开 api_key.txt，把你的 API Key 粘贴进去并保存。")

    return api_key.strip(), base_url.rstrip("/"), model.strip()


PROMPT_TEMPLATES = {
    "base": {
        "name": "基础零样本提示词",
        "template": "你是人工智能课程助教，请回答下面的问题。要求回答准确、简洁、重点清楚。\n问题：{question}"
    },
    "fewshot": {
        "name": "少样本提示词",
        "template": """你是人工智能课程助教。请参照下面两个示例的回答风格，回答新的问题。回答要准确、分点、适合课程作业。

示例1：
问：什么是监督学习？
答：监督学习使用带有标签的训练数据学习输入到输出的映射，常见任务包括分类和回归。

示例2：
问：什么是混淆矩阵？
答：混淆矩阵用于统计分类模型预测结果与真实标签之间的对应情况，可进一步计算准确率、精确率和召回率。

现在请回答：
问题：{question}"""
    },
    "cot": {
        "name": "思维链提示词",
        "template": """你是人工智能课程助教。回答问题前，请先在内部进行简短分析，梳理相关概念和逻辑，然后给出最终答案。
最终答案要求准确、完整、条理清晰。

问题：{question}"""
    },
    "self_check": {
        "name": "自我校验提示词",
        "template": """你是人工智能课程助教。请先给出问题的答案，然后检查答案中是否存在事实错误、遗漏要点或表述不清的地方，最后输出修正后的最终答案。
最终答案要求准确、完整、条理清晰。

问题：{question}"""
    }
}


def read_questions():
    if not QUESTION_FILE.exists():
        raise SystemExit(f"找不到题目文件：{QUESTION_FILE}")

    with QUESTION_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise SystemExit("test_questions.csv 里没有题目。")

    return rows


def load_done_keys():
    done = set()
    if not OUTPUT_FILE.exists():
        return done

    with OUTPUT_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "success" and row.get("output", "").strip():
                done.add((row.get("id"), row.get("prompt_type")))
    return done


def call_llm(api_key, base_url, model, prompt):
    url = base_url + "/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 1200
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    last_error = ""
    for attempt in range(3):
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + api_key
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            output = body["choices"][0]["message"]["content"].strip()
            usage = body.get("usage", {})
            return output, usage, ""
        except urllib.error.HTTPError as e:
            error_text = e.read().decode("utf-8", errors="ignore")
            last_error = f"HTTP {e.code}: {error_text[:600]}"
            if e.code in (400, 401, 403, 404):
                return "", {}, last_error
            time.sleep(5 * (attempt + 1))
        except Exception as e:
            last_error = repr(e)
            time.sleep(5 * (attempt + 1))

    return "", {}, last_error


def main():
    api_key, base_url, model = load_config()
    questions = read_questions()
    done_keys = load_done_keys()

    fieldnames = [
        "id", "question", "standard_answer", "prompt_type", "prompt_name",
        "model", "output", "status", "error", "prompt_tokens",
        "completion_tokens", "total_tokens"
    ]

    success_count = 0
    fail_count = 0
    total_tasks = len(questions) * len(PROMPT_TEMPLATES)

    print("=" * 60)
    print("大模型提示词工程对比实验")
    print(f"模型：{model}")
    print(f"题目数：{len(questions)}；提示词数：{len(PROMPT_TEMPLATES)}；总调用数：{total_tasks}")
    print("=" * 60)

    new_file = not OUTPUT_FILE.exists()
    with OUTPUT_FILE.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if new_file:
            writer.writeheader()

        task_index = 0
        for q in questions:
            qid = q.get("id", "").strip()
            question = q.get("question", "").strip()
            standard_answer = q.get("standard_answer", "").strip()

            for prompt_type, config in PROMPT_TEMPLATES.items():
                task_index += 1
                if (qid, prompt_type) in done_keys:
                    print(f"[{task_index}/{total_tasks}] 跳过已完成：{qid}-{prompt_type}")
                    continue

                prompt = config["template"].format(question=question)
                print(f"[{task_index}/{total_tasks}] 正在生成：题目{qid} / {config['name']}")

                output, usage, error = call_llm(api_key, base_url, model, prompt)
                status = "success" if output else "error"

                row = {
                    "id": qid,
                    "question": question,
                    "standard_answer": standard_answer,
                    "prompt_type": prompt_type,
                    "prompt_name": config["name"],
                    "model": model,
                    "output": output,
                    "status": status,
                    "error": error,
                    "prompt_tokens": usage.get("prompt_tokens", ""),
                    "completion_tokens": usage.get("completion_tokens", ""),
                    "total_tokens": usage.get("total_tokens", "")
                }
                writer.writerow(row)
                f.flush()

                if output:
                    success_count += 1
                    print("    完成。")
                else:
                    fail_count += 1
                    print("    失败：" + error)
                    if "HTTP 401" in error or "HTTP 403" in error or "HTTP 404" in error or "HTTP 400" in error:
                        print("请求被拒绝，已停止。请检查 API Key、模型名或账户额度。")
                        print("已成功的结果已经保存在 result_raw.csv，修正后重新运行本脚本会自动跳过已完成内容。")
                        return

                time.sleep(1.2)

    print("=" * 60)
    print(f"本次新完成：{success_count} 条；失败：{fail_count} 条。")
    print(f"原始结果已保存到：{OUTPUT_FILE}")
    print("下一步：双击运行 2_生成打分表.bat")
    print("=" * 60)


if __name__ == "__main__":
    main()
