from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
from urllib import request

from app.config import PolicyConfig, RuntimeConfig
from app.schemas import SourceRecord


def load_prompt(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _openai_chat(prompt: str, payload: dict, runtime: RuntimeConfig) -> Optional[str]:
    if not runtime.openai_api_key:
        return None

    body = {
        "model": runtime.openai_model,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        "temperature": 0,
    }

    req = request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {runtime.openai_api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


def generate_clue(
    record: SourceRecord,
    policy: PolicyConfig,
    runtime: RuntimeConfig,
    prompt_path: str = "prompts/generator_prompt.txt",
) -> tuple[str, str, dict]:
    prompt = load_prompt(prompt_path)
    payload = {
        "answer": record.answer,
        "category": record.category,
        "source_id": record.source_id,
        "source_fact": record.source_fact,
        "constraints": "no guessing, no external facts, reject uncertainty",
    }

    if policy.mock_mode:
        raw = json.dumps({"clue": f"{record.category.title()} from approved source record {record.source_id}"})
        return f"{record.category.title()} from approved source record {record.source_id}", raw, payload

    if not policy.dry_run:
        generated = _openai_chat(prompt, payload, runtime)
        if generated:
            return generated.splitlines()[0].strip()[: policy.max_clue_length], generated, payload

    fallback = f"Approved source states: {record.source_fact}"[: policy.max_clue_length]
    return fallback, "DRY_RUN_FALLBACK", payload
