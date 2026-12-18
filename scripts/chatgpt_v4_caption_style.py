"""Bounded, balanced subtitle layout and validated local ASS style."""
import math,re
DEFAULT={"size":64,"position":85,"text_color":"#FFFFFF","highlight_color":"#D9B56B","background":True,"background_opacity":72,"animation":"fade","keywords":["防火捲門","防水閘門","翔越","建築安全","科技防災美學"]}
CLOSE="，。！？；：、）》」』】,.!?;:%）"
OPEN="（《「『【("
def settings(raw=None):
    raw={} if raw is None else raw
    if not isinstance(raw,dict) or set(raw)-set(DEFAULT): raise ValueError("Invalid subtitle settings")
    q={**DEFAULT,**raw}
    for k,lo,hi in (("size",40,84),("position",55,90),("background_opacity",0,100)):
        if type(q[k]) is not int or not lo<=q[k]<=hi: raise ValueError("Invalid subtitle "+k)
    for k in ("text_color","highlight_color"):
        if not isinstance(q[k],str) or not re.fullmatch("#[0-9a-fA-F]{6}",q[k]): raise ValueError("Invalid color")
    if type(q["background"]) is not bool or q["animation"] not in ("none","fade","word"): raise ValueError("Invalid subtitle style")
    if not isinstance(q["keywords"],list) or len(q["keywords"])>12 or any(not isinstance(x,str) or not 1<=len(x)<=24 for x in q["keywords"]): raise ValueError("Invalid keywords")
    return q

def balanced_lines(text,measure,width):
    """Measure rendered width, prefer punctuation breaks, avoid stranded characters."""
    text=" ".join(text.split())
    if not text or len(text)>500: raise ValueError("Invalid caption text")
    n=len(text)
    best=[None]*(n+1);best[n]=(0,[])
    for i in range(n-1,-1,-1):
        for j in range(i+1,n+1):
            chunk=text[i:j].strip()
            if not chunk: continue
            length=measure(chunk)
            if length>width: break
            if best[j] is None: continue
            if j<n and (text[j] in CLOSE or chunk[-1] in OPEN): continue
            penalty=100+25*(1-length/width)**2
            if len(chunk.rstrip(CLOSE).strip())<=1 and n>2: penalty+=1000
            if j<n and text[j-1] not in CLOSE+" ":
                penalty+=15
                if text[j-1].isascii() and text[j].isascii() and text[j-1].isalnum() and text[j].isalnum(): penalty+=500
            score=penalty+best[j][0]
            if best[i] is None or score<best[i][0]: best[i]=(score,[chunk]+best[j][1])
    if best[0] is None: raise ValueError("Caption too wide")
    return best[0][1]

def ass_color(hex,alpha=0):
    return f"&H{alpha:02X}{hex[5:7]}{hex[3:5]}{hex[1:3]}".upper()

def safe(text):
    return text.replace("\\","＼").replace("{","｛").replace("}","｝").replace("\r"," ").replace("\n"," ")

def decorate(lines,q,active=None):
    # Static keywords or an ASR-timed word span. Offsets refer to compacted text.
    primary=ass_color(q["text_color"])[0:2]+ass_color(q["text_color"])[4:]+"&"
    gold=ass_color(q["highlight_color"])[0:2]+ass_color(q["highlight_color"])[4:]+"&"
    keys=sorted(set(q["keywords"]),key=len,reverse=True)
    parts=[];offset=0
    for line in lines:
        mask=[False]*len(line)
        if active is not None:
            pos=offset
            for i,ch in enumerate(line):
                mask[i]=not ch.isspace() and active[0]<=pos<active[1]
                pos+=not ch.isspace()
        elif keys:
            for key in keys:
                for m in re.finditer(re.escape(key),line):
                    for i in range(m.start(),m.end()): mask[i]=True
        out=[];prev=False
        for ch,on in zip(line,mask):
            if on!=prev: out.append(r"{\1c"+(gold if on else primary)+"}");prev=on
            out.append(safe(ch))
        if prev: out.append(r"{\1c"+primary+"}")
        parts.append("".join(out));offset+=len("".join(line.split()))
    return r"\N".join(parts)

def timed_highlights(text,words,start,end):
    """Map recognized words in order; do not invent individual-character times."""
    compact=lambda s:"".join(s.split())
    target=compact(text);cursor=0;last=start;out=[]
    for word in words:
        w=compact(str(word.get("text","")))
        if not w: continue
        pos=target.find(w,cursor)
        a,b=float(word["start"]),float(word["end"])
        if pos<0 or not math.isfinite(a) or not math.isfinite(b): continue
        a=max(start,last,a);b=min(end,b)
        if b<=a: continue
        out.append((a,b,pos,pos+len(w)));cursor=pos+len(w);last=b
    return out


def split_timed_cues(rows,duration,limit=26):
    """Split longer segment captions at recognized word boundaries, never guess timings.
    Preserve original segment when the words cannot reconstruct its text.
    """
    out=[]
    compact=lambda s:"".join(str(s).split())
    for row in rows:
        words=row.get("words",[])
        if not words or len(compact(row["text"]))<=limit or compact("".join(w["text"] for w in words))!=compact(row["text"]):
            out.append({k:row[k] for k in ("start","end","text")});continue
        groups=[];current=[]
        for w in words:
            if current and (len(compact("".join(x["text"] for x in current)+w["text"]))>limit or
                            (len(compact("".join(x["text"] for x in current)))>=10 and current[-1]["text"].rstrip().endswith(tuple(CLOSE)))):
                groups.append(current);current=[]
            current.append(w)
        if current: groups.append(current)
        if len(groups)>1 and len(compact("".join(x["text"] for x in groups[-1])).rstrip(CLOSE))<=2:
            groups[-2].extend(groups.pop())
        split=[]
        previous=0
        for g in groups:
            a=max(float(row["start"]),float(g[0]["start"]),previous,0);b=min(float(row["end"]),float(g[-1]["end"]),duration)
            if not math.isfinite(a) or not math.isfinite(b) or b<=a: break
            split.append({"start":a,"end":b,"text":"".join(x["text"] for x in g)});previous=b
        if len(split)==len(groups): out.extend(split)
        else: out.append({k:row[k] for k in ("start","end","text")})
    return out
