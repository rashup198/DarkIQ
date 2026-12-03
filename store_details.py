"""
Blinkit Safe Grid Scanner — Home IP edition

Uses the verified /v1/layout/listing_widgets API to discover dark stores
across Delhi NCR + Bengaluru. Behaves like a slow, heavy human user so
it will not trip bot detection on a home connection.

Usage:
    python safe_mapper.py probe                    # test one point
    python store_details.py scan                     # main scan (resumable)
    python safe_mapper.py scan --daily-budget 800  # even more conservative
    python safe_mapper.py verify                   # sample-check accuracy
    python safe_mapper.py aggregate                # build store_map.csv
    python safe_mapper.py status                   # show progress
    python safe_mapper.py all                      # scan → verify → aggregate

Resume:
    Just run `scan` again. It picks up from the last checkpoint.
    Clear state:  delete checkpoint.jsonl
"""

import argparse
import csv
import json
import random
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    from curl_cffi import requests
except ImportError:
    print("Run first:  pip install curl-cffi")
    sys.exit(1)

# ══════════════════════════════════════════════════════════════════════
#  CONFIG — paste from your working browser capture
# ══════════════════════════════════════════════════════════════════════

AUTH_KEY     = "c761ec3633c22afad934fb17a66385c1c06c5472b4898b866b7306186d0bb477"
DEVICE_ID    = "659001988fa888f8"
SESSION_UUID = "1983481b-8d27-416d-84b0-9411c261a175"
USER_AGENT   = ("Mozilla/5.0 (Linux; Android 16; Pixel 10) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/157.0.0.0 Mobile Safari/537.36")
COOKIE_STR = (
    "gr_1_deviceId=7012aa29-9839-4c9e-967e-d430c56dbde2; "
    "gr_1_locality=Indore; gr_1_lat=22.69484; "
    "gr_1_lon=75.86755649999999; gr_1_landmark=Vijay%20Nagar%2C%20Indore%2C%20Madhya%20Pradesh%20452001%2C%20India; city=; "
    "__cf_bm=1drLypxIXOnGE8uPacVCtYwoNPjwD8p5qgt2fyrMTLE-1795861182.1720922-1.0.1.1-BqtRo_lq8t7W61glT1L3LS7geGyFzn6rDPOchvJXuHmBIIkoKIJlEYlE1sghKlyR1K36r3qAeOy3_PD6pVvZowKsLIAhvQjY3kNDPk1qwxu7bMKn_lqT_uLJ8VHktiV6; "
    "_gid=GA1.2.1172151711.1795861195; "
    "_fbp=fb.1.1795861197440.651489680490123933; "
    "_gcl_au=1.1.695719559.1795861188.-.-.1795861194.869187342.1795861195.1795861267; "
    "_cfuvid=usWKRUI1VbYqnh9ec5mXgCDQIf4CHie_MY_mIo8t3pU-1795861268.526733-1.0.1.1-bSACY.LWZug1LmfN86uZpPdcvsBXbnD9346Hs4ajZ08; "
    "_ga=GA1.2.1166619146.1795861194; "
    "_gat_UA-85989319-1=1; "
    "_ga_DDJ0134H6Z=GS2.2.s1795861198$o1$g1$t1795861341$j60$l0$h0; "
    "_ga_JSMJG966C7=GS2.1.s1795861194$o1$g1$t1795861341$j60$l0$h0"
)

# ══════════════════════════════════════════════════════════════════════
#  SAFETY THRESHOLDS
# ══════════════════════════════════════════════════════════════════════

GRID_STEP_DEG         = 0.018        # ~2 km — coarse
DELAY_MIN_SEC         = 4.0          # request jitter lower bound
DELAY_MAX_SEC         = 8.0          # request jitter upper bound
BREAK_EVERY_N         = 40           # long pause every N requests
BREAK_MIN_SEC         = 60           # pause lower bound
BREAK_MAX_SEC         = 180          # pause upper bound
DAILY_REQUEST_BUDGET  = 1500         # hard cap per calendar day
HUMAN_START_HOUR      = 8            # do not run before this
HUMAN_END_HOUR        = 22           # do not run after this
CONSECUTIVE_403_LIMIT = 3            # stop entire run after this many in a row
BACKOFF_403_SECONDS   = 6 * 3600     # sleep 6h after tripping 403 limit
BACKOFF_429_SECONDS   = 1 * 3600     # sleep 1h after 429

