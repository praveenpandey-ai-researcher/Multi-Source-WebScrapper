import json
import os
import re
from datetime import datetime
from langdetect import detect
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import requests
from bs4 import BeautifulSoup

# ──────────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────────

YOUTUBE_URLS = [
    "https://youtu.be/E0Hmnixke2g",
    "https://youtu.be/FwOTs4UxQS4",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# ──────────────────────────────────────────────
# HELPER: Extract Video ID from URL
# ──────────────────────────────────────────────

def extract_video_id(url):
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r"youtu\.be/([a-zA-Z0-9_-]{11})",        # Short URL: youtu.be/ID
        r"youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})",  # Full URL
        r"youtube\.com/embed/([a-zA-Z0-9_-]{11})",      # Embed URL
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


# ──────────────────────────────────────────────
# HELPER: Clean text
# ──────────────────────────────────────────────

def clean_text(text):
    """Remove extra whitespace and newlines."""
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


# ──────────────────────────────────────────────
# HELPER: Chunk transcript into segments
# ──────────────────────────────────────────────

def chunk_content(text, max_chunk_size=500):
    """Split text into chunks by sentences/paragraphs."""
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
    "AI": ["artificial intelligence", "ai", "chatgpt", "llm", "gpt"],
    "Machine Learning": ["machine learning", "ml", "neural network", "deep learning"],
    "Data Science": ["data science", "data analysis", "pandas", "numpy"],
    "Web Scraping": ["scraping", "scraper", "beautifulsoup", "selenium"],
    "System Design": ["system design", "architecture", "scalability", "load balancer"],
    "Healthcare": ["healthcare", "medical", "clinical", "patient"],
    "NLP": ["nlp", "natural language", "text processing", "tokenization"],
    "Python": ["python", "pip", "script", "function", "class"],
    "Agents": ["agent", "autonomous", "agentic", "tool use"],
    "Language Models": ["language model", "slm", "small language", "local model"],
    "Tutorial": ["tutorial", "how to", "guide", "step by step", "explained"],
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
# FETCH: YouTube Metadata via page scraping
# ──────────────────────────────────────────────

def fetch_youtube_metadata(url, video_id):
    """Fetch video title, channel name, publish date by scraping YouTube page."""
    title = "Unknown Title"
    channel = "Unknown Channel"
    published_date = "Unknown"
    description = ""

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        # Title from meta tag
        title_tag = soup.find("meta", {"name": "title"}) or soup.find("meta", {"property": "og:title"})
        if title_tag:
            title = title_tag.get("content", "Unknown Title")

        # Channel name
        channel_tag = soup.find("meta", {"itemprop": "channelId"})
        channel_name_tag = soup.find("link", {"itemprop": "name"})
        if channel_name_tag:
            channel = channel_name_tag.get("content", "Unknown Channel")

        # Description
        desc_tag = soup.find("meta", {"property": "og:description"}) or soup.find("meta", {"name": "description"})
        if desc_tag:
            description = desc_tag.get("content", "")

        # Published date — look in page source for datePublished
        date_match = re.search(r'"datePublished":"(\d{4}-\d{2}-\d{2})"', response.text)
        if date_match:
            published_date = date_match.group(1)

        # Channel name fallback from page source
        channel_match = re.search(r'"ownerChannelName":"([^"]+)"', response.text)
        if channel_match:
            channel = channel_match.group(1)

    except Exception as e:
        print(f"  ⚠️ Metadata fetch error: {e}")

    return title, channel, published_date, description


# ──────────────────────────────────────────────
# FETCH: YouTube Transcript
# ──────────────────────────────────────────────

def fetch_transcript(video_id):
    """Fetch transcript using youtube-transcript-api."""
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id, languages=["en"])
        # Join all transcript text segments
        full_transcript = " ".join([entry["text"] for entry in transcript_list])
        print(f"  ✅ Transcript fetched ({len(full_transcript)} chars)")
        return full_transcript
    except TranscriptsDisabled:
        print("  ⚠️ Transcripts are disabled for this video.")
        return "Transcript unavailable — disabled by uploader."
    except NoTranscriptFound:
        print("  ⚠️ No English transcript found.")
        return "Transcript unavailable — no English transcript."
    except Exception as e:
        print(f"  ⚠️ Transcript error: {e}")
        return "Transcript unavailable."


# ──────────────────────────────────────────────
# MAIN: Scrape a Single YouTube Video
# ──────────────────────────────────────────────

def scrape_youtube(url):
    """Scrape a single YouTube video and return structured data."""
    print(f"\n🎥 Scraping YouTube: {url}")

    # Step 1: Extract video ID
    video_id = extract_video_id(url)
    if not video_id:
        print("  ❌ Could not extract video ID.")
        return None
    print(f"  🆔 Video ID: {video_id}")

    # Step 2: Fetch metadata
    title, channel, published_date, description = fetch_youtube_metadata(url, video_id)
    print(f"  ✅ Title: {title}")
    print(f"  ✅ Channel: {channel}")
    print(f"  ✅ Date: {published_date}")

    # Step 3: Fetch transcript
    transcript = fetch_transcript(video_id)

    # Step 4: Combine description + transcript for analysis
    full_content = f"{description}\n\n{transcript}"
    full_content = clean_text(full_content)

    # Step 5: Detect language
    language = detect_language(full_content)

    # Step 6: Auto tag
    tags = auto_tag(full_content + " " + title)

    # Step 7: Chunk content
    chunks = chunk_content(full_content)

    print(f"  ✅ Language: {language}")
    print(f"  ✅ Tags: {tags}")
    print(f"  ✅ Chunks: {len(chunks)}")

    return {
        "source_url": url,
        "source_type": "youtube",
        "title": title,
        "author": channel,
        "published_date": published_date,
        "language": language,
        "region": "Unknown",
        "topic_tags": tags,
        "trust_score": "",   # Will be filled by trust_score.py
        "content_chunks": chunks
    }


# ──────────────────────────────────────────────
# RUN ALL YOUTUBE VIDEOS
# ──────────────────────────────────────────────

def scrape_all_youtube():
    results = []
    for url in YOUTUBE_URLS:
        data = scrape_youtube(url)
        if data:
            results.append(data)

    # Save to JSON
    output_path = "output/youtube.json"
    os.makedirs("output", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Saved {len(results)} YouTube videos to {output_path}")
    return results


# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────

if __name__ == "__main__":
    scrape_all_youtube()