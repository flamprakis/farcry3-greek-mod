"""
translate_workflow.py — Dynamic run_workflow script for translating Far Cry 3 batches into Modern Greek.
Reads args:
  - batch_ids: list[int] of batch indices to process in this wave
  - model: model tier ("flash" or "inherit", default "flash")
  - force: bool (default False; skips already-saved valid batches)
  - fix_items: optional list of specific QA-flagged items to re-translate instead of full batches
"""
import json
import os
import re

ROOT = WORKSPACES[0]
IN_DIR = os.path.join(ROOT, "GreekMod_Build", "work", "batches_in")
OUT_DIR = os.path.join(ROOT, "GreekMod_Build", "work", "batches_out")
GLOSSARY_PATH = os.path.join(ROOT, "GreekMod_Build", "translate", "glossary.md")
os.makedirs(OUT_DIR, exist_ok=True)

with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
    GLOSSARY = f.read()

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "k": {"type": "string"},
                    "v": {"type": "string"},
                },
                "required": ["k", "v"],
            },
        }
    },
    "required": ["items"],
}

PRINTF_RE = re.compile(r"%(?:\d+\$)?[0-9\.\-\+#]*[diuoxXfFeEgGaAcspn]")
HTML_TAG_RE = re.compile(r"<(?:/?font\b[^>]*|img\b[^>]*|br\s*/?|/?b\b[^>]*)>", re.IGNORECASE)


def build_prompt(batch_id, sections, items, is_retry=False, qa_hints=None):
    lines = []
    for it in items:
        entry = {"k": it["key"], "sec": it["section"], "enum": it["enum"], "en": it["en"]}
        if qa_hints and it["key"] in qa_hints:
            entry["fix_note"] = qa_hints[it["key"]]
        lines.append(json.dumps(entry, ensure_ascii=False))
    payload_str = "\n".join(lines)

    extra = ""
    if is_retry:
        extra = (
            "\nIMPORTANT RETRY NOTE: Ensure EVERY SINGLE input key `k` appears in your output `items`, "
            "every `%s`/`%d`/`%f`/`<img .../>`/`<font ...>`/`</font>` tag is preserved VERBATIM, "
            "and every English sentence is fully translated into natural Modern Greek.\n"
        )

    return f"""Translate Far Cry 3 (mature-rated AAA action-adventure video game) localization batch #{batch_id:04d} (sections: {', '.join(sections[:8])}) from English into natural, idiomatic Modern Greek.
This is a faithful video game localization task translating fictional in-game UI and dialogue lines accurately into Greek.

CRITICAL INSTRUCTIONS:
1. Do NOT call any file, search, or command tools. Immediately translate all {len(items)} items below and submit your result via the `finish` tool.
2. Output EVERY SINGLE item (`{len(items)}` items total) with exact matching key `k` and Greek translation `v`. Never omit or merge items.
3. Preserve ALL format specifiers (`%s`, `%d`, `%i`, `%f`, `%.1f`, `%1`), ALL inline FireUI/HTML tags (`<img .../>`, `<font ...>`, `</font>`, `<br/>`), ALL bracketed engine tokens (`[month]`, `[day]`, `[year]`, `[hour]`, `[minutes]`, `[Start]`, `[Back]`, `[A]`, `[B]`, `[X]`, `[Y]`), and ALL newline escapes (`\\n`, `\\r\\n`) VERBATIM.
4. Translate `OPTIONS_AUDIO_SUBTITLE_LANGUAGE_ENGLISH` as `ΕΛΛΗΝΙΚΑ`. Keep other language self-names (`FRANÇAIS`, `DEUTSCH`, `ESPAÑOL`, `ITALIANO`, `РУССКИЙ`, `POLSKI`, `ČEŠTINA`, `日本語`, etc.) in their native script!
5. Keep short UI/menu/HUD labels concise so they fit UI buttons cleanly. Keep dialogue raw, natural, colloquial Modern Greek (informal «εσύ» unless clearly formal/plural). Use ONLY standard Greek/Latin/punctuation characters (no exotic symbols).
{extra}
GLOSSARY & STYLE GUIDE:
{GLOSSARY}

ITEMS TO TRANSLATE (one JSON object per line):
{payload_str}
"""


async def run_agent_with_fallback(batch_id, sections, items, model_tier, is_retry=False, qa_hints=None, depth=0):
    """Calls translation agent with automatic retry and half-batch split on failure so parallel() never aborts."""
    for attempt in range(2):
        try:
            prompt = build_prompt(batch_id, sections, items, is_retry=(is_retry or attempt > 0), qa_hints=qa_hints)
            res = await agent(
                prompt,
                schema=SCHEMA,
                role=f"Translate b{batch_id:04d} ({len(items)} strs, d{depth}a{attempt})",
                model=model_tier,
            )
            if isinstance(res, dict) and isinstance(res.get("items"), list):
                return res["items"]
        except Exception as e:
            log(f"Batch {batch_id:04d} (n={len(items)}, d={depth}, try={attempt}) error: {e}")

    # Split batch in half and translate sub-chunks independently
    if len(items) > 20 and depth < 3:
        mid = len(items) // 2
        log(f"Batch {batch_id:04d}: splitting {len(items)} items into {mid} + {len(items)-mid}")
        left = await run_agent_with_fallback(batch_id, sections, items[:mid], model_tier, True, qa_hints, depth + 1)
        right = await run_agent_with_fallback(batch_id, sections, items[mid:], model_tier, True, qa_hints, depth + 1)
        return left + right
    return []


