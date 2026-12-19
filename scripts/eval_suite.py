#!/usr/bin/env python3
"""阶段 4 评测回归脚本：复用验收脚本的 T1–T5 用例与检查，汇总得分/成本/耗时并按版本落库。

对正在运行的服务发真实 HTTP 请求（会真实调用模型、产生费用）。用法：
  python3 scripts/eval_suite.py --all --approve --label baseline-v1
  python3 scripts/eval_suite.py --task T1 --task T4 --model deepseek:deepseek-flash --label flash-v1
  # 用管理员账号把结果写入 /api/evals（后台可在用量/评测页按版本对比）：
  EVAL_ADMIN_EMAIL=admin@example.com EVAL_ADMIN_PASSWORD=... python3 scripts/eval_suite.py --all --approve --record

检查项与产物校验完全复用 scripts/acceptance.py；失败案例的检查详情会写进 details。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acceptance  # noqa: E402
from acceptance import (  # noqa: E402
    FIXTURES,
    TASKS,
    Check,
    Client,
    _check_zip,
    _save_artifacts,
    run_turn,
)


def _login(client: Client, email: str, password: str) -> dict:
    body = json.dumps({"email": email, "password": password}).encode()
    req = urllib.request.Request(
        client.base_url + "/api/auth/login",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=client.timeout) as resp:
            client._save_cookie(resp.headers)
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        raise acceptance.HttpError(exc.code, exc.read().decode("utf-8", "replace")) from None


def _approve_all(tool_name: str, tool_input, approval_id: str):
    return True, None


def run_case(client: Client, task, model: str | None, out_dir: Path) -> dict:
    print(f"\n######## {task.key} · {task.title} ########")
    started = time.monotonic()
    conv = client.create_conversation()
    cid = conv["id"]
    if model:
        client.patch_json(f"/api/conversations/{cid}", {"model": model})
    for name in task.fixtures:
        client.upload(cid, FIXTURES / name)
    turn = run_turn(client, cid, task.prompt, decide=_approve_all)
    duration_ms = (time.monotonic() - started) * 1000
    outputs = client.files(cid, kind="output")
    artifacts: dict[str, bytes] = {}
    for item in outputs:
        try:
            artifacts[item["path"]] = client.download(item["id"])
        except Exception as exc:  # noqa: BLE001
            print(f"  下载 {item['path']} 失败：{exc}")
    checks = [Check("对话流没有 error 事件", not turn.errors, "; ".join(turn.errors)[:200])]
    checks += task.verify(artifacts, turn)
    zip_ok, zip_detail = _check_zip(client, cid, outputs)
    checks.append(Check("产物可打包下载（files.zip）", zip_ok, zip_detail))
    passed = all(check.ok for check in checks)
    acceptance.report(f"{task.key} {task.title}（会话 {cid}）", checks)
    usage = client.conversation(cid).get("usage", {})
    runs = client.get_json(f"/api/conversations/{cid}/runs")
    latest = runs[0] if runs else {}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    _save_artifacts(out_dir / f"{stamp}-{task.key}", cid, task.prompt, turn, artifacts)
    return {
        "id": task.key,
        "title": task.title,
        "conversation_id": cid,
        "passed": passed,
        "duration_ms": round(duration_ms, 1),
        "cost_usd": float(usage.get("cost_usd") or 0),
        "runs": int(usage.get("runs") or 0),
        "model": latest.get("model") or model,
        "prompt_version": latest.get("prompt_version") or "v1",
        "checks": [
            {"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="阶段 4 评测回归：T1–T5 跑分并按版本记录")
    parser.add_argument("--base-url", default=acceptance.DEFAULT_BASE_URL)
    parser.add_argument("--task", action="append", choices=sorted(TASKS))
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--model", default=None, help="覆盖会话模型（provider:model），用于对比不同模型")
    parser.add_argument("--label", default=None, help="本次评测标签，默认 <模型>-<时间>")
    parser.add_argument("--timeout", type=float, default=900.0)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--record", action="store_true", help="写入 /api/evals（需要管理员账号环境变量）")
    args = parser.parse_args(argv)

    keys = list(TASKS) if args.all else (args.task or [])
    if not keys:
        parser.error("请指定 --task 或 --all")
    out_dir = Path(args.out_dir) if args.out_dir else acceptance.DEFAULT_OUT_DIR / "evals"
    client = Client(args.base_url, timeout=args.timeout)
    try:
        client.get_json("/api/health")
    except Exception as exc:  # noqa: BLE001
        print(f"服务不可用：{exc}")
        return 2
    email = f"eval-{datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}@example.test"
    client.register(email, uuid.uuid4().hex, "评测用户")

    cases = [run_case(client, TASKS[key], args.model, out_dir) for key in keys]
    total = len(cases)
    passed = sum(1 for c in cases if c["passed"])
    score = passed / total if total else 0.0
    avg_cost = sum(c["cost_usd"] for c in cases) / total if total else 0.0
    avg_duration = sum(c["duration_ms"] for c in cases) / total if total else 0.0
    model = args.model or cases[0]["model"]
    prompt_version = cases[0]["prompt_version"]
    label = args.label or f"{model or 'default'}-{datetime.now():%Y%m%d-%H%M}"

    summary = {
        "label": label,
        "model": model,
        "prompt_version": prompt_version,
        "cases": total,
        "passed": passed,
        "score": round(score, 4),
        "avg_cost_usd": round(avg_cost, 6),
        "avg_duration_ms": round(avg_duration, 1),
        "details": {"cases": cases},
    }
    print("\n========== 评测汇总 ==========")
    print(
        f"  {label}：{passed}/{total} 通过（score {score:.2%}），"
        f"平均成本 ${avg_cost:.4f}，平均耗时 {avg_duration / 1000:.1f}s，"
        f"模型 {model}，提示词 {prompt_version}"
    )
    for c in cases:
        failed = [ch["name"] for ch in c["checks"] if not ch["ok"]]
        suffix = f" 失败项：{'、'.join(failed)}" if failed else ""
        print(f"  {'PASS' if c['passed'] else 'FAIL'}  {c['id']} {c['title']}{suffix}")

    if args.record:
        admin_email = os.environ.get("EVAL_ADMIN_EMAIL")
        admin_password = os.environ.get("EVAL_ADMIN_PASSWORD")
        if not admin_email or not admin_password:
            print("未设置 EVAL_ADMIN_EMAIL / EVAL_ADMIN_PASSWORD，跳过写入 /api/evals")
        else:
            _login(client, admin_email, admin_password)
            recorded = client.post_json("/api/evals", summary)
            print(f"已写入评测记录：{recorded.get('id')}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
