# Multi-Source Web Scraper + Trust Score System

A data scraping pipeline that collects structured content from blogs, YouTube videos, and PubMed articles, then evaluates each source using a custom Trust Scoring Algorithm.

---

## Project Structure

```
project/
├── scraper/
│   ├── blog_scraper.py        # Scrapes 3 blog posts
│   ├── youtube_scraper.py     # Scrapes 2 YouTube videos
│   └── pubmed_scraper.py      # Scrapes 1 PubMed article
├── scoring/
│   └── trust_score.py         # Trust score algorithm
├── output/
│   ├── blogs.json             # Scraped blog data
│   ├── youtube.json           # Scraped YouTube data
│   ├── pubmed.json            # Scraped PubMed data
│   └── scraped_data.json      # Final combined output
├── main.py                    # Master runner
└── README.md                  # This file
```

---

## Tools and Libraries Used

| Library | Purpose |
|---|---|
| `requests` | Fetching web pages and APIs |
| `beautifulsoup4` | Parsing HTML and XML content |
| `youtube-transcript-api` | Fetching YouTube video transcripts |
| `pytube` | YouTube video metadata |
| `langdetect` | Automatic language detection |
| `rake-nltk` | Keyword/topic extraction |
| `lxml` | XML parser for PubMed API response |
| `json` | Saving structured output |
| `re` | Regex for text cleaning |

---

## How to Install

### 1. Clone or download the project

```bash
cd project
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

On Windows:
```bash
venv\Scripts\activate
```

On Mac/Linux:
```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install requests beautifulsoup4 youtube-transcript-api pytube langdetect rake-nltk lxml
```

---

## How to Run

### Run the full pipeline (recommended)

```bash
python main.py
```

This runs all scrapers, applies trust scores, and saves the final output.

### Run individual scrapers

```bash
python scraper/blog_scraper.py
python scraper/youtube_scraper.py
python scraper/pubmed_scraper.py
```

### Run trust scoring only

```bash
python scoring/trust_score.py
```

---

## Scraping Approach

### Blog Posts
- Used `requests` + `BeautifulSoup` to fetch and parse HTML
- Each blog has a dedicated scraper function tailored to its HTML structure
- Removed ads, navigation, and irrelevant elements using `tag.decompose()`
- Extracted author and date from `<meta>` tags where available
- Fallback to generic scraper for unknown blog structures

### YouTube Videos
- Extracted video ID from URL using regex
- Fetched page metadata (title, channel, date) by scraping YouTube page source
- Used `youtube-transcript-api` to download captions/transcripts
- Gracefully handles videos with disabled transcripts

### PubMed Articles
- Used NCBI E-utilities API (`efetch`) instead of direct page scraping
- API returns clean XML — no 403 errors, no paywalls
- Extracted title, authors, journal, abstract, keywords, and MeSH terms
- Added 1-second delay between requests to respect NCBI server limits

---

## Topic Tagging Method

Topic tags are generated using **keyword matching** against a predefined dictionary:

```python
TOPIC_KEYWORDS = {
    "AI":               ["artificial intelligence", "llm", "gpt"],
    "Machine Learning": ["machine learning", "neural network"],
    "Healthcare":       ["medical", "clinical", "patient"],
    ...
}
```

- The full content + title is converted to lowercase
- Each keyword group is checked against the text
- All matching topic labels are returned as tags
- Default tag is `"General"` if no keywords match

---

## Trust Score Design

### Formula

```
Trust Score = (
    author_credibility  × 0.25 +
    citation_count      × 0.20 +
    domain_authority    × 0.25 +
    recency             × 0.20 +
    medical_disclaimer  × 0.10
) × abuse_multiplier
```

### Score Range: 0.0 – 1.0

### Component Details

**Author Credibility (25%)**
- Cross-checks author name against a list of known credible experts and organizations
- PubMed verified researchers get 0.8 by default
- Unknown authors get 0.3

**Citation Count (20%)**
- Detects reference signals in content: "et al", "doi", "pmid", "bibliography"
- PubMed articles get a base of 0.85 (peer-reviewed)
- Blogs and YouTube get lower base scores

**Domain Authority (25%)**
- Matches source URL against categorized domain lists
- High authority: `pubmed.gov`, `nature.com`, `mit.edu`, `geeksforgeeks.org`
- Medium authority: `medium.com`, `github.com`
- Low authority: `blogspot.com`, `wordpress.com`

**Recency (20%)**
- Extracts publication year from date string
- Content under 1 year old scores 1.0
- Content over 10 years old scores 0.2

**Medical Disclaimer (10%)**
- PubMed articles always score 1.0
- Medical blogs with disclaimer keywords score 0.85
- Medical blogs without disclaimer score 0.3 (penalty)

### Abuse Prevention Multiplier

After the raw score is calculated, a multiplier (0.5–1.0) is applied based on detected abuse signals:

| Signal | Penalty |
|---|---|
| 3+ spam keywords detected | −25% |
| Suspicious author name (admin, anonymous) | −15% |
| Misleading medical claims | −20% |
| Content under 100 words | −10% |
| Medical content on low-authority domain | −15% |

Minimum multiplier is capped at 0.5 to avoid zero scores.

---

## Edge Case Handling

| Edge Case | Handling |
|---|---|
| Author not available | Score defaults to 0.3, no crash |
| Publish date missing | Recency defaults to 0.4, no crash |
| Transcript unavailable | Stored as "Transcript unavailable", pipeline continues |
| Multiple authors | All names joined, checked against credible list |
| Non-English content | `langdetect` detects language automatically |
| Long articles | `chunk_content()` splits into 500-char segments |
| PubMed 403 error | Switched to NCBI E-utilities API (XML), no blocking |
| Paywall content | Extracts whatever is publicly available |

---

## Output Format

Each scraped source is stored as a JSON object:

```json
{
  "source_url": "https://example.com/article",
  "source_type": "blog",
  "title": "Article Title",
  "author": "Author Name",
  "published_date": "2024-03-15",
  "language": "en",
  "region": "Unknown",
  "topic_tags": ["AI", "Machine Learning"],
  "trust_score": 0.72,
  "content_chunks": [
    "First paragraph...",
    "Second paragraph..."
  ]
}
```

---

## Limitations

- **Paywalled content**: Towards Data Science / Medium articles may return limited content due to login walls
- **YouTube transcripts**: Some videos have transcripts disabled by the uploader — description is used instead
- **Dynamic websites**: Sites that load content via JavaScript may not be fully scraped by `requests` + `BeautifulSoup`
- **Author credibility**: The known authors list is manually curated and limited — not exhaustive
- **Domain authority**: Domain scores are rule-based, not pulled from real DA APIs (like Moz or Ahrefs)
- **Topic tagging**: Keyword-based matching may miss context — a proper NLP model would be more accurate

---

## Sources Scraped

| # | Type | URL |
|---|---|---|
| 1 | Blog | https://towardsdatascience.com/let-the-ai-do-the-experimenting/ |
| 2 | Blog | https://machinelearningmastery.com/building-ai-agents-with-local-small-language-models/ |
| 3 | Blog | https://www.geeksforgeeks.org/system-design/system-design-tutorial/ |
| 4 | YouTube | https://youtu.be/E0Hmnixke2g |
| 5 | YouTube | https://youtu.be/FwOTs4UxQS4 |
| 6 | PubMed | https://pubmed.ncbi.nlm.nih.gov/19842886/ |
