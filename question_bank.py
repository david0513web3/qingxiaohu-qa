"""Curated source index. Index terms guide retrieval, while original text remains evidence."""

import hashlib
import json
import re
from dataclasses import replace


def load_bank(path):
    bank = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(bank, dict) or bank.get("schema") != 1
        or not isinstance(bank.get("cases"), list) or not bank["cases"]
        or not isinstance(bank.get("holdout_ids"), list)
        or not isinstance(bank.get("holdout_answer_hashes"), list)
    ):
        raise ValueError("问答库数据格式无效")
    cards = {}
    ids = set()
    for card in bank["cases"]:
        if not isinstance(card, dict) or not all(
            isinstance(card.get(key), str) and card[key].strip()
            for key in ("case_id", "kind", "source_id", "url", "date", "question", "quote", "condition", "group")
        ):
            raise ValueError("问答库卡片缺字段")
        tags = card.get("tags")
        if (
            card["kind"] not in {"history", "note", "video"}
            or not re.fullmatch(r"[0-9]+", card["source_id"])
            or not isinstance(tags, list) or not tags
            or any(not isinstance(tag, str) or not tag.strip() for tag in tags)
        ):
            raise ValueError("问答库卡片来源或检索词无效")
        source = (card["kind"], card["url"])
        if source in cards or card["case_id"] in ids or card["source_id"] in bank["holdout_ids"]:
            raise ValueError("问答库有重复或盲评混入")
        cards[source] = card
        ids.add(card["case_id"])
    holdout_ids = set(bank["holdout_ids"])
    holdout_hashes = set(bank["holdout_answer_hashes"])
    if len(holdout_ids) != len(bank["holdout_ids"]) or len(holdout_ids) != len(holdout_hashes):
        raise ValueError("盲评 ID 与原答指纹数量不一致")
    if not all(isinstance(i, str) and re.fullmatch(r"[0-9]+", i) for i in holdout_ids):
        raise ValueError("盲评 ID 无效")
    if not all(isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h) for h in holdout_hashes):
        raise ValueError("盲评原答指纹无效")
    return cards, holdout_ids, holdout_hashes


def is_holdout(source_id, body, ids, hashes):
    return source_id in ids or hashlib.sha256(body.strip().encode()).hexdigest() in hashes


def enrich_corpus(materials, bank):
    cards, excluded, digests = bank
    active = set()
    result = []
    removed = 0
    for source in materials:
        source_id = source.url.rsplit("/", 1)[-1]
        if is_holdout(source_id, source.text, excluded, digests):
            removed += 1
            continue
        card = cards.get((source.kind, source.url))
        if card and card["source_id"] == source_id and card["date"] == source.date and card["quote"] in source.text:
            source = replace(source, bank_card=card)
            active.add(card["case_id"])
        result.append(source)
    stale = sorted(card["case_id"] for card in cards.values() if card["case_id"] not in active)
    return result, {"active_cases": len(active), "excluded_answers": removed, "stale_cases": stale}