# The category used to probe each point. Atta is always stocked in every
# serviceable store, making it a reliable "is this location served?" signal.
PROBE_CATEGORY = {
    "name": "Atta, Rice & Dal",
    "l1_cat_id": 1165,
    "collection_group_id": "16426",
    "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNjk=",
    "collection_tags": [
        {"Id": 14246, "Name": "hpc_cooking_essentials"},
        {"Id": 14651, "Name": "hpc_combined_grid"},
    ],
    "collection_properties": [
        {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
        {"id": 109,  "name": "cms_grouping_id",            "value": "16426"},
    ],
    "total_pagination_items": 85,
}

CITIES = {
    "Delhi":     {"lat": (28.30, 29.00), "lon": (76.75, 77.45)},   # widened
    "Gurugram":  {"lat": (28.20, 28.55), "lon": (76.75, 77.25)},   # widened
    "Noida":     {"lat": (28.35, 28.70), "lon": (77.20, 77.70)},   # widened
    "Ghaziabad": {"lat": (28.55, 28.90), "lon": (77.30, 77.80)},   # widened east
    "Faridabad": {"lat": (28.25, 28.60), "lon": (77.15, 77.60)},   # widened
    "Bengaluru": {"lat": (12.75, 13.30), "lon": (77.35, 77.90)},   # widened
}

CHECKPOINT_PATH  = Path("checkpoint.jsonl")
STORE_MAP_JSON   = Path("store_map.json")
STORE_MAP_CSV    = Path("store_map.csv")
DAILY_LOG_PATH   = Path("daily_budget.json")

# ══════════════════════════════════════════════════════════════════════
#  HTTP LAYER
# ══════════════════════════════════════════════════════════════════════

_SESSION = None

def get_session():
    global _SESSION
    if _SESSION is None:
        _SESSION = requests.Session(impersonate="chrome")
    return _SESSION


def build_headers():
    return {
        "auth_key":              AUTH_KEY,
        "access_token":          "null",
        "app_client":            "consumer_web",
        "app_version":           "1010101010",
        "device_id":             DEVICE_ID,
        "session_uuid":          SESSION_UUID,
        "platform":              "mobile_web",
        "rn_bundle_version":     "1009003012",
        "web_app_version":       "1008010016",
        "content-type":          "application/json",
        "accept":                "*/*",
        "accept-language":       "en-US,en;q=0.6",
        "origin":                "https://blinkit.com",
        "referer":               "https://blinkit.com/",
        "user-agent":            USER_AGENT,
        "cookie":                COOKIE_STR,
        "sec-ch-ua":             '"Chromium";v="158", "Not.A/Brand";v="24", "Brave";v="158"',
        "sec-ch-ua-mobile":      "?1",
        "sec-ch-ua-platform":    '"Android"',
        "sec-fetch-dest":        "empty",
        "sec-fetch-mode":        "cors",
        "sec-fetch-site":        "same-origin",
        "sec-gpc":               "1",
        "x-age-consent-granted": "false",
    }


def build_probe_body(lat, lon):
    cat = PROBE_CATEGORY
    return {
        "offset":                   "0",
        "limit":                    "10",
        "collection_filters":       json.dumps([{"l1_cat_id": [cat["l1_cat_id"]]}], separators=(",", ":")),
        "collection_group_id":      cat["collection_group_id"],
        "collection_name":          cat["name"],
        "collection_properties":    json.dumps(cat["collection_properties"], separators=(",", ":")),
        "collection_tags":          json.dumps(cat["collection_tags"], separators=(",", ":")),
        "collection_uuid":          cat["collection_uuid"],
        "exclude_combos":           "false",
        "is_plp":                   "true",
        "is_sr_rail_visible":       False,
        "is_subsequent_page":       False,
        "last_snippet_type":        "product_card_snippet_type_2",
        "last_widget_type":         "product_container",
        "oos_visibility":           "true",
        "page_index":               "0",
        "products":                 "[]",
        "sort":                     "",
        "total_entities_processed": "0",
        "total_pagination_items":   str(cat["total_pagination_items"]),
        "applied_filters":          None,
        "postback_meta":            {},
        "processed_product_ids":    None,
        "processed_rails":          {},
        "product_ids":              None,
        "shown_product_count":      0,
    }


def build_probe_params(lat, lon):
    """Query-string params (mirror the body, but lat/lon go in headers)."""
    b = build_probe_body(lat, lon)
    return {k: b[k] for k in (
        "offset", "limit", "collection_filters", "collection_group_id",
        "collection_name", "collection_properties", "collection_tags",
        "collection_uuid", "exclude_combos", "is_plp", "last_snippet_type",
        "last_widget_type", "oos_visibility", "page_index", "products",
        "sort", "total_entities_processed", "total_pagination_items",
    )}


def find_merchant_id(obj):
    """Recursively find the first merchant_id in a JSON structure."""
    if isinstance(obj, dict):
        # Prefer nested common_attributes > click_map > meta
        for key in ("common_attributes", "meta", "click_map"):
            if key in obj and isinstance(obj[key], dict):
                mid = obj[key].get("merchant_id")
                if mid:
                    return str(mid)
        # Direct check
        if "merchant_id" in obj:
            return str(obj["merchant_id"])
        # Recurse
        for v in obj.values():
            found = find_merchant_id(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_merchant_id(item)
            if found:
                return found
    return None


def probe_point(lat, lon):
    """
    Query the listing API at (lat, lon) and extract merchant_id.
    Returns (merchant_id_or_None, status_code, error_kind)

    error_kind: None (ok) | "out_of_service" | "blocked" | "server_error" | "exception"
    """
    url = "https://blinkit.com/v1/layout/listing_widgets"
    headers = build_headers()
    # Point the API at this location
    headers["lat"] = str(lat)
    headers["lon"] = str(lon)
    params = build_probe_params(lat, lon)
    body = build_probe_body(lat, lon)

    try:
        r = get_session().post(
            url,
            params=params,
            headers=headers,
            json=body,
            timeout=25,
        )
    except Exception as e:
        return None, 0, f"exception:{type(e).__name__}"

    if r.status_code in (403, 429):
        return None, r.status_code, "blocked"
    if r.status_code >= 500:
        return None, r.status_code, "server_error"
    if r.status_code != 200:
        return None, r.status_code, "server_error"

    try:
        data = r.json()
    except Exception:
        return None, 200, "exception:json_decode"

    if not data.get("is_success", True):
        return None, 200, "out_of_service"

    snippets = data.get("response", {}).get("snippets", [])
    if not snippets:
        # 200 but empty — likely out of service, but could be stockout
        return None, 200, "out_of_service"

    mid = find_merchant_id(snippets)
    if not mid:
        return None, 200, "out_of_service"
    return mid, 200, None


# ══════════════════════════════════════════════════════════════════════
#  CHECKPOINT + DAILY BUDGET
# ══════════════════════════════════════════════════════════════════════

def load_done_points():
    done = set()
    if not CHECKPOINT_PATH.exists():
        return done
    with CHECKPOINT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
                done.add((r["lat"], r["lon"]))
            except Exception:
                continue
    return done


def append_checkpoint(lat, lon, city, mid, error_kind, status_code):
    with CHECKPOINT_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "lat": lat, "lon": lon, "city": city,
            "merchant_id": mid,
            "error_kind": error_kind,
            "status": status_code,
            "queried_at": datetime.now(timezone.utc).isoformat(),
        }) + "\n")


