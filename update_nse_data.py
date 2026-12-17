import json
from datetime import datetime, timezone, timedelta
import urllib.request
import http.cookiejar

IST = timezone(timedelta(hours=5, minutes=30))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}

def make_nse_opener():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    try:
        req = urllib.request.Request("https://www.nseindia.com", headers=HEADERS)
        opener.open(req, timeout=15).read()
    except Exception:
        pass
    return opener

def fetch_json(opener, url):
    req = urllib.request.Request(url, headers=HEADERS)
    with opener.open(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))

def main():
    now_ist = datetime.now(IST)
    output = {
        "updatedAtIst": now_ist.strftime("%Y-%m-%d %H:%M IST"),
        "source": "NSE India + Automated GitHub Actions",
        "breadth": {"advances": 0, "declines": 0, "unchanged": 0},
        "fiiDii": None,
        "upcomingResults": [],
        "notes": []
    }

    opener = make_nse_opener()

    # 1. Full-Market NSE Advance / Decline (allIndices with fallback)
    try:
        idx_data = fetch_json(opener, "https://www.nseindia.com/api/allIndices")
        adv = dec = unch = 0
        if isinstance(idx_data, dict) and isinstance(idx_data.get("data"), list):
            for row in idx_data["data"]:
                if row.get("index") == "NIFTY 500":
                    adv = int(float(row.get("advances", 0) or 0))
                    dec = int(float(row.get("declines", 0) or 0))
                    unch = int(float(row.get("unchanged", 0) or 0))
                    break
        output["breadth"] = {"advances": adv, "declines": dec, "unchanged": unch}
    except Exception as e:
        output["notes"].append(f"breadth_err: {type(e).__name__}")

    # 2. FII / DII Cash Flows (NSE latest)
    try:
        fii_data = fetch_json(opener, "https://www.nseindia.com/api/fiidiiTradeReact")
        if isinstance(fii_data, list):
            parsed = {}
            for row in fii_data:
                cat = str(row.get("category", "")).upper()
                net_val = float(str(row.get("netValue", "0")).replace(",", "") or 0)
                if "FII" in cat or "FPI" in cat:
                    parsed["fiiCash"] = round(net_val)
                    parsed["date"] = row.get("date", "")
                elif "DII" in cat:
                    parsed["diiCash"] = round(net_val)
            if parsed:
                output["fiiDii"] = parsed
    except Exception as e:
        output["notes"].append(f"fii_dii_err: {type(e).__name__}")

    # 3. Upcoming Board Meetings / Quarterly Results Calendar (NSE)
    try:
        bm = fetch_json(opener, "https://www.nseindia.com/api/corporate-board-meetings?index=equities")
        results = []
        if isinstance(bm, list):
            for item in bm:
                purpose = str(item.get("bm_purpose", "")).lower()
                if "result" in purpose or "financial" in purpose or "quarter" in purpose:
                    results.append({
                        "symbol": item.get("sm_name") or item.get("bm_symbol") or "",
                        "date": item.get("bm_date") or "",
                        "purpose": item.get("bm_purpose") or "Quarterly Results"
                    })
                if len(results) >= 15:
                    break
        output["upcomingResults"] = results
    except Exception as e:
        output["notes"].append(f"results_err: {type(e).__name__}")

    with open("nse_live.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print("Saved nse_live.json:", output["updatedAtIst"])

if __name__ == "__main__":
    main()
