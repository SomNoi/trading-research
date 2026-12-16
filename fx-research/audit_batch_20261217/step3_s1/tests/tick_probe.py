import time, json, urllib.request, lzma
log = []; t0 = time.time(); backoff = 30; ok = 0; n429 = 0; nerr = 0
hours = [(d, h) for d in ("02", "03") for h in range(7, 20)]
k = 0
while k < len(hours) and time.time() - t0 < 300:
    d, h = hours[k]; url = f"https://datafeed.dukascopy.com/datafeed/XAUUSD/2024/00/{d}/{h:02d}h_ticks.bi5"
    s = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 research"}), timeout=30)
        b = r.read(); n = len(lzma.decompress(b)) // 20 if b else 0
        ok += 1; log.append([url[-30:], 200, round(time.time() - s, 2), n]); k += 1; backoff = 30; time.sleep(2)
    except Exception as e:
        code = getattr(e, "code", str(e)[:40]); log.append([url[-30:], code, round(time.time() - s, 2)])
        if code == 429: n429 += 1
        else: nerr += 1
        time.sleep(min(backoff, 120)); backoff *= 2
        if nerr + n429 > 8: k += 1
res = dict(elapsed=round(time.time() - t0), files_ok=ok, n429=n429, errors=nerr, files_tried=k, log=log)
json.dump(res, open("/workspace/fx-research/audit_batch_20261217/step3_s1/tests/tick_probe.json", "w"), indent=1)
print(json.dumps({x: res[x] for x in ["elapsed", "files_ok", "n429", "errors", "files_tried"]}), log[:6])