def today_key():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def load_daily_log():
    if not DAILY_LOG_PATH.exists():
        return {}
    try:
        return json.loads(DAILY_LOG_PATH.read_text())
    except Exception:
        return {}


def save_daily_log(d):
    DAILY_LOG_PATH.write_text(json.dumps(d, indent=2))


def bump_daily_count():
    d = load_daily_log()
    today = today_key()
    d[today] = d.get(today, 0) + 1
    save_daily_log(d)
    return d[today]


def daily_count_today():
    d = load_daily_log()
    return d.get(today_key(), 0)


# ══════════════════════════════════════════════════════════════════════
#  HUMAN-HOURS CHECK
# ══════════════════════════════════════════════════════════════════════

def within_human_hours():
    h = datetime.now().hour
    return HUMAN_START_HOUR <= h < HUMAN_END_HOUR


def seconds_until_human_hours():
    now = datetime.now()
    if now.hour < HUMAN_START_HOUR:
        target = now.replace(hour=HUMAN_START_HOUR, minute=0, second=0, microsecond=0)
    else:
        target = (now + timedelta(days=1)).replace(hour=HUMAN_START_HOUR, minute=0, second=0, microsecond=0)
    return max(0, int((target - now).total_seconds()))


# ══════════════════════════════════════════════════════════════════════
#  GRID GENERATION
# ══════════════════════════════════════════════════════════════════════

