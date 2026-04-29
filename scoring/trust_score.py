import json
import os
import re
from datetime import datetime

# ──────────────────────────────────────────────
# TRUST SCORE SYSTEM
# ──────────────────────────────────────────────
#
# Formula:
# Trust Score = f(
#     author_credibility,
#     citation_count,
#     domain_authority,
#     recency,
#     medical_disclaimer_presence
# )
#
# Final score range: 0.0 – 1.0
# ──────────────────────────────────────────────


# ──────────────────────────────────────────────
# KNOWN CREDIBLE AUTHORS / ORGANIZATIONS
# ──────────────────────────────────────────────

CREDIBLE_AUTHORS = [
    "jason brownlee", "andrew ng", "yann lecun", "geoffrey hinton",
    "yoshua bengio", "francois chollet", "sebastian raschka",
    "geeksforgeeks", "towards data science", "nature", "pubmed",
    "ncbi", "world health organization", "who", "cdc", "nih",
    "mit", "stanford", "harvard", "deepmind", "google brain",
    "openai", "anthropic", "microsoft research"
]

# ──────────────────────────────────────────────
# HIGH AUTHORITY DOMAINS
# ──────────────────────────────────────────────

HIGH_AUTHORITY_DOMAINS = [
    "pubmed.ncbi.nlm.nih.gov", "ncbi.nlm.nih.gov",
    "nature.com", "science.org", "thelancet.com",
    "nejm.org", "bmj.com", "jamanetwork.com",
    "ieee.org", "acm.org", "arxiv.org",
    "mit.edu", "stanford.edu", "harvard.edu",
    "who.int", "cdc.gov", "nih.gov",
    "towardsdatascience.com", "machinelearningmastery.com",
    "geeksforgeeks.org", "youtube.com", "youtu.be"
]

MEDIUM_AUTHORITY_DOMAINS = [
    "medium.com", "dev.to", "hashnode.com",
    "kdnuggets.com", "analyticsvidhya.com",
    "datacamp.com", "coursera.org", "udemy.com",
    "github.com", "stackoverflow.com", "reddit.com"
]

LOW_AUTHORITY_DOMAINS = [
    "blogspot.com", "wordpress.com", "wix.com",
    "weebly.com", "tumblr.com"
]

# ──────────────────────────────────────────────
# MEDICAL DISCLAIMER KEYWORDS
# ──────────────────────────────────────────────

MEDICAL_DISCLAIMER_KEYWORDS = [
    "consult a doctor", "consult your physician",
    "not medical advice", "for informational purposes only",
    "seek professional advice", "medical professional",
    "this is not a substitute", "disclaimer",
    "peer reviewed", "clinical study", "randomized controlled"
]

# ──────────────────────────────────────────────
# SPAM / LOW QUALITY SIGNALS
# ──────────────────────────────────────────────

SPAM_SIGNALS = [
    "click here", "buy now", "limited offer", "earn money",
    "make money fast", "free gift", "100% guaranteed",
    "miracle cure", "doctors hate", "one weird trick"
]


# ══════════════════════════════════════════════
# SCORING COMPONENTS
# ══════════════════════════════════════════════

# ──────────────────────────────────────────────
# 1. AUTHOR CREDIBILITY (0.0 – 1.0)
# ──────────────────────────────────────────────

def score_author_credibility(author, source_type):
    """
    Score based on author name recognition and source type.

    Rules:
    - Unknown author       → 0.3 (penalty but not zero)
    - Known credible author → 0.9
    - PubMed always has verified authors → boosted
    - Multiple authors     → average credibility boosted slightly
    """
    if not author or author.strip().lower() in ["unknown", "", "none"]:
        # Missing author penalty
        if source_type == "pubmed":
            return 0.6   # PubMed articles without named authors still credible
        return 0.3

    author_lower = author.lower()

    # Check against known credible list
    for known in CREDIBLE_AUTHORS:
        if known in author_lower:
            return 0.9

    # PubMed source — authors are verified researchers
    if source_type == "pubmed":
        return 0.8

    # YouTube channel — moderate credibility
    if source_type == "youtube":
        return 0.5

    # Blog with named author — moderate
    return 0.6


# ──────────────────────────────────────────────
# 2. CITATION COUNT (0.0 – 1.0)
# ──────────────────────────────────────────────