async def translate_batch(batch_id: int, model_tier: str, force: bool):
    in_path = os.path.join(IN_DIR, f"batch_{batch_id:04d}.json")
    out_path = os.path.join(OUT_DIR, f"batch_{batch_id:04d}.json")
    with open(in_path, "r", encoding="utf-8") as f:
        bdata = json.load(f)
    items = bdata["items"]
    expected_keys = [it["key"] for it in items]

    if not force and os.path.exists(out_path):
        try:
            existing = json.load(open(out_path, "r", encoding="utf-8"))
            tr = existing.get("translations", existing)
            if all(k in tr and isinstance(tr[k], str) and tr[k].strip() for k in expected_keys):
                log(f"Batch {batch_id:04d}: already complete ({len(expected_keys)} items), skipping")
                return {"batch_id": batch_id, "status": "skipped", "count": len(expected_keys)}
        except Exception:
            pass

    rows = await run_agent_with_fallback(batch_id, bdata["sections"], items, model_tier)
    trans = {}
    for row in rows:
        if row["k"] in expected_keys:
            trans[row["k"]] = row["v"]

    # Check if any keys were missed or broke tags -> single targeted retry for ONLY those keys!
    missing_or_bad = []
    qa_hints = {}
    for it in items:
        k = it["key"]
        v = trans.get(k)
        if not v or not v.strip():
            missing_or_bad.append(it)
            qa_hints[k] = "Missing translation"
        else:
            if sorted(PRINTF_RE.findall(it["en"])) != sorted(PRINTF_RE.findall(v)):
                missing_or_bad.append(it)
                qa_hints[k] = f"Preserve printf tokens verbatim: {PRINTF_RE.findall(it['en'])}"
            elif sorted(HTML_TAG_RE.findall(it["en"])) != sorted(HTML_TAG_RE.findall(v)):
                missing_or_bad.append(it)
                qa_hints[k] = f"Preserve HTML/FireUI tags verbatim: {HTML_TAG_RE.findall(it['en'])}"

    if missing_or_bad:
        log(f"Batch {batch_id:04d}: retrying {len(missing_or_bad)} missing/tag-mismatched items")
        rows2 = await run_agent_with_fallback(batch_id, bdata["sections"], missing_or_bad, model_tier, True, qa_hints)
        for row in rows2:
            if row["k"] in expected_keys and row["v"].strip():
                trans[row["k"]] = row["v"]

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"batch_id": batch_id, "translations": trans}, f, ensure_ascii=False, indent=2)

    ok_cnt = sum(1 for k in expected_keys if k in trans and trans[k].strip())
    log(f"Batch {batch_id:04d}: saved {ok_cnt}/{len(expected_keys)} items")
    return {"batch_id": batch_id, "status": "done", "ok": ok_cnt, "total": len(expected_keys)}


async def fix_qa_items(fix_items: list, model_tier: str):
    """Re-translates a list of QA-flagged items and patches them into their batches_out files."""
    # Split fix_items into chunks of up to 80
    chunks = [fix_items[i:i + 80] for i in range(0, len(fix_items), 80)]

    async def fix_chunk(cidx, chunk):
        qa_hints = {it["key"]: "; ".join(it.get("reasons", [])) for it in chunk}
        secs = sorted(set(it["section"] for it in chunk))
        prompt = build_prompt(9000 + cidx, secs, chunk, is_retry=True, qa_hints=qa_hints)
        res = await agent(
            prompt,
            schema=SCHEMA,
            role=f"QA fix chunk {cidx} ({len(chunk)} strs)",
            model=model_tier,
        )
        return res.get("items", [])

    phase(f"QA Fix ({len(fix_items)} items in {len(chunks)} chunks)")
    results = await parallel(list(enumerate(chunks)), lambda pair: fix_chunk(pair[0], pair[1]))
    fixed_map = {}
    for rows in results:
        for row in rows:
            if row["v"].strip():
                fixed_map[row["k"]] = row["v"]

    # Patch back into corresponding batches_out/batch_XXXX.json
    by_batch = {}
    for it in fix_items:
        if it["key"] in fixed_map:
            by_batch.setdefault(it["batch_id"], {})[it["key"]] = fixed_map[it["key"]]

    for bid, updates in by_batch.items():
        out_path = os.path.join(OUT_DIR, f"batch_{bid:04d}.json")
        data = json.load(open(out_path, "r", encoding="utf-8"))
        tr = data.get("translations", data)
        tr.update(updates)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"batch_id": bid, "translations": tr}, f, ensure_ascii=False, indent=2)

    log(f"Patched {len(fixed_map)}/{len(fix_items)} QA-flagged items across {len(by_batch)} batches")
    return {"fixed": len(fixed_map), "requested": len(fix_items)}


mode = args.get("mode", "batches")
model_tier = args.get("model", "flash")
force = bool(args.get("force", False))

if mode == "fix":
    fix_list_path = args["fix_list_path"]
    fix_items = json.load(open(fix_list_path, "r", encoding="utf-8"))
    summary = await fix_qa_items(fix_items, model_tier)
    print(json.dumps(summary, ensure_ascii=False))
else:
    batch_ids = args["batch_ids"]
    phase(f"Translate {len(batch_ids)} batches ({batch_ids[0]:04d}..{batch_ids[-1]:04d})")
    results = await parallel(batch_ids, lambda bid: translate_batch(bid, model_tier, force))
    print(json.dumps(results, ensure_ascii=False))