def iter_grid():
    for city, bbox in CITIES.items():
        lat_lo, lat_hi = bbox["lat"]
        lon_lo, lon_hi = bbox["lon"]
        lat = lat_lo
        while lat <= lat_hi:
            lon = lon_lo
            while lon <= lon_hi:
                yield (round(lat, 6), round(lon, 6), city)
                lon += GRID_STEP_DEG
            lat += GRID_STEP_DEG


def total_points():
    return sum(1 for _ in iter_grid())


# ══════════════════════════════════════════════════════════════════════
#  COMMANDS
# ══════════════════════════════════════════════════════════════════════

def cmd_probe(args):
    """Test a single coordinate end-to-end."""
    lat = args.lat if args.lat is not None else 12.9839082
    lon = args.lon if args.lon is not None else 77.65727079999999
    print(f"\nProbing ({lat}, {lon})…")
    t0 = time.time()
    mid, status, err = probe_point(lat, lon)
    dt = time.time() - t0
    print(f"  Status:      HTTP {status}")
    print(f"  Merchant:    {mid}")
    print(f"  Error kind:  {err or 'none'}")
    print(f"  Latency:     {dt:.2f}s")
    if mid:
        print(f"\n  ✅ Store found: {mid}")
    elif err == "out_of_service":
        print(f"\n  ℹ️  No store serves this point (out of service area)")
    elif err == "blocked":
        print(f"\n  🚫 BLOCKED — refresh auth_key and __cf_bm cookie in this file")
    else:
        print(f"\n  ⚠️  {err} — check network / API change")


def cmd_status(args):
    done = load_done_points()
    total = total_points()
    print(f"\n── Progress ──")
    print(f"  Grid points total:      {total:,}")
    print(f"  Completed:              {len(done):,}")
    print(f"  Remaining:              {total - len(done):,}")
    print(f"  Requests today:         {daily_count_today():,} / {DAILY_REQUEST_BUDGET:,}")
    print(f"  Within human hours:     {within_human_hours()}")

    if CHECKPOINT_PATH.exists():
        mid_set = set()
        with CHECKPOINT_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r.get("merchant_id"):
                        mid_set.add(r["merchant_id"])
                except Exception:
                    continue
        print(f"  Unique merchant_ids:    {len(mid_set):,}")


