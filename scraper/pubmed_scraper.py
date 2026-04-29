import requests
from bs4 import BeautifulSoup
import json
import os
import re
from langdetect import detect
import time

# ──────────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────────

# PubMed article IDs (just the number from the URL)
PUBMED_IDS = ["19842886"]

# NCBI E-utilities API base URLs (free, no key needed)
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ResearchBot/1.0; mailto:student@example.com)"
}

# ──────────────────────────────────────────────
# HELPER: Clean text
# ──────────────────────────────────────────────

def clean_text(text):
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


# ──────────────────────────────────────────────
# HELPER: Chunk content
# ──────────────────────────────────────────────

def chunk_content(text, max_chunk_size=500):
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    chunks = []
    current_chunk = ""

    for para in paragraphs:
        if len(current_chunk) + len(para) <= max_chunk_size:
            current_chunk += " " + para
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = para

    if current_chunk:
        chunks.append(current_chunk.strip())

    return chunks


# ──────────────────────────────────────────────
# HELPER: Detect language
# ──────────────────────────────────────────────

def detect_language(text):
    try:
        return detect(text[:500])
    except Exception:
        return "unknown"


# ──────────────────────────────────────────────
# HELPER: Topic Tagging
# ──────────────────────────────────────────────

TOPIC_KEYWORDS = {
    "AI": ["artificial intelligence", "ai", "machine learning", "deep learning"],
    "Healthcare": ["healthcare", "medical", "clinical", "patient", "disease", "treatment"],
    "Genomics": ["genome", "genomics", "dna", "rna", "gene", "sequencing"],
    "Neuroscience": ["brain", "neural", "neuron", "cognitive", "neurological"],
    "Drug Research": ["drug", "therapy", "pharmaceutical", "dosage", "clinical trial"],
    "Epidemiology": ["epidemiology", "prevalence", "incidence", "population", "cohort"],
    "Bioinformatics": ["bioinformatics", "computational biology", "protein", "sequence"],
    "Data Science": ["data analysis", "statistics", "regression", "dataset"],
    "NLP": ["natural language", "text mining", "nlp", "information extraction"],
    "Public Health": ["public health", "mortality", "morbidity", "vaccination", "pandemic"],
}

def auto_tag(text):
    text_lower = text.lower()
    tags = []
    for tag, keywords in TOPIC_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            tags.append(tag)
    return tags if tags else ["Biomedical Research"]


# ──────────────────────────────────────────────
# FETCH: Article details via NCBI API (XML)
# ──────────────────────────────────────────────

def fetch_pubmed_xml(pubmed_id):
    """Fetch full article XML from NCBI E-utilities."""
    params = {
        "db": "pubmed",
        "id": pubmed_id,
        "retmode": "xml",
        "rettype": "abstract"
    }
    try:
        response = requests.get(EFETCH_URL, params=params, headers=HEADERS, timeout=15)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        print(f"  Failed to fetch: {e}")
        return None


# ──────────────────────────────────────────────
# PARSE: Extract fields from XML response
# ──────────────────────────────────────────────

def parse_pubmed_xml(xml_text, pubmed_id):
    soup = BeautifulSoup(xml_text, "xml")

    # Title
    title = "Unknown Title"
    title_tag = soup.find("ArticleTitle")
    if title_tag:
        title = title_tag.get_text().strip()
    print(f"  Title: {title}")

    # Authors
    authors = []
    for author in soup.find_all("Author"):
        last = author.find("LastName")
        fore = author.find("ForeName")
        if last and fore:
            authors.append(f"{fore.get_text()} {last.get_text()}")
        elif last:
            authors.append(last.get_text())
        collective = author.find("CollectiveName")
        if collective:
            authors.append(collective.get_text())

    author_str = ", ".join(authors) if authors else "Unknown"
    print(f"  Authors: {author_str}")

    # Journal
    journal = "Unknown Journal"
    journal_tag = soup.find("Title")
    if journal_tag:
        journal = journal_tag.get_text().strip()
    print(f"  Journal: {journal}")

    # Published Date
    published_date = "Unknown"
    pub_date = soup.find("PubDate")
    if pub_date:
        year = pub_date.find("Year")
        month = pub_date.find("Month")
        day = pub_date.find("Day")
        parts = []
        if year: parts.append(year.get_text())
        if month: parts.append(month.get_text())
        if day: parts.append(day.get_text())
        published_date = " ".join(parts)
    print(f"  Published Date: {published_date}")

    # Abstract
    abstract = "Abstract not available."
    abstract_texts = soup.find_all("AbstractText")
    if abstract_texts:
        parts = []
        for ab in abstract_texts:
            label = ab.get("Label", "")
            text = ab.get_text().strip()
            if label:
                parts.append(f"{label}: {text}")
            else:
                parts.append(text)
        abstract = "\n".join(parts)

    abstract = clean_text(abstract)
    print(f"  Abstract length: {len(abstract)} chars")

    # Keywords
    keywords = [kw.get_text().strip() for kw in soup.find_all("Keyword")]

    # MeSH Terms
    mesh_terms = []
    for mesh in soup.find_all("MeshHeading"):
        descriptor = mesh.find("DescriptorName")
        if descriptor:
            mesh_terms.append(descriptor.get_text().strip())
    mesh_terms = mesh_terms[:10]

    # Language
    language = "unknown"
    lang_tag = soup.find("Language")
    if lang_tag:
        lang_map = {"eng": "en", "fre": "fr", "ger": "de", "spa": "es"}
        language = lang_map.get(lang_tag.get_text().strip().lower(), lang_tag.get_text().strip())
    else:
        language = detect_language(abstract)

    # Tags
    tags = auto_tag(abstract + " " + title + " " + " ".join(keywords + mesh_terms))

    # Chunks
    full_content = abstract
    if keywords:
        full_content += "\n\nKeywords: " + ", ".join(keywords)
    if mesh_terms:
        full_content += "\n\nMeSH Terms: " + ", ".join(mesh_terms)

    chunks = chunk_content(full_content)

    print(f"  Language: {language}")
    print(f"  Tags: {tags}")
    print(f"  Chunks: {len(chunks)}")

    return {
        "source_url": f"https://pubmed.ncbi.nlm.nih.gov/{pubmed_id}/",
        "source_type": "pubmed",
        "title": title,
        "author": author_str,
        "journal": journal,
        "published_date": published_date,
        "language": language,
        "region": "Unknown",
        "topic_tags": tags,
        "trust_score": "",
        "content_chunks": chunks,
        "keywords": keywords,
        "mesh_terms": mesh_terms
    }


# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────

def scrape_pubmed(pubmed_id):
    print(f"\nScraping PubMed ID: {pubmed_id}")
    xml_text = fetch_pubmed_xml(pubmed_id)
    if not xml_text:
        return None
    result = parse_pubmed_xml(xml_text, pubmed_id)
    time.sleep(1)  # Be polite to NCBI servers
    return result


def scrape_all_pubmed():
    results = []
    for pubmed_id in PUBMED_IDS:
        data = scrape_pubmed(pubmed_id)
        if data:
            results.append(data)

    output_path = "output/pubmed.json"
    os.makedirs("output", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(results)} PubMed articles to output/pubmed.json")
    return results


if __name__ == "__main__":
    scrape_all_pubmed()