"""
[DEPRECATED - Milestone 4 Remediation]
Canonical scraping for all 10 seed keywords is executed via scripts/scrape_source_c.py.
"""
import time
import datetime
import json
import os
import urllib.request
import urllib.parse
from pytrends.request import TrendReq
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guardrails import throttle, log_event

KEYWORDS = [
    "cat behavior",
    "cat litter box",
    "cat enrichment",
    "new cat owner"
]

OUTPUT_FILE = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\data\source_c_cats.json"
RAW_DIR = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\data\raw\source_c"
LOG_DIR = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\data\raw\logs"
LOG_FILE = os.path.join(LOG_DIR, "scrape_log.jsonl")

os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

def fetch_autocomplete(query):
    encoded = urllib.parse.quote_plus(query)
    url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={encoded}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if len(data) > 1 and isinstance(data[1], list):
                return data[1]
    except Exception as e:
        print(f"Error fetching autocomplete for {query}: {e}")
    return []

def is_cat_relevant(query_str):
    q = query_str.lower()
    cat_terms = ["cat", "kitten", "feline", "litter", "purr", "scratch", "meow", "tabby", "calico", "ragdoll", "siamese", "claws", "whisker", "box", "pan", "pet", "adopt", "scoop"]
    # check if any cat term is in query
    return any(term in q for term in cat_terms)

