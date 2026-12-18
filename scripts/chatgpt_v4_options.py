"""Local-only decisions for integrated enterprise renders."""
import math
import re
import subprocess


def choose_encoder(available, duration, auto):
    if not available:
        return "libx264", "未啟用或硬體探測未通過"
    if auto:
        if duration <= 9:
            return "libx264", "短片優先 CPU，避免硬體啟動成本"
        try:
            output = subprocess.check_output(
                ["nvidia-smi", "-i", "0", "--query-gpu=utilization.encoder,memory.free",
                 "--format=csv,noheader,nounits"], timeout=4, text=True)
            load, free = map(int, output.split(","))
            if load >= 85 or free < 768:
                return "libx264", "硬體編碼忙碌或顯存不足"
        except (OSError, ValueError, subprocess.SubprocessError):
            return "libx264", "無法取得 GPU 負載"
    return "h264_nvenc", "硬體編碼可用"


def word_groups(rows, limit):
    """Keep real Whisper boundaries. Fall back for incomplete alignments."""
    groups = []
    previous = 0
    for row in rows:
        words = row.get("words") or []
        if not words or "".join(w["text"] for w in words).strip() != row["text"].strip():
            return []
        current = []
        for i,w in enumerate(words):
            a, b, text = w["start"], w["end"], w["text"]
            if not math.isfinite(a+b) or a < previous or b <= a or not text:
                return []
            # Allow a short tail to stay with its phrase (e.g. 測試、正常).
            tail = "".join(item["text"] for item in words[i:i+4])
            short_end = len(tail) <= 3 or any(c in "，。！？、；,.!?;" for c in tail[:3])
            overflow = sum(len(x["text"]) for x in current)+len(text)>limit
            if current and (a-previous >= .35 or (overflow and not short_end)
                            or current[-1]["text"].endswith(tuple("，。！？、；,.!?;"))):
                groups.append(current)
                current = []
            current.append(w)
            previous = b
        groups.append(current)
    return [dict(start=g[0]["start"], end=g[-1]["end"],
                 text="".join(w["text"] for w in g).strip(), words=g) for g in groups]


def apply_script(groups, script):
    """Use approved Han text only for close, one-to-one character matches."""
    def letters(text):
        return re.sub(r"[^\w]", "", text)

    reference = letters(script)
    heard = letters("".join(g["text"] for g in groups))
    if not re.fullmatch(r"[\u3400-\u9fff]+", reference) or len(reference) != len(heard):
        return False
    if sum(a != b for a,b in zip(reference,heard)) > len(reference) // 10:
        return False
    chars = iter(reference)
    for group in groups:
        for word in group["words"]:
            word["text"] = re.sub(r"\w", lambda _: next(chars), word["text"])
        group["text"] = "".join(w["text"] for w in group["words"]).strip()
    return True


def classify_rows(rows, batch, predict, intents):
    expected = {r["scene"] for r in rows}
    mapping = {}
    entries = batch.get("scenes") if isinstance(batch,dict) else None
    for item in entries if isinstance(entries,list) else []:
        if not isinstance(item,dict):
            break
        key, label = item.get("scene"), item.get("intent")
        if type(key) is not int or key in mapping or not isinstance(label,str) or label not in intents:
            break
        mapping[key] = label
    else:
        if set(mapping) == expected:
            return mapping
    # Never assign a batch with missing or shifted identifiers by position.
    mapping = {}
    for row in rows:
        answer = predict(row["text"])
        label = answer.get("intent") if isinstance(answer,dict) else None
        if not isinstance(label,str) or label not in intents:
            raise ValueError("AI 分鏡分類格式不符")
        mapping[row["scene"]] = label
    return mapping
