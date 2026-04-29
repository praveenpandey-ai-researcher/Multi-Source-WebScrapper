import requests
from bs4 import BeautifulSoup
from datetime import datetime
import json
import re
from langdetect import detect

# ──────────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────────

BLOG_URLS = [
    "https://towardsdatascience.com/let-the-ai-do-the-experimenting/",
    "https://machinelearningmastery.com/building-ai-agents-with-local-small-language-models/",
    "https://www.geeksforgeeks.org/system-design/system-design-tutorial/",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# ──────────────────────────────────────────────
# HELPER: Clean text
# ──────────────────────────────────────────────

def clean_text(text):
    """Remove extra whitespace and blank lines."""
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


# ──────────────────────────────────────────────
# HELPER: Chunk content into paragraphs
# ──────────────────────────────────────────────

def chunk_content(text, max_chunk_size=500):
    """Split text into chunks by paragraph, respecting max size."""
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
        return detect(text[:500])  # Use first 500 chars for speed
    except Exception:
        return "unknown"


# ──────────────────────────────────────────────
# HELPER: Basic topic tagging using keywords
# ──────────────────────────────────────────────

TOPIC_KEYWORDS = {
    "AI": ["artificial intelligence", "ai", "chatgpt", "llm", "gpt"],
    "Machine Learning": ["machine learning", "ml", "neural network", "deep learning"],
    "Data Science": ["data science", "data analysis", "pandas", "numpy"],
    "Web Scraping": ["scraping", "scraper", "beautifulsoup", "selenium"],
    "System Design": ["system design", "architecture", "scalability", "load balancer"],
    "Healthcare": ["healthcare", "medical", "clinical", "patient", "pubmed"],
    "NLP": ["nlp", "natural language", "text processing", "tokenization"],
    "Python": ["python", "pip", "script", "function", "class"],
    "Agents": ["agent", "autonomous", "agentic", "tool use"],
    "Language Models": ["language model", "slm", "small language", "local model"],
}

def auto_tag(text):
    """Generate topic tags based on keyword matching."""
    text_lower = text.lower()
    tags = []
    for tag, keywords in TOPIC_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            tags.append(tag)
    return tags if tags else ["General"]


# ──────────────────────────────────────────────
# SCRAPER: Towards Data Science
# ──────────────────────────────────────────────

def scrape_towards_data_science(url, soup):
    """Extract content from Towards Data Science (Medium-based)."""
    author = "Unknown"
    published_date = "Unknown"

    # Author
    author_tag = soup.find("meta", {"name": "author"})
    if author_tag:
        author = author_tag.get("content", "Unknown")

    # Published date
    time_tag = soup.find("meta", {"property": "article:published_time"})
    if time_tag:
        published_date = time_tag.get("content", "Unknown")[:10]

    # Content — Medium articles use <article> tag
    article = soup.find("article")
    if article:
        paragraphs = article.find_all("p")
        content = "\n".join([p.get_text() for p in paragraphs])
    else:
        content = "Content behind paywall or unavailable."

    return author, published_date, content


# ──────────────────────────────────────────────
# SCRAPER: Machine Learning Mastery
# ──────────────────────────────────────────────

def scrape_mlmastery(url, soup):
    """Extract content from MachineLearningMastery."""
    author = "Jason Brownlee"  # Known publisher of the site

    # Published date
    published_date = "Unknown"
    time_tag = soup.find("time")
    if time_tag:
        published_date = time_tag.get("datetime", time_tag.get_text())[:10]

    # Content
    article = soup.find("article") or soup.find("div", class_="entry-content")
    if article:
        paragraphs = article.find_all("p")
        content = "\n".join([p.get_text() for p in paragraphs])
    else:
        content = "Content not found."

    return author, published_date, content


# ──────────────────────────────────────────────
# SCRAPER: GeeksForGeeks
# ──────────────────────────────────────────────

def scrape_geeksforgeeks(url, soup):
    """Extract content from GeeksForGeeks."""
    author = "GeeksForGeeks"

    # Published date
    published_date = "Unknown"
    time_tag = soup.find("meta", {"property": "article:published_time"})
    if time_tag:
        published_date = time_tag.get("content", "Unknown")[:10]

    # Content
    article = soup.find("article") or soup.find("div", class_="article-body")
    if not article:
        article = soup.find("div", {"class": lambda c: c and "text" in c.lower()})

    if article:
        # Remove unwanted elements
        for tag in article.find_all(["script", "style", "nav", "footer", "aside"]):
            tag.decompose()
        paragraphs = article.find_all("p")
        content = "\n".join([p.get_text() for p in paragraphs])
    else:
        content = "Content not found."

    return author, published_date, content


# ──────────────────────────────────────────────
# GENERIC FALLBACK SCRAPER
# ──────────────────────────────────────────────

def scrape_generic(url, soup):
    """Generic fallback scraper for any blog."""
    # Author
    author = "Unknown"
    for meta_name in ["author", "article:author"]:
        tag = soup.find("meta", {"name": meta_name}) or soup.find("meta", {"property": meta_name})
        if tag:
            author = tag.get("content", "Unknown")
            break

    # Published date
    published_date = "Unknown"
    for meta_name in ["article:published_time", "publishedDate", "date"]:
        tag = soup.find("meta", {"property": meta_name}) or soup.find("meta", {"name": meta_name})
        if tag:
            published_date = tag.get("content", "Unknown")[:10]
            break

    # Content
    article = soup.find("article") or soup.find("main")
    if article:
        for tag in article.find_all(["script", "style", "nav", "footer"]):
            tag.decompose()
        paragraphs = article.find_all("p")
        content = "\n".join([p.get_text() for p in paragraphs])
    else:
        content = "Content not found."

    return author, published_date, content


# ──────────────────────────────────────────────
# ROUTER: Pick the right scraper per URL
# ──────────────────────────────────────────────

def get_scraper(url):
    if "towardsdatascience.com" in url:
        return scrape_towards_data_science
    elif "machinelearningmastery.com" in url:
        return scrape_mlmastery
    elif "geeksforgeeks.org" in url:
        return scrape_geeksforgeeks
    else:
        return scrape_generic


# ──────────────────────────────────────────────
# MAIN SCRAPER FUNCTION
# ──────────────────────────────────────────────

def scrape_blog(url):
    """Scrape a single blog URL and return structured data."""
    print(f"\n🔍 Scraping: {url}")

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"  ❌ Failed to fetch: {e}")
        return None

    soup = BeautifulSoup(response.text, "html.parser")

    # Get page title
    title = soup.find("title")
    title_text = title.get_text().strip() if title else "Unknown Title"

    # Use the right scraper
    scraper_fn = get_scraper(url)
    author, published_date, content = scraper_fn(url, soup)

    content = clean_text(content)
    language = detect_language(content)
    tags = auto_tag(content + " " + title_text)
    chunks = chunk_content(content)

    print(f"  ✅ Author: {author}")
    print(f"  ✅ Date: {published_date}")
    print(f"  ✅ Language: {language}")
    print(f"  ✅ Tags: {tags}")
    print(f"  ✅ Chunks: {len(chunks)}")

    return {
        "source_url": url,
        "source_type": "blog",
        "title": title_text,
        "author": author,
        "published_date": published_date,
        "language": language,
        "region": "Unknown",
        "topic_tags": tags,
        "trust_score": "",   # Will be filled by trust_score.py
        "content_chunks": chunks
    }


# ──────────────────────────────────────────────
# RUN ALL BLOGS
# ──────────────────────────────────────────────

def scrape_all_blogs():
    results = []
    for url in BLOG_URLS:
        data = scrape_blog(url)
        if data:
            results.append(data)

    # Save to JSON
    output_path = "output/blogs.json"
    import os
    os.makedirs("output", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved {len(results)} blogs to {output_path}")
    return results


# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────

if __name__ == "__main__":
    scrape_all_blogs()