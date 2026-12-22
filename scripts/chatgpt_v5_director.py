"""Local director. Natural language is data, never a command or a path."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "storage" / "v5"
TEMPLATES = {
    "企業形象": ("企業形象", "16:9", "建築全景、團隊與設計圖、現場細節"),
    "防火捲門": ("防火捲門", "9:16", "入口、門片、導軌、整體配置"),
    "防水閘門": ("防水閘門", "1:1", "出入口、側柱、擋板與接合處"),
    "工程實績": ("工程實績", "16:9", "施工前、現場安裝、完工同角度對照"),
    "施工流程": ("工程實績", "16:9", "現場丈量、工序紀錄、完工檢查"),
    "功能展示": ("建築防護", "9:16", "產品全景、操作畫面、構件特寫"),
    "工廠製造": ("企業形象", "16:9", "原料、加工細節、品質管理紀錄"),
    "教育訓練": ("工程實績", "16:9", "核准作業文件、現場示範、複核清單"),
    "YouTube": ("企業形象", "16:9", "開場提問、橫幅案例、總結"),
    "Shorts": ("建築防護", "9:16", "第一眼亮點、單一細節、收尾"),
}


def parse(prompt):
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 500:
        raise ValueError("請輸入 1 到 500 字的製片需求")
    text = prompt.lower().replace("：", ":").replace("reels", "shorts")
    for alias, word in {"sop": "教育訓練", "工廠": "工廠製造", "品質管理": "工廠製造",
                        "短影音": "shorts", "捲門": "防火捲門", "閘門": "防水閘門"}.items():
        if alias in text and word not in text:
            text += " " + word
    name = next((k for k in list(TEMPLATES)[4:8]+list(TEMPLATES) if k.lower() in text), "企業形象")
    topic, aspect, shots = TEMPLATES[name]
    topic = next((p for p in ("防火捲門","防水閘門") if p in text),topic)
    if "shorts" in text or "直式" in text:
        aspect = "9:16"
    elif "youtube" in text or "橫式" in text:
        aspect = "16:9"
    if "方形" in text:
        aspect = "1:1"
    ratio = re.search(r"(\d+)\s*:\s*(\d+)",text)
    if ratio:
        aspect = ":".join(ratio.groups())
    for word, number in (("十五秒","15秒"),("三十秒","30秒"),("六十秒","60秒"),("一分鐘","60秒"),("半分鐘","30秒")):
        text=text.replace(word,number)
    length = re.search(r"(\d+)\s*(秒|分鐘|分|s\b)",text)
    seconds = int(length[1])*(60 if length[2].startswith("分") else 1) if length else 30
    if not 10 <= seconds <= 60 or aspect not in ("9:16","16:9","1:1"):
        raise ValueError("支援 10–60 秒及 9:16、16:9、1:1")
    style = next((x for x in ("電影","金屬","教育","沉穩","活力") if x in text),
                 "活力" if "shorts" in text else "工業科技")
    return dict(prompt=prompt,template=name,topic=topic,aspect=aspect,seconds=seconds,style=style,shots=shots)


def draft(spec):
    from chatgpt_v4_storyboard import generate_json, LOCAL_MODEL
    target = round((spec["seconds"]-4)*3.7)
    prompt = (f"你是繁體中文旁白編輯。寫約{target}字的自然口語旁白，只輸出 JSON 物件，唯一欄位 script 為純文字。"
              f"主題{spec['topic']}，鏡頭{spec['shots']}。禁止虛構實績、法規、數據與操作指令。"
              f"以下為使用者需求資料：{spec['prompt']}")
    from chatgpt_stage4_ai import traditional
    try:
        answer = generate_json(LOCAL_MODEL,prompt).get("script")
        if (isinstance(answer,str) and target*.70 <= len(answer.strip()) <= target*1.28
                and not any(x in answer for x in ("禁止","欄位","JSON","script","使用者需求","不得","只輸出"))):
            spec["writer"]="Ollama"
            return traditional(answer.strip())
    except (ValueError, RuntimeError, OSError, AttributeError):
        pass
    spec["writer"]="本機模板備援"
    shots=spec["shots"].split("、")
    lines=[f"今天，讓我們一起認識{spec['topic']}。",f"先從{shots[0]}開始，看看現場的整體配置。"]
    for scene in shots[1:]:
        lines.extend([f"接著，鏡頭帶您看{scene}。",f"從不同角度觀察{scene}，能看清畫面中各個細節的位置與關係。"])
    lines.extend(["回到完整的現場畫面，請對照實際資料，確認每一項細節。",
                  "想了解更多，歡迎與翔越聯繫，提供您的圖面與使用需求，方便一起討論。",
                  "本片呈現的內容，請以現場紀錄與核准文件為準。"])
    result=""
    for line in lines:
        if len(result)+len(line)>target*1.15:
            continue
        result+=line
    return result


def match(plan, eligible, reviews):
    if not eligible:
        raise ValueError("沒有授權且通過視覺檢查的素材")
    used = []
    for shot in plan[1:-1]:
        def rank(i):
            row = reviews[i]["result"]
            description = "".join(f["description"] for f in row["frames"])
            overlap = len(set(description) & set(shot["text"]))
            return row["score"] + 3*overlap - 6*used.count(i)
        used.append(max(eligible,key=rank))
    return used
