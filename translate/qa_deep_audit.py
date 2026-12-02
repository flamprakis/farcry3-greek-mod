"""
qa_deep_audit.py — Deep audit of all QA errors, UI warnings, engine [Token] bindings,
unbalanced tags, and iconic menu/dialogue spot checks.
"""
import collections
import json
import os
import re

rep = json.load(open(r"GreekMod_Build\work\qa_report.json", encoding="utf-8"))

print("=== ALL NON-U+00B7 ERRORS ===")
non_dot = [e for e in rep["errors"] if e["reasons"] != ["MISSING_GLYPHS: U+00B7(·)"]]
print(f"Count: {len(non_dot)}")
for e in non_dot:
    print(f"  [b{e['batch_id']:04d}] {e['key']} ({e['section']} / {e['enum']}): {e['reasons']}")
    print(f"    EN: {e['en'][:140]!r}")
    print(f"    EL: {e['el'][:140]!r}")

print("\n=== ALL UI WARNINGS ===")
for w in rep["warnings"]:
    print(" ", w)

# Deep check 1: Engine bracket tokens [Token] in non-Subtitles sections!
manifest = json.load(open(r"GreekMod_Build\work\manifest.json", encoding="utf-8"))
token_re = re.compile(r"\[[A-Za-z0-9_\-\s]{1,28}\]")
broken_tokens = []
missing_vars = []
dollar_re = re.compile(r"\$[A-Za-z0-9_]+\$")
brace_re = re.compile(r"\{[A-Za-z0-9_]+\}")

for binfo in manifest["batches"]:
    inp = json.load(open(os.path.join(r"GreekMod_Build\work\batches_in", binfo["file"]), encoding="utf-8"))["items"]
    out = json.load(open(os.path.join(r"GreekMod_Build\work\batches_out", binfo["file"]), encoding="utf-8"))["translations"]
    for it in inp:
        k = it["key"]
        en = it["en"]
        el = out.get(k, "")
        # Check $VAR$ and {VAR} everywhere
        if collections.Counter(dollar_re.findall(en)) != collections.Counter(dollar_re.findall(el)):
            missing_vars.append((binfo["batch_id"], k, it["section"], it["enum"], "$VAR$", en, el))
        if collections.Counter(brace_re.findall(en)) != collections.Counter(brace_re.findall(el)):
            missing_vars.append((binfo["batch_id"], k, it["section"], it["enum"], "{VAR}", en, el))
        if it["section"] == "Subtitles":
            continue
        en_toks = token_re.findall(en)
        if not en_toks:
            continue
        missing = [t for t in en_toks if t not in el]
        if missing:
            broken_tokens.append((binfo["batch_id"], k, it["section"], it["enum"], missing, en, el))

print(f"\n=== $VAR$ / {{VAR}} MISMATCHES: {len(missing_vars)} ===")
for row in missing_vars[:30]:
    print(f"  [b{row[0]:04d}] {row[1]} ({row[2]} / {row[3]}) type={row[4]}")
    print(f"    EN: {row[5][:120]!r}")
    print(f"    EL: {row[6][:120]!r}")

print(f"\n=== NON-SUBTITLE [TOKEN] MISMATCHES: {len(broken_tokens)} ===")
for row in broken_tokens[:60]:
    print(f"  [b{row[0]:04d}] {row[1]} ({row[2]} / {row[3]}) missing={row[4]}")
    print(f"    EN: {row[5][:120]!r}")
    print(f"    EL: {row[6][:120]!r}")

# Deep check 2: Spot-check iconic Main Menu, Options, and Vaas insanity speech!
all_tr = {}
all_en = {}
for binfo in manifest["batches"]:
    inp = json.load(open(os.path.join(r"GreekMod_Build\work\batches_in", binfo["file"]), encoding="utf-8"))["items"]
    out = json.load(open(os.path.join(r"GreekMod_Build\work\batches_out", binfo["file"]), encoding="utf-8"))["translations"]
    for it in inp:
        all_en[it["key"]] = (it["enum"], it["en"])
    all_tr.update(out)

print("\n=== SPOT CHECK: KEY MENUS & ICONIC DIALOGUE ===")
for key in [
    "main:159971", "main:155492", "main:91489", "main:92596", "main:92597", "main:92598",
    "main:150446", "main:91553", "main:160492", "main:160506",
    "main:167883", "main:167893",
]:
    if key in all_en:
        print(f"  {key} [{all_en[key][0]}]: {all_en[key][1]!r} -> {all_tr.get(key)!r}")

# Find Vaas's definition of insanity lines!
print("\n=== SPOT CHECK: VAAS INSANITY MONOLOGUE ===")
for k, (enum, en) in all_en.items():
    if "definition of insanity" in en.lower():
        print(f"  {k}: {en!r}\n    -> {all_tr.get(k)!r}")