def score_citation_count(source_type, content_chunks):
    """
    Estimate citation score based on source type and reference signals.

    Rules:
    - PubMed articles      → high score (peer reviewed)
    - Content with references → moderate boost
    - Blogs / YouTube      → lower base score
    """
    full_text = " ".join(content_chunks).lower()

    # Count reference signals in content
    reference_signals = ["et al", "doi", "pmid", "cited by", "reference", "bibliography", "j."]
    signal_count = sum(1 for s in reference_signals if s in full_text)

    if source_type == "pubmed":
        base = 0.85
    elif source_type == "youtube":
        base = 0.4
    else:  # blog
        base = 0.45

    # Boost for reference signals found in content
    boost = min(signal_count * 0.05, 0.15)
    return min(base + boost, 1.0)


# ──────────────────────────────────────────────
# 3. DOMAIN AUTHORITY (0.0 – 1.0)
# ──────────────────────────────────────────────

def score_domain_authority(source_url):
    """
    Score based on known domain reputation.

    Rules:
    - High authority domain  → 0.9
    - Medium authority       → 0.65
    - Low authority          → 0.3
    - Unknown domain         → 0.4
    """
    url_lower = source_url.lower()

    for domain in HIGH_AUTHORITY_DOMAINS:
        if domain in url_lower:
            return 0.9

    for domain in MEDIUM_AUTHORITY_DOMAINS:
        if domain in url_lower:
            return 0.65

    for domain in LOW_AUTHORITY_DOMAINS:
        if domain in url_lower:
            return 0.3

    return 0.4  # Unknown domain


# ──────────────────────────────────────────────
# 4. RECENCY SCORE (0.0 – 1.0)
# ──────────────────────────────────────────────

def score_recency(published_date):
    """
    Score based on how recent the content is.

    Rules:
    - Published within 1 year  → 1.0
    - 1–2 years old            → 0.8
    - 2–4 years old            → 0.65
    - 4–7 years old            → 0.5
    - 7–10 years old           → 0.35
    - Over 10 years old        → 0.2
    - Unknown date             → 0.4 (penalty)
    """
    if not published_date or published_date.strip().lower() in ["unknown", "", "none"]:
        return 0.4  # Missing date penalty

    # Try to extract year from date string
    year_match = re.search(r'\b(19|20)\d{2}\b', str(published_date))
    if not year_match:
        return 0.4

    pub_year = int(year_match.group())
    current_year = datetime.now().year
    age = current_year - pub_year

    if age <= 1:
        return 1.0
    elif age <= 2:
        return 0.8
    elif age <= 4:
        return 0.65
    elif age <= 7:
        return 0.5
    elif age <= 10:
        return 0.35
    else:
        return 0.2


# ──────────────────────────────────────────────
# 5. MEDICAL DISCLAIMER PRESENCE (0.0 – 1.0)
# ──────────────────────────────────────────────

def score_medical_disclaimer(source_type, content_chunks):
    """
    Check if medical content has appropriate disclaimers.

    Rules:
    - PubMed (peer reviewed) → always gets full score
    - Blog/YouTube with disclaimer keywords → boosted
    - Blog/YouTube without disclaimer → penalty only if medical content
    """
    if source_type == "pubmed":
        return 1.0  # Peer-reviewed = inherently credible

    full_text = " ".join(content_chunks).lower()

    # Check for medical content signals
    medical_signals = ["health", "medical", "disease", "treatment", "symptom",
                       "diagnosis", "medicine", "drug", "therapy", "clinical"]
    is_medical_content = any(signal in full_text for signal in medical_signals)

    # Check for disclaimer presence
    has_disclaimer = any(kw in full_text for kw in MEDICAL_DISCLAIMER_KEYWORDS)

    if is_medical_content and has_disclaimer:
        return 0.85
    elif is_medical_content and not has_disclaimer:
        return 0.3   # Medical content without disclaimer — penalty
    elif not is_medical_content:
        return 0.75  # Non-medical content — neutral

    return 0.5


# ──────────────────────────────────────────────
# ABUSE PREVENTION CHECKS
# ──────────────────────────────────────────────

