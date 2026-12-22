"""Review queue only. Never send a script, filename or voice to external providers."""
from pathlib import Path
from chatgpt_v4_commons import search_images, download_image
from chatgpt_stage3_sources import stock_search, download_stock
from chatgpt_v5_director import ROOT
from chatgpt_v5_media import digest, atomic_json

QUERIES=("roller shutter","flood barrier","industrial building","metal factory")
SOURCES={"Pixabay":"https://pixabay.com/service/license-summary/",
         "Pexels":"https://www.pexels.com/license/"}


def collect(query, keys):
    if query not in QUERIES:
        raise ValueError("僅可搜尋公開清單")
    attempts=[]
    for provider in ("Wikimedia Commons","Pixabay","Pexels"):
        if provider in SOURCES and not keys.get(provider):
            continue
        try:
            rows=search_images(query) if provider not in SOURCES else stock_search(provider,keys[provider],query)
            for row in rows[:3]:
                try:
                    if provider in SOURCES:
                        name,data=download_stock(row)
                    else:
                        name,data="commons.jpg",download_image(row)
                    folder=ROOT/"review"
                    folder.mkdir(exist_ok=True)
                    path=folder/(digest(data)+Path(name).suffix)
                    if not path.exists():
                        path.write_bytes(data)
                    record=dict(provider=provider,page=row["page"],author=row.get("author",row.get("credit","")),
                                license=row.get("license",provider),terms=row.get("license_url",SOURCES.get(provider)),
                                sha256=digest(data),status="待逐項審核，未加入成品",attempts=attempts)
                    atomic_json(path.with_suffix(".json"),record)
                    return path,record
                except Exception as exc:
                    attempts.append([provider,type(exc).__name__])
        except Exception as exc:
            attempts.append([provider,type(exc).__name__])
    raise ValueError("沒有可用素材，保留本機素材優先。"+str(attempts))