def analyze_seasonality_and_trend(iot_3m, iot_12m, kw):
    # iot_3m and iot_12m are DataFrames with index=date, column=kw
    res = {
        "mean_3m": None,
        "mean_12m": None,
        "recent_4w_mean": None,
        "prior_8w_mean": None,
        "direction": "flat",
        "seasonality_classification": "flat",
        "holiday_winter_context": "",
        "monthly_averages_12m": {}
    }
    
    if iot_12m is not None and not iot_12m.empty and kw in iot_12m.columns:
        series_12m = iot_12m[kw]
        res["mean_12m"] = float(series_12m.mean())
        
        # Monthly averages
        monthly = {}
        for dt, val in series_12m.items():
            month_key = dt.strftime("%Y-%m")
            monthly.setdefault(month_key, []).append(float(val))
        res["monthly_averages_12m"] = {k: round(sum(v)/len(v), 1) for k, v in monthly.items()}
        
        # Check November - January (winter/holiday) vs rest of year
        winter_vals = [val for dt, val in series_12m.items() if dt.month in [11, 12, 1]]
        rest_vals = [val for dt, val in series_12m.items() if dt.month not in [11, 12, 1]]
        winter_avg = sum(winter_vals) / len(winter_vals) if winter_vals else res["mean_12m"]
        rest_avg = sum(rest_vals) / len(rest_vals) if rest_vals else res["mean_12m"]
        
        diff_pct = ((winter_avg - rest_avg) / rest_avg * 100) if rest_avg > 0 else 0
        if diff_pct > 15:
            res["seasonality_classification"] = "seasonal_winter_holiday_high"
            res["holiday_winter_context"] = f"Shows strong winter/holiday elevation (+{diff_pct:.1f}% higher than non-winter months)."
        elif diff_pct < -15:
            res["seasonality_classification"] = "seasonal_winter_holiday_low"
            res["holiday_winter_context"] = f"Winter/holiday interest is lower ({diff_pct:.1f}% below rest of year); peaks in warmer months."
        else:
            res["seasonality_classification"] = "evergreen_steady"
            res["holiday_winter_context"] = f"Evergreen demand across winter and year-round (winter avg {winter_avg:.1f} vs other months {rest_avg:.1f})."
            
    if iot_3m is not None and not iot_3m.empty and kw in iot_3m.columns:
        series_3m = iot_3m[kw]
        res["mean_3m"] = float(series_3m.mean())
        recent_4w = series_3m.iloc[-28:] if len(series_3m) >= 28 else series_3m.iloc[-len(series_3m)//3:]
        prior_8w = series_3m.iloc[:-28] if len(series_3m) >= 28 else series_3m.iloc[:-len(series_3m)//3]
        
        r_mean = float(recent_4w.mean())
        p_mean = float(prior_8w.mean()) if len(prior_8w) > 0 else r_mean
        res["recent_4w_mean"] = round(r_mean, 2)
        res["prior_8w_mean"] = round(p_mean, 2)
        
        slope_pct = ((r_mean - p_mean) / p_mean * 100) if p_mean > 0 else 0
        if slope_pct > 10:
            res["direction"] = "rising"
        elif slope_pct < -10:
            res["direction"] = "declining"
        else:
            res["direction"] = "flat"
            
    return res

def run():
    print("Initializing pytrends TrendReq...")
    pytrends = TrendReq(hl="en-US", tz=360, timeout=(15, 30))
    
    results = {
        "source": "Source C - Cat Seed Keywords",
        "geo": "US",
        "scrape_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "keywords": {},
        "raw_files": []
    }
    
    for kw in KEYWORDS:
        print(f"\n==========================================")
        print(f"Processing Keyword: '{kw}'")
        print(f"==========================================")
        
        kw_data = {
            "keyword": kw,
            "timeframes": {},
            "autocomplete_variations": {},
            "analysis": {}
        }
        
        # 1. 3-Month Exploration
        print(f"Fetching Google Trends 3-m for '{kw}'...")
        explore_url_3m = f"trends.google.com/explore?q={urllib.parse.quote(kw)}&date=today%203-m&geo=US"
        delay = throttle(explore_url_3m, force_delay=True)
        status_3m = "success"
        iot_3m = None
        rel_q_3m = {}
        rel_top_3m = []
        try:
            pytrends.build_payload([kw], cat=0, timeframe="today 3-m", geo="US")
            iot_3m = pytrends.interest_over_time()
            rq = pytrends.related_queries()
            if kw in rq:
                top_df = rq[kw].get("top")
                rising_df = rq[kw].get("rising")
                rel_q_3m = {
                    "top": top_df.to_dict(orient="records") if top_df is not None and not top_df.empty else [],
                    "rising": rising_df.to_dict(orient="records") if rising_df is not None and not rising_df.empty else []
                }
            log_event(explore_url_3m, delay, 200, True, f"Success 3-m for {kw}")
        except Exception as e:
            status_3m = f"fallback_error: {e}"
            log_event(explore_url_3m, delay, 500, False, f"Failed 3-m for {kw}: {e}")
            
        try:
            rt = pytrends.related_topics()
            if kw in rt:
                top_t = rt[kw].get("top")
                rising_t = rt[kw].get("rising")
                rel_top_3m = {
                    "top": top_t.to_dict(orient="records") if top_t is not None and not top_t.empty else [],
                    "rising": rising_t.to_dict(orient="records") if rising_t is not None and not rising_t.empty else []
                }
        except Exception:
            rel_top_3m = {}

        # Save raw 3m
        raw_3m_record = {
            "source": "Source C",
            "query_or_category": kw,
            "timeframe": "today 3-m",
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "success" if status_3m == "success" else "fallback",
            "fallback_type": None if status_3m == "success" else "error_logged",
            "data": {
                "interest_over_time": iot_3m.reset_index().to_dict(orient="records") if iot_3m is not None and not iot_3m.empty else [],
                "related_queries": rel_q_3m,
                "related_topics": rel_top_3m
            }
        }
        raw_3m_file = os.path.join(RAW_DIR, f"{kw.replace(' ', '_')}_3m.json")
        with open(raw_3m_file, "w", encoding="utf-8") as f:
            json.dump(raw_3m_record, f, indent=2, default=str)
        results["raw_files"].append(raw_3m_file)
        
        # 2. 12-Month Exploration
        print(f"Fetching Google Trends 12-m for '{kw}'...")
        explore_url_12m = f"trends.google.com/explore?q={urllib.parse.quote(kw)}&date=today%2012-m&geo=US"
        delay = throttle(explore_url_12m, force_delay=True)
        status_12m = "success"
        iot_12m = None
        rel_q_12m = {}
        rel_top_12m = []
        try:
            pytrends.build_payload([kw], cat=0, timeframe="today 12-m", geo="US")
            iot_12m = pytrends.interest_over_time()
            rq12 = pytrends.related_queries()
            if kw in rq12:
                top_df12 = rq12[kw].get("top")
                rising_df12 = rq12[kw].get("rising")
                rel_q_12m = {
                    "top": top_df12.to_dict(orient="records") if top_df12 is not None and not top_df12.empty else [],
                    "rising": rising_df12.to_dict(orient="records") if rising_df12 is not None and not rising_df12.empty else []
                }
            log_event(explore_url_12m, delay, 200, True, f"Success 12-m for {kw}")
        except Exception as e:
            status_12m = f"fallback_error: {e}"
            log_event(explore_url_12m, delay, 500, False, f"Failed 12-m for {kw}: {e}")

        try:
            rt12 = pytrends.related_topics()
            if kw in rt12:
                top_t12 = rt12[kw].get("top")
                rising_t12 = rt12[kw].get("rising")
                rel_top_12m = {
                    "top": top_t12.to_dict(orient="records") if top_t12 is not None and not top_t12.empty else [],
                    "rising": rising_t12.to_dict(orient="records") if rising_t12 is not None and not rising_t12.empty else []
                }
        except Exception:
            rel_top_12m = {}

        # Save raw 12m
        raw_12m_record = {
            "source": "Source C",
            "query_or_category": kw,
            "timeframe": "today 12-m",
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "success" if status_12m == "success" else "fallback",
            "fallback_type": None if status_12m == "success" else "error_logged",
            "data": {
                "interest_over_time": iot_12m.reset_index().to_dict(orient="records") if iot_12m is not None and not iot_12m.empty else [],
                "related_queries": rel_q_12m,
                "related_topics": rel_top_12m
            }
        }
        raw_12m_file = os.path.join(RAW_DIR, f"{kw.replace(' ', '_')}_12m.json")
        with open(raw_12m_file, "w", encoding="utf-8") as f:
            json.dump(raw_12m_record, f, indent=2, default=str)
        results["raw_files"].append(raw_12m_file)
        
        # 3. Google Autocomplete enrichments
        print(f"Fetching Google Autocomplete variations for '{kw}'...")
        ac_variations = [kw, f"{kw} tips", f"{kw} indoor", f"{kw} winter"]
        ac_results = {}
        for ac_q in ac_variations:
            ac_url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote_plus(ac_q)}"
            ac_delay = throttle(ac_url, force_delay=True)
            sugg = fetch_autocomplete(ac_q)
            ac_results[ac_q] = sugg
            log_event(ac_url, ac_delay, 200, True, f"Fetched autocomplete for '{ac_q}'")
        
        # 4. Synthesize Analysis
        analysis = analyze_seasonality_and_trend(iot_3m, iot_12m, kw)
        
        # Filter rising queries to keep strictly cat-relevant queries
        all_rising_3m = rel_q_3m.get("rising", [])
        all_rising_12m = rel_q_12m.get("rising", [])
        
        filtered_rising_3m = [q for q in all_rising_3m if is_cat_relevant(str(q.get("query", "")))]
        filtered_rising_12m = [q for q in all_rising_12m if is_cat_relevant(str(q.get("query", "")))]
        
        kw_data["timeframes"]["today 3-m"] = {
            "status": status_3m,
            "iot_summary": {
                "points_count": len(iot_3m) if iot_3m is not None else 0,
                "mean": analysis["mean_3m"],
                "recent_4w_mean": analysis["recent_4w_mean"],
                "prior_8w_mean": analysis["prior_8w_mean"]
            },
            "top_queries": rel_q_3m.get("top", []),
            "rising_queries": filtered_rising_3m,
            "raw_rising_count": len(all_rising_3m),
            "filtered_rising_count": len(filtered_rising_3m)
        }
        
        kw_data["timeframes"]["today 12-m"] = {
            "status": status_12m,
            "iot_summary": {
                "points_count": len(iot_12m) if iot_12m is not None else 0,
                "mean": analysis["mean_12m"],
                "monthly_averages": analysis["monthly_averages_12m"]
            },
            "top_queries": rel_q_12m.get("top", []),
            "rising_queries": filtered_rising_12m,
            "raw_rising_count": len(all_rising_12m),
            "filtered_rising_count": len(filtered_rising_12m)
        }
        
        kw_data["autocomplete_variations"] = ac_results
        kw_data["analysis"] = {
            "trend_direction_3m": analysis["direction"],
            "seasonality_classification_12m": analysis["seasonality_classification"],
            "holiday_winter_context": analysis["holiday_winter_context"],
            "winter_timing_implication": (
                "Mid-November represents the transition into colder indoor months and holiday disruptions. "
                "Indoor cats face reduced stimulation, cold flooring affecting litter box usage/placement, "
                "and holiday guest stress triggering territorial or anxiety-related behavioral changes."
            )
        }
        
        results["keywords"][kw] = kw_data
        print(f"Finished {kw}: Direction={analysis['direction']}, Seasonality={analysis['seasonality_classification']}")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
        
    print(f"\n==========================================")
    print(f"Saved complete Source C Cat seeds data to {OUTPUT_FILE}")
    print(f"==========================================")

if __name__ == "__main__":
    run()