def check_abuse_signals(source_url, author, content_chunks):
    """
    Detect manipulation signals and return a penalty multiplier.

    Returns:
        float: multiplier between 0.5 – 1.0
        - 1.0 = no abuse detected
        - 0.5 = severe abuse detected
    """
    penalty = 1.0
    full_text = " ".join(content_chunks).lower()
    flags = []

    # 1. SEO spam detection — too many spam signals
    spam_count = sum(1 for s in SPAM_SIGNALS if s in full_text)
    if spam_count >= 3:
        penalty -= 0.25
        flags.append(f"SEO spam signals detected ({spam_count})")

    # 2. Fake author check — generic names or no author
    if author and author.lower() in ["admin", "user", "anonymous", "webmaster", "editor"]:
        penalty -= 0.15
        flags.append("Suspicious author name")

    # 3. Misleading medical content — medical claims without disclaimer
    medical_claims = ["cures", "miracle", "guaranteed cure", "100% effective", "doctors hate"]
    if any(claim in full_text for claim in medical_claims):
        penalty -= 0.2
        flags.append("Misleading medical claims detected")

    # 4. Very short content — likely low effort
    total_words = len(full_text.split())
    if total_words < 100:
        penalty -= 0.1
        flags.append(f"Very short content ({total_words} words)")

    # 5. Low authority domain with medical content
    medical_signals = ["health", "cure", "treatment", "disease"]
    is_medical = any(s in full_text for s in medical_signals)
    domain_score = score_domain_authority(source_url)
    if is_medical and domain_score < 0.5:
        penalty -= 0.15
        flags.append("Medical content on low-authority domain")

    # Floor: minimum multiplier is 0.5
    penalty = max(penalty, 0.5)

    if flags:
        print(f"  ⚠️  Abuse flags: {flags}")
    else:
        print(f"  ✅ No abuse signals detected")

    return penalty


# ══════════════════════════════════════════════
# MAIN TRUST SCORE CALCULATOR
# ══════════════════════════════════════════════

def calculate_trust_score(record):
    """
    Calculate final trust score for a single scraped record.

    Weights:
        author_credibility         → 25%
        citation_count             → 20%
        domain_authority           → 25%
        recency                    → 20%
        medical_disclaimer         → 10%

    Final score is then multiplied by abuse_prevention_multiplier.
    """
    source_url    = record.get("source_url", "")
    source_type   = record.get("source_type", "blog")
    author        = record.get("author", "Unknown")
    published_date= record.get("published_date", "Unknown")
    content_chunks= record.get("content_chunks", [])

    print(f"\n📊 Scoring: {source_url[:60]}...")

    # ── Component Scores ──
    author_score      = score_author_credibility(author, source_type)
    citation_score    = score_citation_count(source_type, content_chunks)
    domain_score      = score_domain_authority(source_url)
    recency_score     = score_recency(published_date)
    disclaimer_score  = score_medical_disclaimer(source_type, content_chunks)

    # ── Weighted Sum ──
    weights = {
        "author_credibility":          0.25,
        "citation_count":              0.20,
        "domain_authority":            0.25,
        "recency":                     0.20,
        "medical_disclaimer_presence": 0.10,
    }

    raw_score = (
        author_score     * weights["author_credibility"] +
        citation_score   * weights["citation_count"] +
        domain_score     * weights["domain_authority"] +
        recency_score    * weights["recency"] +
        disclaimer_score * weights["medical_disclaimer_presence"]
    )

    # ── Abuse Prevention Multiplier ──
    abuse_multiplier = check_abuse_signals(source_url, author, content_chunks)

    # ── Final Score ──
    final_score = round(raw_score * abuse_multiplier, 2)

    print(f"  Author Credibility : {author_score}")
    print(f"  Citation Score     : {citation_score}")
    print(f"  Domain Authority   : {domain_score}")
    print(f"  Recency Score      : {recency_score}")
    print(f"  Medical Disclaimer : {disclaimer_score}")
    print(f"  Abuse Multiplier   : {abuse_multiplier}")
    print(f"  ✅ FINAL TRUST SCORE: {final_score}")

    return final_score


# ══════════════════════════════════════════════
# APPLY SCORES TO ALL JSON FILES
# ══════════════════════════════════════════════

def apply_trust_scores(input_files, output_file="output/scraped_data.json"):
    """
    Load all scraped JSON files, apply trust scores,
    and save combined output.
    """
    all_records = []

    for filepath in input_files:
        if not os.path.exists(filepath):
            print(f"⚠️  File not found: {filepath}")
            continue

        with open(filepath, "r", encoding="utf-8") as f:
            records = json.load(f)

        for record in records:
            score = calculate_trust_score(record)
            record["trust_score"] = score
            all_records.append(record)

    # Save combined output
    os.makedirs("output", exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_records, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Trust scores applied to {len(all_records)} records.")
    print(f"✅ Saved combined data to {output_file}")
    return all_records


# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────

if __name__ == "__main__":
    input_files = [
        "output/blogs.json",
        "output/youtube.json",
        "output/pubmed.json",
    ]
    apply_trust_scores(input_files)