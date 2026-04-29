import json
import os
import sys
import time

# ──────────────────────────────────────────────
# ADD PROJECT ROOT TO PATH
# ──────────────────────────────────────────────
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scraper.blog_scraper import scrape_all_blogs
from scraper.youtube_scraper import scrape_all_youtube
from scraper.pubmed_scraper import scrape_all_pubmed
from scoring.trust_score import calculate_trust_score

# ──────────────────────────────────────────────
# OUTPUT PATHS
# ──────────────────────────────────────────────

OUTPUT_DIR = "output"
FINAL_OUTPUT = os.path.join(OUTPUT_DIR, "scraped_data.json")


# ──────────────────────────────────────────────
# HELPER: Print Section Banner
# ──────────────────────────────────────────────

def banner(title):
    print("\n" + "=" * 55)
    print(f"  {title}")
    print("=" * 55)


# ──────────────────────────────────────────────
# STEP 1: Run All Scrapers
# ──────────────────────────────────────────────

def run_all_scrapers():
    all_records = []

    # ── Blogs ──
    banner("STEP 1/3 — Scraping Blog Posts")
    try:
        blogs = scrape_all_blogs()
        print(f"\n  Blogs scraped: {len(blogs)}")
        all_records.extend(blogs)
    except Exception as e:
        print(f"  ERROR in blog scraper: {e}")

    time.sleep(1)

    # ── YouTube ──
    banner("STEP 2/3 — Scraping YouTube Videos")
    try:
        videos = scrape_all_youtube()
        print(f"\n  Videos scraped: {len(videos)}")
        all_records.extend(videos)
    except Exception as e:
        print(f"  ERROR in YouTube scraper: {e}")

    time.sleep(1)

    # ── PubMed ──
    banner("STEP 3/3 — Scraping PubMed Articles")
    try:
        articles = scrape_all_pubmed()
        print(f"\n  Articles scraped: {len(articles)}")
        all_records.extend(articles)
    except Exception as e:
        print(f"  ERROR in PubMed scraper: {e}")

    return all_records


# ──────────────────────────────────────────────
# STEP 2: Apply Trust Scores
# ──────────────────────────────────────────────

def apply_all_trust_scores(records):
    banner("APPLYING TRUST SCORES TO ALL RECORDS")

    for record in records:
        try:
            score = calculate_trust_score(record)
            record["trust_score"] = score
        except Exception as e:
            print(f"  ERROR scoring {record.get('source_url', '?')}: {e}")
            record["trust_score"] = 0.0

    return records


# ──────────────────────────────────────────────
# STEP 3: Save Final Combined Output
# ──────────────────────────────────────────────

def save_final_output(records):
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with open(FINAL_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print(f"\n  Saved {len(records)} records to {FINAL_OUTPUT}")


# ──────────────────────────────────────────────
# STEP 4: Print Summary Report
# ──────────────────────────────────────────────

def print_summary(records):
    banner("FINAL SUMMARY REPORT")

    total = len(records)
    print(f"\n  Total Sources Scraped : {total}")
    print(f"  {'─' * 50}")
    print(f"  {'#':<4} {'Type':<10} {'Trust':>7}  {'Title'}")
    print(f"  {'─' * 50}")

    for i, r in enumerate(records, 1):
        title = r.get("title", r.get("source_url", "Unknown"))
        title = title[:35] + "..." if len(title) > 35 else title
        source_type = r.get("source_type", "?").upper()
        trust = r.get("trust_score", "N/A")
        print(f"  {i:<4} {source_type:<10} {trust:>7}  {title}")

    print(f"  {'─' * 50}")

    # Average score
    scores = [r["trust_score"] for r in records if isinstance(r.get("trust_score"), float)]
    if scores:
        avg = round(sum(scores) / len(scores), 2)
        highest = max(scores)
        lowest = min(scores)
        print(f"\n  Average Trust Score : {avg}")
        print(f"  Highest Score       : {highest}")
        print(f"  Lowest Score        : {lowest}")

    print(f"\n  Output saved to     : {FINAL_OUTPUT}")
    print("\n" + "=" * 55)
    print("  PIPELINE COMPLETE!")
    print("=" * 55 + "\n")


# ──────────────────────────────────────────────
# MAIN ENTRY POINT
# ──────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("   MULTI-SOURCE WEB SCRAPER + TRUST SCORE PIPELINE")
    print("=" * 55)

    # Step 1: Scrape all sources
    all_records = run_all_scrapers()

    if not all_records:
        print("\n  No records scraped. Exiting.")
        sys.exit(1)

    # Step 2: Apply trust scores
    scored_records = apply_all_trust_scores(all_records)

    # Step 3: Save combined output
    save_final_output(scored_records)

    # Step 4: Print summary
    print_summary(scored_records)
