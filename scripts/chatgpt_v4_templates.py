"""Editable drafts. Use approved photos and verify every claim before production."""


def _template(topic, aspect, color, script, shots):
    return {
        "shots": shots,
        "task": {
            "topic": topic,
            "aspect": aspect,
            "script": script,
            "encoder_mode": "auto",
            "caption_style": {"animation": "word", "highlight_color": color, "keywords": ["翔越", topic]},
        },
    }


TEMPLATES = {
    "防火捲門": _template(
        "防火捲門", "9:16", "#FFAF68",
        "從建築開口看防火捲門。跟著翔越的鏡頭，先看門片排列，再看兩側導軌與收納位置。實際配置請依核准圖說確認。",
        "入口全景 → 門片與導軌特寫 → 整體配置。請核對產品型號。",
    ),
    "防水閘門": _template(
        "防水閘門", "1:1", "#65D8FB",
        "這道出入口，如何規劃防水閘門？翔越帶您從門檻、側柱到擋板，逐一看清構件的位置。歡迎提供現場尺寸，討論配置。",
        "出入口 → 側柱接合處 → 擋板全景。勿以示意畫面宣稱止水性能。",
    ),
    "企業形象": _template(
        "企業形象", "16:9", "#E8CC89",
        "從一張圖面，到建築現場。翔越邀您走近團隊，看每一道開口的尺度、選材與施工細節。歡迎與我們討論您的工程需求。",
        "已授權團隊照 → 去識別圖面 → 建築全貌。請確認肖像權。",
    ),
    "工程實績": _template(
        "工程實績", "16:9", "#98EACB",
        "翔越工程紀錄。從施工前的現場開始，對照安裝過程與完工畫面。鏡頭拉近，一起檢視收邊與接合細節。",
        "同案施工前 → 安裝細節 → 同角度完工照。請核對工序與業主授權。",
    ),
}
