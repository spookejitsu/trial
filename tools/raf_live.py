#!/usr/bin/env python3
"""Reads public RAF live-results articles and writes raf-live.json for the board.
Runs on GitHub Actions every 5 minutes. Exits quietly when there is no RAF event today."""
import re, json, sys, html, datetime, urllib.request, urllib.parse
try:
    from zoneinfo import ZoneInfo
    NOW = datetime.datetime.now(ZoneInfo("America/New_York"))
except Exception:
    NOW = datetime.datetime.utcnow() - datetime.timedelta(hours=5)
MO = ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}
DOMAINS = ("bleacherreport.com", "baschamania.com", "mmamania.com", "flowrestling.org", "sports.yahoo.com", "yahoo.com/sports", "mmafighting.com", "mmajunkie.usatoday.com", "mmaweekly.com")
METH = r"(?:DEC|MDEC|TF|FALL|VIN\d?|VSU\d?|VPO\d?|VCA|VFA|DQ|FF|FORFEIT|INJ|DEF)"
log = []

def get(url, data=None, timeout=25):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def load_event():
    txt = open("raf.txt", encoding="utf-8").read().split("\n")
    evs, cur = [], None
    for l in txt:
        l = l.strip()
        if not l or l[0] == "#": continue
        m = re.match(r"event:\s*(.*)", l, re.I)
        if m:
            cur = {"name": m.group(1), "bouts": []}; evs.append(cur); continue
        if cur is None or re.match(r"(card|poster|champion|rank):", l, re.I): continue
        p = [x.strip() for x in l.split("|")]
        if len(p) >= 3: cur["bouts"].append({"wc": p[0], "a": p[1], "b": p[2]})
    for e in evs:
        q = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})\b", e["name"], re.I)
        e["md"] = (MO.index(q.group(1).lower()), int(q.group(2))) if q else None
    today = (NOW.month - 1, NOW.day)
    y = NOW - datetime.timedelta(days=1)
    for e in evs:
        if e["md"] == today and e["bouts"]: return e
        if e["md"] == (y.month - 1, y.day) and NOW.hour < 8 and e["bouts"]: return e
    return None

def toks(n): return {t for t in re.findall(r"[a-z']+", n.lower()) if len(t) > 2}
def side(name, bout):
    t = toks(name); a, b = toks(bout["a"]), toks(bout["b"])
    sa, sb = len(t & a), len(t & b)
    return "a" if sa > sb else "b" if sb > sa else None

def parse(text, ev):
    text = html.unescape(re.sub(r"<[^>]+>", "\n", text))
    out = {}
    for line in text.split("\n"):
        line = line.strip()
        m = re.match(r"^(?:#\s*\d+\s*[:.)-]|(?:\d+(?:st|nd|rd|th)\s+)?(?:CO-)?MAIN EVENT\s*:|MATCH\s*\d+\s*[:.)-])\s*(.+?)\s+(" + METH + r")\s+(.+?)(?:\s*[-\u2013]\s*(\d+)\s*[-\u2013]\s*(\d+))?\s*(?:\(.*)?$", line, re.I)
        if not m: continue
        w, meth, l, s1, s2 = m.groups()
        l = re.sub(r"\s*[-\u2013]\s*$", "", l).strip()
        for i, b in enumerate(ev["bouts"]):
            sw, sl = side(w, b), side(l, b)
            if sw and sl and sw != sl:
                s1 = int(s1 or 0); s2 = int(s2 or 0)
                out[i] = {"i": i, "w": sw, "m": meth.upper(), "sa": s1 if sw == "a" else s2, "sb": s1 if sw == "b" else s2}
                break
    return out

CUE = re.compile(r"\b(wins?|won|beats?|defeats?|def\.|victory|tech(?:nical)? fall|pins?|pinned|submits?|stops?|dominates?|cruises|upsets?|stuns?|decision|finish(?:es|ed)?|loses to|falls to|taps?)\b", re.I)
def parse_narr(text, ev, have):
    text = html.unescape(re.sub(r"(?s)<(script|style).*?</\1>", "", text))
    text = re.sub(r"<[^>]+>", "\n", text)
    out = {}
    for line in text.split("\n"):
        line = line.strip()
        if not (25 < len(line) < 260) or not CUE.search(line): continue
        low = line.lower()
        if re.search(r"\b(vs\.?|versus|will|should|could|expect|preview|odds|prediction)\b", low) and not re.search(r"\b(wins?|beats?|defeats?|def\.)\b", low): continue
        for i, b in enumerate(ev["bouts"]):
            if i in have or i in out: continue
            pa, pb = [low.find(t) for t in (sorted(toks(b["a"]), key=len)[-1], sorted(toks(b["b"]), key=len)[-1])]
            if pa < 0 or pb < 0: continue
            passive = re.search(r"loses to|falls to|dropped by|beaten by|taps? to", low)
            first = "a" if pa < pb else "b"
            w = ("b" if first == "a" else "a") if passive else first
            m = "TF" if re.search(r"tech(nical)? fall|\btf\b", low) else "FALL" if re.search(r"\bpin|by fall|submi|taps", low) else "DEC" if re.search(r"decision|\bdec\b|points", low) else "WIN"
            sc = re.search(r"(\d{1,2})\s*-\s*(\d{1,2})", line)
            hi, lo = (max(map(int, sc.groups())), min(map(int, sc.groups()))) if sc else (0, 0)
            out[i] = {"i": i, "w": w, "m": m, "sa": hi if w == "a" else lo, "sb": hi if w == "b" else lo, "ev": line[:240]}
            break
    return out

