"""Portable entry point for the Planet QA Workbench."""

import argparse
import json
import os
import re
import sqlite3
import subprocess
import time
from html import unescape
from pathlib import Path

from qa_pipeline import (VERSION, checked_workflow, draft_workflow, read_official, save_result)
from reply_boundary import record_failure
from triage import triage_posts


ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "planet-qa/config.json"
ID = re.compile(r"[0-9]{1,24}\Z")


def read_json(path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def local_path(parent, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("配置缺少有效的文件路径")
    return (parent / Path(value).expanduser()).resolve()


def read_topic(topic_id, config):
    ids = (topic_id, config.get("account_id"), config.get("group_id"), config.get("tag_id"))
    if not all(isinstance(item, str) and ID.fullmatch(item) for item in ids):
        raise ValueError("请填写本账号、星球、官方标签与原帖的数字 ID")
    if topic_id in config.get("excluded_topic_ids", []):
        raise ValueError("此主题是配置中排除的公告或展示帖")
    cli = str(Path(config.get("zsxq_cli", "zsxq-cli")).expanduser())

    def api(method, **params):
        if method not in {"get_self_info", "get_topic_info"}:
            raise ValueError("此适配器只提供读取")
        command = [cli, "api", "call", method, "--params", json.dumps(params)]
        run = subprocess.run(command, check=True, capture_output=True, timeout=30)
        result = json.loads(run.stdout)
        if not isinstance(result, dict) or result.get("success") is not True:
            raise ValueError("星球读取未得到成功回执")
        return result

    if str(api("get_self_info")["user"]["user_id"]) != config["account_id"]:
        raise ValueError("星球登录账号与配置不符")
    topic = api("get_topic_info", topic_id=topic_id)["topic"]
    if (str(topic["topic_id"]) != topic_id or str(topic["group"]["group_id"]) != config["group_id"]
            or topic["type"] != "talk"):
        raise ValueError("原帖不在配置的星球和普通主题范围")
    tag_id = config["tag_id"]
    marker = rf'<e\b(?=[^>]*\btype="hashtag")(?=[^>]*\bhid="{tag_id}")[^>]*>'
    body = topic.get("content") or ""
    if not re.search(marker, body + (topic.get("annotation") or "")):
        raise ValueError("原帖未核到配置的官方平台标签")
    text = unescape(re.sub(marker, "", body)).strip()
    if not text:
        raise ValueError("原帖正文为空")
    return {"group_id": config["group_id"], "topic_id": topic_id, "text": text}


def demo():
    question = "拍木工短视频不知道选什么题，该先看哪里？"
    answer = "先找顾客反复问的一个问题，用实物拍一条短片验证。"
    post = {"group_id": "100", "topic_id": "101", "text": question}
    triage = {"status": "triaged", "next_stage": "direct_retrieval",
              "assessment": {"question_to_answer": question}}

    def fixture(prompt, raw, *_):
        from qa_pipeline import PLAN, SELECT, DRAFT, REVIEW
        payload = json.loads(raw)
        if prompt == PLAN:
            return {"source": "creator", "terms": ["木工", "顾客", "选题"]}, "demo"
        if prompt == SELECT:
            key = next(key for key, item in payload["candidates"].items() if answer in item["text"])
            return {"coverage": "direct", "selected": [
                {"id": key, "quote": answer, "applies": "验证一个真实需求"}
            ]}, "demo"
        if prompt == DRAFT:
            return {"reply": answer, "claims": [
                {"text": answer, "evidence_ids": list(payload["evidence"])}
            ]}, "demo"
        if prompt == REVIEW:
            return {"pass": True, "issues": []}, "demo"
        raise ValueError("演示阶段不匹配")

    result = draft_workflow(post, triage, None, ROOT / "examples/materials.json", [], "demo", ask=fixture,
                           question_bank=ROOT / "examples/question-bank.json")
    if result["status"] != "ready_for_human_review":
        raise ValueError("本机演示没有完成")
    print(json.dumps({"version": VERSION, "mode": "离线虚构演示", "status": result["status"],
                      "draft": result["draft"]["reply"]}, ensure_ascii=False, indent=2))


def check(config, topic, diagnosis):
    settings = read_json(config)
    model = settings.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("请在本地配置模型名称与端点")
    os.environ["PLANET_QA_MODEL_ENDPOINT"] = settings.get("endpoint", "")
    post = read_topic(topic, settings)
    work = local_path(config.parent, settings.get("state_dir", "state"))
    work.mkdir(parents=True, mode=0o700, exist_ok=True)
    materials = local_path(config.parent, settings.get("materials", "materials.json"))
    bank = local_path(config.parent, settings["question_bank"]) if settings.get("question_bank") else None
    sources = local_path(config.parent, settings["official_evidence"]) if settings.get("official_evidence") else None

    def draft():
        with sqlite3.connect(work / "triage.sqlite") as db:
            triage = next(triage_posts(db, [post], model))
        return draft_workflow(post, triage, diagnosis, materials, read_official(sources), model,
                              question_bank=bank)

    result = checked_workflow(post, diagnosis, model, draft)
    output = work / f'{topic}-{os.getpid()}-{time.time_ns()}.json'
    record_failure(work / "failures.jsonl", result)
    save_result(output, result)
    print(json.dumps({"status": result["status"], "result": str(output)}, ensure_ascii=False))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="在本机离线体验虚构样题")
    init = commands.add_parser("init", help="创建本机空配置和授权材料文件")
    init.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run = commands.add_parser("run", help="只读核对一个原帖并生成待审记录")
    run.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run.add_argument("--topic", required=True)
    run.add_argument("--diagnosis", help="人工确认的深度题定题")
    args = parser.parse_args()

    try:
        if args.command == "demo":
            demo()
        elif args.command == "init":
            config = args.config.expanduser()
            config.parent.mkdir(parents=True, exist_ok=True)
            if not config.exists():
                with config.open("x", encoding="utf-8") as f:
                    f.write((ROOT / "examples/config.example.json").read_text(encoding="utf-8"))
            materials = config.parent / "materials.json"
            if not materials.exists():
                with materials.open("x", encoding="utf-8") as f:
                    f.write("[]\n")
            print(config)
        else:
            check(args.config.expanduser(), args.topic, args.diagnosis)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError, sqlite3.Error) as exc:
        ordinary = type(exc) is ValueError and not isinstance(exc, json.JSONDecodeError)
        parser.exit(2, (str(exc) if ordinary else "本机输入、权限或依赖发生错误，请检查配置后重试。") + "\n")


if __name__ == "__main__":
    main()
