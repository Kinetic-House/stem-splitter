import json, sys, glob, re, urllib.parse
D = {  # title key -> (duration, app vocal finder, truth dict)
 "Love and Happiness": (306.6, 57.2, {"drop": 35.16}), "Breaking Up Somebody's Home": (222.0, 34.26, {"section": 12.254}),
 "Crosscut Saw": (169.8, 7.54, {"drop": 0.74}), "I'll Play the Blues for You": (222.2, 11.24, {"section": 11.259}),
 "A Change Is Gonna Come": (260.0, 0.38, {"intro": 3.92, "drop": 29.565}), "Do Right Woman": (196.7, 7.56, {"drop": 8.5, "section": 52.608}),
 "Dr. Feelgood": (201.9, 38.82, {"drop": 1.32}), "Every Day I Have the Blues": (169.7, 27.5, {"drop": 1.64}),
 "Lucille": (616.6, 43.68, {"section": 40.445}), "Please Love Me": (171.7, 28.16, {"drop": 10.47}),
 "Sweet Little Angel": (181.0, 11.6, {"drop": 1.06}), "Woke Up This Morning": (179.8, 18.74, {"drop": 1.608, "section": 20.309}),
 "You Done Lost Your Good Thing Now": (315.6, 32.12, {"intro": 1.035, "drop": 76.48}), "Ask the Lonely": (192.7, 19.96, {"drop": 2.279, "section": 17.309}),
 "Can't Get Enough of Your Love, Babe": (201.2, 40.48, {"drop": 39.37}), "It's Ecstasy When You Lay Down Next to Me": (204.9, 28.34, {"drop": 23.673}),
 "Never, Never Gonna Give Ya Up": (441.6, 14.36, {"drop": 17.12, "section": 39.05}), "Practice What You Preach": (358.8, 25.42, {"section": 31.173}),
 "Sho' You Right": (273.5, 11.14, {"drop": 17.472, "section": 31.962}), "Car Wash": (198.4, 70.18, {"drop": 47.169})}
for f in glob.glob(sys.argv[1] + "/*.json"):
    try: j = json.load(open(f))
    except Exception: continue
    if "rawHtml" not in j: continue
    q = urllib.parse.parse_qs(urllib.parse.urlparse(j.get("metadata", {}).get("sourceURL", "")).query)
    t = (q.get("track_name") or [""])[0]
    if t not in D: continue
    dur, app, tr = D[t]
    try: rows = json.loads(j["rawHtml"])
    except Exception: print(t, "| unparsable"); continue
    art = (q.get("artist_name") or [""])[0].lower()
    c = [r for r in rows if r.get("syncedLyrics") and art.split()[0] in (r.get("artistName") or "").lower()]
    if not c: print(f"{t:42s} | {len(rows)} hits, none time-stamped for this artist"); continue
    r = min(c, key=lambda r: abs((r.get("duration") or 0) - dur))
    m = re.search(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*\S", r["syncedLyrics"])
    first = int(m.group(1)) * 60 + float(m.group(2)) if m else None
    line = re.search(r"\]\s*(\S.*)", r["syncedLyrics"]).group(1)[:30] if m else ""
    print(f"{t:42s} | len diff {r['duration'] - dur:+6.1f}s | lyrics first line {first} | app vocal {app} | Andy {tr} | {line!r}")
