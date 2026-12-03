from curl_cffi import requests
import json
import time
import urllib.parse

# ── Session constants (from your captures) ──────────────────────────
AUTH_KEY         = "c761ec3633c22afad934fb17a66385c1c06c5472b4898b866b7306186d0bb477"
DEVICE_ID_HEADER = "d9bb312f9959d304"
SESSION_UUID     = "b9b89ed4-6b7d-439b-aa1b-fcd44b80965e"
LAT              = "12.9839082"
LON              = "77.65727079999999"
USER_AGENT       = ("Mozilla/5.0 (Linux; Android 16; Pixel 10) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/158.0.0.0 Mobile Safari/537.36")
COOKIE_STR       = (
    "gr_1_deviceId=9aa34bc5-7ff9-4000-84b9-4e2516e3746a; "
    "gr_1_locality=Bengaluru; gr_1_lat=12.9839082; "
    "gr_1_lon=77.65727079999999; gr_1_landmark=undefined; city=; "
    "__cf_bm=zt0vgjBLJQ5kg5fgXkxrNNMbt3IpOh4sphiRPdgQg1Q-1795556274.1361127-1.0.1.1-"
    "i3ZVAIRAhewEfn79thLuarP7xHeYoTmIzueRKgVoUBEMGx3tpThC3J_Kntyvg4lu4xYMHHbVDs6."
    "kaUPj5UloxqEDGNU.GapCH2Y6.yb2j1Mu5wIfN6nPlJlMJBfILMU; "
    "_cfuvid=pYGaiKu1tJRuio4oYZ4r2I3AempTyn0hcyejH224RZE-1795556328.4621775-1.0.1.1-"
    "a_R3N6qevZlXoSx3GARRst.Ajdc_b6rc.9CO4n0PB_o"
)

# ── Categories ──────────────────────────────────────────────────────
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
    # Add categories 2–5 here in the same shape
]

# ── Build the exact body your capture shows ─────────────────────────
def build_body(cat, offset, page_index):
    """Matches the DevTools payload — all scalars as strings, page_index 0-based."""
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
        "sort":                     "",                       # ← was "bestsellers"
        "total_entities_processed": str(page_index),
        "total_pagination_items":   str(cat["total_pagination_items"]),
        # Extra fields from your capture
        "applied_filters":          None,
        "postback_meta":            {},                       # ← expand in DevTools if 400
        "processed_product_ids":    None,
        "processed_rails":          {},
        "product_ids":              None,
        "shown_product_count":      offset,                   # tracks offset
    }

# ── Query string mirrors the body minus the 8 extra fields ──────────
def build_params(cat, offset, page_index):
    b = build_body(cat, offset, page_index)
    return {k: b[k] for k in (
        "offset", "limit", "collection_filters", "collection_group_id",
        "collection_name", "collection_properties", "collection_tags",
        "collection_uuid", "exclude_combos", "is_plp", "last_snippet_type",
        "last_widget_type", "oos_visibility", "page_index", "products",
        "sort", "total_entities_processed", "total_pagination_items",
    )}

# ── Headers ─────────────────────────────────────────────────────────
def build_headers(cat):
    return {
        "auth_key":              AUTH_KEY,
        "access_token":          "null",
        "app_client":            "consumer_web",
        "app_version":           "1010101010",
        "device_id":             DEVICE_ID_HEADER,
        "session_uuid":          SESSION_UUID,
        "lat":                   LAT,
        "lon":                   LON,
        "platform":              "mobile_web",
        "rn_bundle_version":     "1009003012",
        "web_app_version":       "1008010016",
        "content-type":          "application/json",
        "accept":                "*/*",
        "accept-language":       "en-US,en;q=0.6",
        "origin":                "https://blinkit.com",
        "referer":               f"https://blinkit.com/dc/?collection_uuid="
                                  f"{urllib.parse.quote(cat['collection_uuid'])}&is_plp=true",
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

# ── Paginate ────────────────────────────────────────────────────────
def scrape_category(cat):
    all_products, total_items = [], cat["total_pagination_items"]
    max_pages = (total_items // 10) + 2

    for page_number in range(1, max_pages + 1):
        offset     = (page_number - 1) * 10
        page_index = page_number - 1        # 0-based, matches your capture
        print(f"[{cat['name']}] page {page_number} (offset {offset})...", end=" ")

        resp = requests.post(
            "https://blinkit.com/v1/layout/listing_widgets?is_plp=true",
            params=build_params(cat, offset, page_index),
            headers=build_headers(cat),
            json=build_body(cat, offset, page_index),
            impersonate="chrome",
            timeout=30,
        )
        if resp.status_code != 200:
            print(f"HTTP {resp.status_code} → stop. {resp.text[:200]}")
            break

        snippets = resp.json().get("response", {}).get("snippets", [])
        products = [s for s in snippets
                    if s.get("widget_type") == "product_card_snippet_type_2"]
        if not products:
            print("no products → done.")
            break

        all_products.extend(products)
        print(f"+{len(products)} (total {len(all_products)}/{total_items})")

        if len(all_products) >= total_items:
            print("  hit total_pagination_items → done.")
            break
        time.sleep(3)

    return all_products

# ── Run ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    results = {cat["name"]: scrape_category(cat) for cat in CATEGORIES}
    print("\n══════ Summary ══════")
    for name, prods in results.items():
        print(f"  {name}: {len(prods)} products")

    if CATEGORIES:
        first = CATEGORIES[0]["name"]
        with open("products_sample.json", "w", encoding="utf-8") as f:
            json.dump(results[first], f, indent=2, ensure_ascii=False)
        print(f"\nSaved → products_sample.json")