def cmd_scan(args):
    """Main scan loop — safe, resumable, self-throttling."""
    daily_budget = args.daily_budget or DAILY_REQUEST_BUDGET

    print(f"\n═══ Blinkit Safe Grid Scan ═══")
    print(f"  Grid step:         ~{GRID_STEP_DEG * 111_000:.0f} m")
    print(f"  Total points:      {total_points():,}")
    print(f"  Request delay:     {DELAY_MIN_SEC:.0f}–{DELAY_MAX_SEC:.0f}s (jitter)")
    print(f"  Break every:       {BREAK_EVERY_N} req → {BREAK_MIN_SEC:.0f}–{BREAK_MAX_SEC:.0f}s pause")
    print(f"  Daily budget:      {daily_budget:,} req")
    print(f"  Human hours:       {HUMAN_START_HOUR:02d}:00 – {HUMAN_END_HOUR:02d}:00 local")
    print(f"  Consecutive block: stop after {CONSECUTIVE_403_LIMIT}\n")

    done = load_done_points()
    requests_this_run = 0
    consecutive_blocks = 0

    try:
        for lat, lon, city in iter_grid():
            if (lat, lon) in done:
                continue

            # Budget check
            if daily_count_today() >= daily_budget:
                print(f"\n✅ Daily budget reached ({daily_budget} req). Resuming tomorrow.")
                return

            # Hours check
            if not within_human_hours():
                wait = seconds_until_human_hours()
                print(f"\n🌙 Outside human hours. Waiting {wait//3600}h {(wait%3600)//60}m.")
                time.sleep(wait)

            # Jitter before request
            delay = random.uniform(DELAY_MIN_SEC, DELAY_MAX_SEC)
            time.sleep(delay)

            mid, status, err = probe_point(lat, lon)
            bump_daily_count()
            requests_this_run += 1
            append_checkpoint(lat, lon, city, mid, err, status)
            done.add((lat, lon))

            if err == "blocked":
                consecutive_blocks += 1
                print(f"  ⚠️  {city} ({lat},{lon}): HTTP {status} — block #{consecutive_blocks}")
                if consecutive_blocks >= CONSECUTIVE_403_LIMIT:
                    print(f"\n🚫 {CONSECUTIVE_403_LIMIT} consecutive blocks. Sleeping {BACKOFF_403_SECONDS//3600}h.")
                    print(f"   After sleep, refresh auth_key + __cf_bm cookie, then rerun.")
                    time.sleep(BACKOFF_403_SECONDS)
                    return
            else:
                consecutive_blocks = 0
                tag = "✓" if mid else "·"
                print(f"  {tag} {city:<10} ({lat:8.4f},{lon:9.4f}) → {mid or 'unserved'}")

            # Long break every N
            if requests_this_run % BREAK_EVERY_N == 0:
                brk = random.uniform(BREAK_MIN_SEC, BREAK_MAX_SEC)
                print(f"\n  ☕ Taking {brk:.0f}s break (req #{requests_this_run})\n")
                time.sleep(brk)

    except KeyboardInterrupt:
        print(f"\n\n⏸  Interrupted. {requests_this_run} requests this session. Resume anytime — "
              f"checkpoint has all progress.")


def cmd_verify(args):
    """Sample-check that detected store centroids re-resolve to same merchant_id."""
    if not CHECKPOINT_PATH.exists():
        print("No checkpoint — run `scan` first.")
        return

    records = []
    with CHECKPOINT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("merchant_id"):
                    records.append(r)
            except Exception:
                continue

    if not records:
        print("No stores discovered yet.")
        return

    sample_size = min(args.sample_size, len(records))
    sample = random.sample(records, sample_size)
    print(f"\nVerifying {sample_size} random detections (re-probing, expecting same merchant_id)…\n")

    matches = 0
    mismatches = 0
    unserved = 0
    for i, rec in enumerate(sample, 1):
        time.sleep(random.uniform(DELAY_MIN_SEC, DELAY_MAX_SEC))
        new_mid, status, err = probe_point(rec["lat"], rec["lon"])
        if new_mid == rec["merchant_id"]:
            matches += 1
            mark = "✓"
        elif new_mid is None:
            unserved += 1
            mark = "·"
        else:
            mismatches += 1
            mark = "✗"
        print(f"  {mark} #{i}: ({rec['lat']},{rec['lon']})  "
              f"expected={rec['merchant_id']}  got={new_mid}")
        bump_daily_count()

    total = len(sample)
    print(f"\n── Verify Summary ──")
    print(f"  Matches:     {matches}/{total}  ({matches/total*100:.1f}%)")
    print(f"  Mismatches:  {mismatches}/{total}")
    print(f"  Unserved:    {unserved}/{total}")
    if mismatches == 0:
        print("  ✅ Store map is stable")
    elif mismatches / total < 0.05:
        print("  ⚠️  <5% mismatch — mostly stable, some boundary points")
    else:
        print("  ❌ High mismatch — grid may be too coarse for some areas")


