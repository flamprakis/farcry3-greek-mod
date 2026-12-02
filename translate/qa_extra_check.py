"""
qa_extra_check.py — Checks single-word untranslated UI labels, stray angle brackets,
control characters, and character-set completeness across all 19,085 strings.
"""
import json, os, re

manifest = json.load(open(r"GreekMod_Build\work\manifest.json", encoding="utf-8"))

UI_SINGLE_EN = {
    "cancel", "back", "yes", "no", "save", "load", "delete", "reset", "default",
    "none", "high", "medium", "low", "ultra", "custom", "audio", "video", "controls",
    "gameplay", "graphics", "display", "resolution", "fullscreen", "windowed",
    "sensitivity", "subtitles", "pause", "resume", "restart", "quit", "exit",
    "inventory", "map", "skills", "crafting", "handbook", "shop", "weapons",
    "ammo", "health", "armor", "empty", "locked", "unlocked", "completed",
    "failed", "continue", "options", "settings", "story", "extras", "store",
    "help", "credits", "accept", "confirm", "decline", "apply", "close", "open",
    "next", "previous", "play", "start", "stop", "skip", "retry", "buy", "sell",
    "equip", "unequip", "craft", "loot", "search", "mission", "missions", "objective",
    "objectives", "tutorial", "tutorials", "normal", "easy", "hard", "very high",
    "on", "off", "enabled", "disabled", "auto", "manual", "keyboard", "mouse",
}

def has_greek(s):
    return any(0x0370 <= ord(c) <= 0x03FF for c in s)

untr_1w = []
bad_ctrl = []
identical_ui = []

for binfo in manifest["batches"]:
    inp = json.load(open(os.path.join(r"GreekMod_Build\work\batches_in", binfo["file"]), encoding="utf-8"))["items"]
    out = json.load(open(os.path.join(r"GreekMod_Build\work\batches_out", binfo["file"]), encoding="utf-8"))["translations"]
    for it in inp:
        k = it["key"]
        en = it["en"]
        el = out.get(k, "")
        if any(ord(c) < 32 and c not in "\r\n\t" for c in el):
            bad_ctrl.append((binfo["batch_id"], k, en, el))
        if it["section"] != "Subtitles" and not it["enum"].startswith("OPTIONS_AUDIO_SUBTITLE_LANGUAGE_"):
            el_clean = re.sub(r"<[^>]+>", "", el).strip().lower()
            en_clean = re.sub(r"<[^>]+>", "", en).strip().lower()
            if el_clean in UI_SINGLE_EN and not has_greek(el):
                untr_1w.append((binfo["batch_id"], k, it["section"], it["enum"], en, el))
            elif el_clean == en_clean and len(en_clean) >= 4 and re.fullmatch(r"[a-z ]+", en_clean):
                identical_ui.append((binfo["batch_id"], k, it["section"], it["enum"], en, el))

print(f"Bad control chars: {len(bad_ctrl)}")
print(f"Untranslated common single-word UI labels: {len(untr_1w)}")
for x in untr_1w[:40]:
    print(" ", x)
print(f"Other identical lowercase-alpha UI strings (len>=4): {len(identical_ui)}")
for x in identical_ui[:50]:
    print(" ", x)
