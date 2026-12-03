"""
Extract 3 categories from verified dark store at (28.4, 76.912) → merchant 35588.

Categories:
  - Atta, Rice & Dal      (~85 items,  9 pages)
  - Oil, Ghee & Masala    (~180 items, 18 pages)
  - Dairy, Bread & Eggs   (~22 items,  3 pages)

Total: ~30 requests, ~2 minutes wall time.

Outputs:
  extracted_35588.json    — full structured data
  extracted_35588.csv     — flat CSV for Excel
  summary_35588.txt       — human-readable summary
"""

import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    from curl_cffi import requests
except ImportError:
    print("pip install curl-cffi")
    sys.exit(1)

# ══════════════════════════════════════════════════════════════════════
#  TARGET — verified served coordinate
# ══════════════════════════════════════════════════════════════════════

LAT                    = 28.4
LON                    = 76.912
EXPECTED_MERCHANT_ID   = "35588"     # sanity-check on page 1 of each category
REQUEST_DELAY_SEC      = 2.0

# ══════════════════════════════════════════════════════════════════════
#  CREDENTIALS — from your fresh browser session
# ══════════════════════════════════════════════════════════════════════

AUTH_KEY     = "c761ec3633c22afad934fb17a66385c1c06c5472b4898b866b7306186d0bb477"
DEVICE_ID    = "659001988fa888f8"
SESSION_UUID = "1983481b-8d27-416d-84b0-9411c261a175"
USER_AGENT   = ("Mozilla/5.0 (Linux; Android 16; Pixel 10) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/157.0.0.0 Mobile Safari/537.36")
COOKIE_STR = (
    "gr_1_deviceId=7012aa29-9839-4c9e-967e-d430c56dbde2; "
    "gr_1_locality=Delhi; gr_1_lat=28.4; "
    "gr_1_lon=76.912; "
    "gr_1_landmark=Delhi%2C%20India; "
    "city=; "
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
#  CATEGORIES
# ══════════════════════════════════════════════════════════════════════

CATEGORIES = [
    {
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
    },
    {
        "name": "Oil, Ghee & Masala",
        "l1_cat_id": 917,
        "collection_group_id": "18687",
        "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNTY=",
        "collection_tags": [
            {"Id": 14246, "Name": "hpc_cooking_essentials"},
            {"Id": 14651, "Name": "hpc_combined_grid"},
        ],
        "collection_properties": [
            {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
            {"id": 109,  "name": "cms_grouping_id",            "value": "18687"},
        ],
        "total_pagination_items": 180,
    },
    {
        "name": "Dairy, Bread & Eggs",
        "l1_cat_id": 922,
        "collection_group_id": "11591",
        "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNTU=",
        "collection_tags": [
            {"Id": 14651, "Name": "hpc_combined_grid"},
            {"Id": 14246, "Name": "hpc_cooking_essentials"},
            {"Id": 16501, "Name": "amtc_top_ctr_categories"},
        ],
        "collection_properties": [
            {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
            {"id": 109,  "name": "cms_grouping_id",            "value": "11591"},
        ],
        "total_pagination_items": 22,
    },
    
{
  "name": "Vegetables & Fruits",
  "l1_cat_id": 3989,
  "collection_group_id": "90651",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNzE=",
  "collection_tags": [
    {"Id": 16501, "Name": "amtc_top_ctr_categories"},
    {"Id": 14246, "Name": "hpc_cooking_essentials"},
    {"Id": 14651, "Name": "hpc_combined_grid"}
  ],
  "collection_properties": [
    {"id": 10331, "name": "Aspirational cards", "value": "true"},
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "false"},
    {"id": 109, "name": "cms_grouping_id", "value": "90651"}
  ],
  "total_pagination_items": 267,
  "fetch_target": 267
},

{
  "name": "Bakery & Biscuits",
  "l1_cat_id": 28,
  "collection_group_id": "11527",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNTQ=",
  "collection_tags": [
    {"Id": 14651, "Name": "hpc_combined_grid"},
    {"Id": 14246, "Name": "hpc_cooking_essentials"},
    {"Id": 16501, "Name": "amtc_top_ctr_categories"}
  ],
  "collection_properties": [
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
    {"id": 109, "name": "cms_grouping_id", "value": "11527"}
  ],
  "total_pagination_items": 267,
  "fetch_target": 267
},   
{
  "name": "Dry Fruits & Cereals",
  "l1_cat_id": 2381,
  "collection_group_id": "11599",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNTM=",
  "collection_tags": [
    {"Id": 14246, "Name": "hpc_cooking_essentials"},
    {"Id": 14651, "Name": "hpc_combined_grid"}
  ],
  "collection_properties": [
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
    {"id": 109, "name": "cms_grouping_id", "value": "11599"}
  ],
  "total_pagination_items": 430,
  "fetch_target": 215
},
{
  "name": "Chicken, Meat & Fish",
  "l1_cat_id": 1362,
  "collection_group_id": "11537",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNTI=",
  "collection_tags": [
    {"Id": 14246, "Name": "hpc_cooking_essentials"},
    {"Id": 14651, "Name": "hpc_combined_grid"}
  ],
  "collection_properties": [
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
    {"id": 109, "name": "cms_grouping_id", "value": "11537"}
  ],
  "total_pagination_items": 46,
  "fetch_target": 46
},
{
  "name": "Kitchenware & Appliances",
  "l1_cat_id": 8100,
  "collection_group_id": "620088",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTI5ODI=",
  "collection_tags": [
    {"Id": 14246, "Name": "hpc_cooking_essentials"},
    {"Id": 14651, "Name": "hpc_combined_grid"}
  ],
  "collection_properties": [
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
    {"id": 109, "name": "cms_grouping_id", "value": "620088"}
  ],
  "total_pagination_items": 35,
  "fetch_target": 35
},
{
  "name": "Chips & Namkeen",
  "l1_cat_id": 940,
  "collection_group_id": "11402",
  "collection_uuid": "OTg3NjU0MzIxMjM0NTMzNjg=",
  "collection_tags": [
    {"Id": 16501, "Name": "amtc_top_ctr_categories"},
    {"Id": 14248, "Name": "hpc_drinks_and_snacks"},
    {"Id": 14651, "Name": "hpc_combined_grid"}
  ],
  "collection_properties": [
    {"id": 4179, "name": "NEXT_PRODUCT_RECOMMENDATION", "value": "true"},
    {"id": 109, "name": "cms_grouping_id", "value": "11402"}
  ],
  "total_pagination_items": 532,
  "fetch_target": 266
}



]

# ══════════════════════════════════════════════════════════════════════
#  HTTP
# ══════════════════════════════════════════════════════════════════════

_SESSION = requests.Session(impersonate="chrome")


def build_headers():
    return {
        "auth_key":              AUTH_KEY,
        "access_token":          "null",
        "app_client":            "consumer_web",
        "app_version":           "1010101010",
        "device_id":             DEVICE_ID,
        "session_uuid":          SESSION_UUID,
        "lat":                   f"{LAT}",
        "lon":                   f"{LON}",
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
        "sec-ch-ua":             '"Chromium";v="157", "Not.A/Brand";v="24", "Brave";v="157"',
        "sec-ch-ua-mobile":      "?1",
        "sec-ch-ua-platform":    '"Android"',
        "sec-fetch-dest":        "empty",
        "sec-fetch-mode":        "cors",
        "sec-fetch-site":        "same-origin",
        "sec-gpc":               "1",
        "x-age-consent-granted": "false",
    }


def build_body(cat, offset, page_index):
    return {
        "offset":                   str(offset),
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
        "page_index":               str(page_index),
        "products":                 "[]",
        "sort":                     "",
        "total_entities_processed": str(page_index),
        "total_pagination_items":   str(cat["total_pagination_items"]),
        "applied_filters":          None,
        "postback_meta":            {},
        "processed_product_ids":    None,
        "processed_rails":          {},
        "product_ids":              None,
        "shown_product_count":      offset,
    }


def build_params(cat, offset, page_index):
    b = build_body(cat, offset, page_index)
    return {k: b[k] for k in (
        "offset", "limit", "collection_filters", "collection_group_id",
        "collection_name", "collection_properties", "collection_tags",
        "collection_uuid", "exclude_combos", "is_plp", "last_snippet_type",
        "last_widget_type", "oos_visibility", "page_index", "products",
        "sort", "total_entities_processed", "total_pagination_items",
    )}


def fetch_page(cat, offset, page_index):
    return _SESSION.post(
        "https://blinkit.com/v1/layout/listing_widgets",
        params=build_params(cat, offset, page_index),
        headers=build_headers(),
        json=build_body(cat, offset, page_index),
        timeout=30,
    )


# ══════════════════════════════════════════════════════════════════════
#  Flatten
# ══════════════════════════════════════════════════════════════════════

def _txt(obj, default=None):
    if isinstance(obj, dict):
        return obj.get("text", default)
    return default


def _price(obj):
    t = _txt(obj)
    if not t:
        return None
    digits = "".join(c for c in t if c.isdigit() or c == ".")
    try:
        return float(digits)
    except ValueError:
        return None


def flatten(snippet, cat_name):
    d = snippet.get("data", {})
    tracking = snippet.get("tracking", {})
    attrs = tracking.get("common_attributes", {}) or {}

    return {
        "category":         cat_name,
        "merchant_id":      d.get("merchant_id") or d.get("meta", {}).get("merchant_id"),
        "lat":              LAT,
        "lon":              LON,
        "product_id":       d.get("product_id") or d.get("identity", {}).get("id"),
        "group_id":         d.get("group_id"),
        "name":             _txt(d.get("name")),
        "display_name":     _txt(d.get("display_name")),
        "brand":            _txt(d.get("brand_name")),
        "variant":          _txt(d.get("variant")),
        "unit_price":       _txt(d.get("unit_price")),
        "mrp":              _price(d.get("mrp")),
        "price":            _price(d.get("normal_price")),
        "offer_pct":        _txt(d.get("offer_tag", {}).get("title")) if d.get("offer_tag") else None,
        "inventory":        d.get("inventory"),
        "is_sold_out":      d.get("is_sold_out"),
        "rating":           (d.get("rating", {}).get("bar", {}).get("value")
                             if d.get("rating") else None),
        "rating_count":     (_txt(d.get("rating", {}).get("bar", {}).get("title"))
                             if d.get("rating") else None),
        "image_url":        d.get("image", {}).get("url"),
        "widget_position":  attrs.get("widget_position"),
        "product_position": attrs.get("product_position"),
        "is_ad":            attrs.get("badge") == "AD",
        "ads_campaign_id":  attrs.get("ads_campaign_id"),
    }


# ══════════════════════════════════════════════════════════════════════
#  Scrape
# ══════════════════════════════════════════════════════════════════════


def scrape_category(cat, max_products=None):
    all_products = []
    seen_product_ids = set()

    total = cat["total_pagination_items"]
    target = max_products if max_products is not None else total

    limit = 10
    max_pages = (target // limit) + 2
    observed_merchant = None

    for page_num in range(1, max_pages + 1):

        # Stop once the target number of unique products is reached
        remaining = target - len(all_products)

        if remaining <= 0:
            break

        current_limit = min(limit, remaining)

        offset = (page_num - 1) * limit
        page_index = page_num - 1

        try:
            resp = fetch_page(cat, offset, page_index)

        except Exception as e:
            print(f"    page {page_num}: exception {type(e).__name__}: {e}")
            break

        if resp.status_code == 403:
            print(f"    page {page_num}: HTTP 403 — credentials expired")
            return None

        if resp.status_code == 400:
            print(f"    page {page_num}: HTTP 400 — {resp.text[:120]}")
            return None

        if resp.status_code != 200:
            print(f"    page {page_num}: HTTP {resp.status_code}")
            break

        try:
            data = resp.json()
        except Exception as e:
            print(f"    page {page_num}: bad JSON ({type(e).__name__}) — stopping")
            break

        response_obj = data.get("response") or {}
        snippets = response_obj.get("snippets") or []
        if not isinstance(snippets, list):
            print(f"    page {page_num}: unexpected snippets type "
                  f"{type(snippets).__name__} — stopping")
            break

        products = [
            s for s in snippets
            if isinstance(s, dict)
            and s.get("widget_type") == "product_card_snippet_type_2"
        ]

        if not products:
            print(f"    page {page_num}: 0 products → done")
            break

        added = 0

        for s in products:

            row = flatten(s, cat["name"])

            # Deduplicate using product ID
            product_id = row.get("product_id")

            if product_id is not None:
                if product_id in seen_product_ids:
                    continue

                seen_product_ids.add(product_id)

            if len(all_products) >= target:
                break

            all_products.append(row)
            added += 1

            if (observed_merchant is None
                    and not row.get("is_ad")
                    and row.get("merchant_id")):
                observed_merchant = row["merchant_id"]

        print(
            f"    page {page_num}: +{added} "
            f"(total {len(all_products)}/{target})"
        )

        if len(all_products) >= target:
            print(f"    🎯 Target reached: {target} products")
            break

        if added == 0:
            print(f"    page {page_num}: no new unique products → stopping")
            break

        time.sleep(REQUEST_DELAY_SEC)

    if observed_merchant and observed_merchant != EXPECTED_MERCHANT_ID:
        print(
            f"    ⚠️ merchant_id mismatch: got {observed_merchant}, "
            f"expected {EXPECTED_MERCHANT_ID}"
        )

    elif observed_merchant:
        print(f"    ✅ merchant_id confirmed: {observed_merchant}")

    print(
        f"    📦 Final: {len(all_products)} unique products "
        f"(target: {target}, category total: {total})"
    )

    return all_products


# ══════════════════════════════════════════════════════════════════════
#  Main
# ══════════════════════════════════════════════════════════════════════

def main():
    print(f"\n═══ Blinkit extraction ═══")
    print(f"Coordinate:    ({LAT}, {LON})")
    print(f"Expected store: {EXPECTED_MERCHANT_ID}")
    print(f"Device:        {DEVICE_ID}")
    print(f"Session:       {SESSION_UUID[:8]}...\n")

    results = {}

    for cat in CATEGORIES:
        target = cat.get("fetch_target", cat["total_pagination_items"])
        print(
            f"[{cat['name']}] "
            f"(total: {cat['total_pagination_items']}, "
            f"target: {target})"
        )
        products = scrape_category(cat, max_products=target)
        if products is None:
            print(f"  ❌ failed — aborting remaining categories\n")
            break
        results[cat["name"]] = products
        print(f"  ✅ {len(products)} products\n")

    if not results:
        print("No data extracted. Check credentials and coordinate.")
        return

    # JSON
    json_out = Path("extracted_35588.json")
    json_out.write_text(json.dumps({
        "coordinate": {"lat": LAT, "lon": LON},
        "expected_merchant_id": EXPECTED_MERCHANT_ID,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "category_counts": {name: len(items) for name, items in results.items()},
        "products": results,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # CSV
    csv_out = Path("extracted_35588.csv")
    flat_rows = [row for items in results.values() for row in items]
    if flat_rows:
        with csv_out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(flat_rows[0].keys()))
            w.writeheader()
            w.writerows(flat_rows)

    # Summary
    summary_out = Path("summary_35588.txt")
    lines = [
        f"Blinkit extraction summary",
        f"Coordinate:    ({LAT}, {LON})",
        f"Expected store: {EXPECTED_MERCHANT_ID}",
        f"Extracted at:  {datetime.now(timezone.utc).isoformat()}",
        f"",
    ]
    total_items = 0
    for name, items in results.items():
        total_items += len(items)
        lines.append(f"{name}")
        lines.append(f"  Products extracted: {len(items)}")
        if items:
            brands = {}
            prices = []
            oos = 0
            ads = 0
            for it in items:
                if it["brand"]:
                    brands[it["brand"]] = brands.get(it["brand"], 0) + 1
                if it["price"]:
                    prices.append(it["price"])
                if it["is_sold_out"]:
                    oos += 1
                if it["is_ad"]:
                    ads += 1
            lines.append(f"  Unique brands:      {len(brands)}")
            lines.append(f"  Price range:        ₹{min(prices):.0f} – ₹{max(prices):.0f}"
                         if prices else "  Price range:        n/a")
            lines.append(f"  Out of stock:       {oos}")
            lines.append(f"  Ad placements:      {ads}")
            top = sorted(brands.items(), key=lambda x: -x[1])[:3]
            if top:
                lines.append(f"  Top brands:         " +
                             ", ".join(f"{b} ({n})" for b, n in top))
        lines.append("")
    lines.append(f"TOTAL: {total_items} products across {len(results)} categories")
    summary_out.write_text("\n".join(lines), encoding="utf-8")

    # Console summary
    print(f"\n═══ Summary ═══")
    print(f"  Coordinate:     ({LAT}, {LON})")
    print(f"  Expected store: {EXPECTED_MERCHANT_ID}")
    total = 0
    for name, items in results.items():
        print(f"  {name:<24}  {len(items):>4} products")
        total += len(items)
    print(f"  {'TOTAL':<24}  {total:>4} products")
    print(f"\n  Wrote {json_out}")
    print(f"  Wrote {csv_out}")
    print(f"  Wrote {summary_out}")


if __name__ == "__main__":
    main()