def candidates(ev):
    n = re.search(r"RAF\s*(\d+)", ev["name"], re.I)
    parts = [p.strip() for p in ev["name"].split("\u00b7")]
    city = parts[2].split(",")[0] if len(parts) > 2 else ""
    qs = []
    if n: qs.append("RAF %s live results" % n.group(1))
    if city: qs.append("Real American Freestyle %s live results" % city)
    qs.append("Real American Freestyle live results %s %d" % (MO[ev["md"][0]].title(), ev["md"][1]))
    seen, urls = set(), []
    if n:
        for u in ("https://www.baschamania.com/raf-%s/" % n.group(1),):
            seen.add(u); urls.append(u)
    def add(u):
        u = html.unescape(u)
        if any(d in u for d in DOMAINS) and u not in seen and u.startswith("http"):
            seen.add(u); urls.append(u)
    for q in qs:
        for src in ("bing", "bingweb", "ddg"):
            try:
                if src == "bing":
                    x = get("https://www.bing.com/news/search?" + urllib.parse.urlencode({"q": q, "format": "rss"}))
                    for l in re.findall(r"<link>(.*?)</link>", x):
                        l = html.unescape(l)
                        m = re.search(r"[?&]url=([^&]+)", l)
                        add(urllib.parse.unquote(m.group(1)) if m else l)
                elif src == "bingweb":
                    x = get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q + " yahoo OR flowrestling", "format": "rss"}))
                    for l in re.findall(r"<link>(.*?)</link>", x):
                        l = html.unescape(l)
                        m = re.search(r"[?&]url=([^&]+)", l)
                        add(urllib.parse.unquote(m.group(1)) if m else l)
                else:
                    x = get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q}))
                    for l in re.findall(r'uddg=([^"&]+)', x): add(urllib.parse.unquote(l))
                log.append("search %s ok: %s (%d urls)" % (src, q, len(urls)))
            except Exception as e:
                log.append("search %s failed: %s" % (src, str(e)[:90]))
    log.append("candidates: " + " | ".join(u[:80] for u in urls[:6]))
    return urls

def main():
    ev = load_event()
    if not ev:
        print("no RAF event today"); return 0
    old = {}
    try: old = json.load(open("raf-live.json"))
    except Exception: pass
    if old.get("event") != ev["name"]: old = {}
    urls = ([old["src"]] if old.get("src") else [])
    best, bsrc = {}, old.get("src", "")
    for attempt in range(2):
        for u in urls[:8]:
            try:
                pg = get(u); r = parse(pg, ev); r2 = parse_narr(pg, ev, r); r = dict(r2, **r); log.append("narr %d" % len(r2)); log.append("page %s -> %d results (%d bytes)" % (u, len(r), len(pg)))
                tx = html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"(?s)<(script|style).*?</\1>", "", pg)))
                ls = [l.strip() for l in tx.split("\n") if re.search(r"def\.|defeat|wins|won |decision|tech fall|pinn|\b(DEC|TF|FALL)\b|final:", l, re.I) and 15 < len(l.strip()) < 220]
                log.append("sample: " + " || ".join(ls[:10]))
                al = [l.strip() for l in tx.split("\n") if l.strip()]
                for k, l in enumerate(al):
                    if re.match(r"^\w{3}, Dec 20, 2026", l):
                        log.append("entry: " + " / ".join(al[k+1:k+5])[:420]); 
                        if sum(1 for z in log if z.startswith("entry:")) >= 6: break
                if len(r) > len(best): best, bsrc = r, u
            except Exception as e:
                log.append("page failed %s: %s" % (u[:70], str(e)[:80]))
        if best or attempt: break
        urls = candidates(ev)
    res = [best[k] for k in sorted(best)]
    new = {"event": ev["name"], "src": bsrc, "results": res, "log": log[-18:]}
    cmp = lambda d: json.dumps({k: d.get(k) for k in ("event", "src", "results")}, sort_keys=True)
    if old and cmp(old) == cmp(new) and old.get("log") is not None and not res == []:
        print("unchanged"); return 0
    new["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    json.dump(new, open("raf-live.json", "w"), indent=1)
    print("wrote", len(res), "results")
    return 0

if __name__ == "__main__": sys.exit(main())