def cmd_aggregate(args):
    """Build store_map.json + store_map.csv from checkpoint."""
    if not CHECKPOINT_PATH.exists():
        print("No checkpoint — run `scan` first.")
        return

    print("\n═══ Aggregating ═══")
    merchant_points = defaultdict(list)

    with CHECKPOINT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("merchant_id"):
                    merchant_points[r["merchant_id"]].append(
                        (r["lat"], r["lon"], r["city"])
                    )
            except Exception:
                continue

    if not merchant_points:
        print("  No stores found in checkpoint.")
        return

    stores = []
    for mid, pts in merchant_points.items():
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        cities = [p[2] for p in pts]
        city = max(set(cities), key=cities.count)

        stores.append({
            "merchant_id":             mid,
            "city":                    city,
            "representative_lat":      round(sum(lats) / len(lats), 6),
            "representative_lon":      round(sum(lons) / len(lons), 6),
            "num_discovery_points":    len(pts),
            "min_lat":                 round(min(lats), 6),
            "max_lat":                 round(max(lats), 6),
            "min_lon":                 round(min(lons), 6),
            "max_lon":                 round(max(lons), 6),
        })

    stores.sort(key=lambda s: (s["city"], s["merchant_id"]))
    STORE_MAP_JSON.write_text(json.dumps(stores, indent=2), encoding="utf-8")

    with STORE_MAP_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stores[0].keys()))
        w.writeheader()
        w.writerows(stores)

    # Summary
    by_city = defaultdict(int)
    for s in stores:
        by_city[s["city"]] += 1
    print(f"\n  Total unique stores: {len(stores):,}")
    print(f"  By city:")
    for c, n in sorted(by_city.items(), key=lambda x: -x[1]):
        print(f"    {c:<12} {n:>5}")

    ppc = sorted(s["num_discovery_points"] for s in stores)
    print(f"\n  Discovery points per store:")
    print(f"    min={ppc[0]}  median={ppc[len(ppc)//2]}  max={ppc[-1]}")
    low = [s for s in stores if s["num_discovery_points"] <= 1]
    if low:
        print(f"\n  ⚠️  {len(low)} stores detected at only 1 point — likely at boundary.")
        print(f"     These may need manual verification (see store_map.csv).")

    print(f"\n  Wrote {STORE_MAP_JSON}")
    print(f"  Wrote {STORE_MAP_CSV}")


def cmd_all(args):
    cmd_scan(args)
    if not args.no_verify:
        cmd_verify(argparse.Namespace(sample_size=20))
    cmd_aggregate(args)


# ══════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════

def main():
    p = argparse.ArgumentParser(description="Blinkit safe grid scanner")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_probe = sub.add_parser("probe", help="Test a single coordinate")
    p_probe.add_argument("--lat", type=float, default=None)
    p_probe.add_argument("--lon", type=float, default=None)
    p_probe.set_defaults(func=cmd_probe)

    p_scan = sub.add_parser("scan", help="Run the grid scan")
    p_scan.add_argument("--daily-budget", type=int, default=None)
    p_scan.set_defaults(func=cmd_scan)

    p_status = sub.add_parser("status", help="Show progress")
    p_status.set_defaults(func=cmd_status)

    p_verify = sub.add_parser("verify", help="Verify discovered stores")
    p_verify.add_argument("--sample-size", type=int, default=20)
    p_verify.set_defaults(func=cmd_verify)

    p_agg = sub.add_parser("aggregate", help="Build store_map from checkpoint")
    p_agg.set_defaults(func=cmd_aggregate)

    p_all = sub.add_parser("all", help="Scan + verify + aggregate")
    p_all.add_argument("--daily-budget", type=int, default=None)
    p_all.add_argument("--no-verify", action="store_true")
    p_all.set_defaults(func=cmd_all)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()