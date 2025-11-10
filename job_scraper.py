# job_scraper.py
# ✅ Final Version — Multi-source Job Aggregator for Job Finder Bot

import requests
from bs4 import BeautifulSoup
import random
import time
from urllib.parse import quote_plus
from typing import List, Dict

# ================== CONFIG ==================
RAPIDAPI_KEY = "385821df0dmsh2211e6462742a9fp1f2d78jsnac4f85589a6e"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) Gecko/20100101 Firefox/121.0"
]

DEFAULT_HEADERS = {
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive"
}

PAUSE = 1.5  # seconds between requests

# ================== UTILITIES ==================
def choose_headers():
    """Randomize headers for safer scraping."""
    h = DEFAULT_HEADERS.copy()
    h["User-Agent"] = random.choice(USER_AGENTS)
    return h

def normalize_text(s):
    """Trim and handle None values."""
    return (s or "").strip()

def dedupe_jobs(jobs: List[Dict]) -> List[Dict]:
    """Remove duplicate job entries."""
    seen = set()
    unique = []
    for j in jobs:
        key = j.get("Link") or f"{j.get('Title','')}|{j.get('Company','')}|{j.get('Location','')}"
        if key not in seen:
            seen.add(key)
            unique.append(j)
    return unique

def filter_by_keywords(jobs: List[Dict], keywords: List[str]) -> List[Dict]:
    """Filter job list by keyword matches."""
    if not keywords:
        return jobs
    kws = [k.strip().lower() for k in keywords if k.strip()]
    filtered = []
    for j in jobs:
        text = " ".join([
            j.get("Title", ""), j.get("Company", ""), j.get("Summary", ""), j.get("Location", "")
        ]).lower()
        if any(k in text for k in kws):
            filtered.append(j)
    return filtered

# ================== JSEARCH (API) ==================
def get_jobs_jsearch(role: str, location: str, max_pages: int = 1) -> List[Dict]:
    """Fetch jobs from JSearch API (RapidAPI)."""
    if not RAPIDAPI_KEY:
        print("[JSearch] Skipped — no API key provided.")
        return []

    url = "https://jsearch.p.rapidapi.com/search"
    params = {"query": f"{role} in {location}", "page": "1", "num_pages": str(max_pages)}
    headers = {
        "x-rapidapi-key": RAPIDAPI_KEY,
        "x-rapidapi-host": "jsearch.p.rapidapi.com"
    }

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code != 200:
            print(f"[JSearch] Failed — {resp.status_code}")
            return []
        data = resp.json()
    except Exception as e:
        print("[JSearch] Error:", e)
        return []

    results = []
    for item in data.get("data", []):
        results.append({
            "Title": item.get("job_title", ""),
            "Company": item.get("employer_name", ""),
            "Location": item.get("job_city", "") or item.get("job_country", ""),
            "Summary": (item.get("job_description", "") or "")[:250],
            "Link": item.get("job_apply_link") or item.get("job_link") or item.get("url"),
            "Source": "JSearch"
        })
    print(f"[JSearch] Found {len(results)} jobs.")
    return results

# ================== NAUKRI SCRAPER ==================
def scrape_naukri(role: str, location: str, max_pages: int = 1) -> List[Dict]:
    """Scrape job listings from Naukri.com."""
    jobs = []
    role_q = quote_plus(role.replace(" ", "-"))
    loc_q = quote_plus(location.replace(" ", "-"))

    for page in range(1, max_pages + 1):
        url = f"https://www.naukri.com/{role_q}-jobs-in-{loc_q}-{page}"
        print(f"[Naukri] Fetching page {page}: {url}")
        try:
            resp = requests.get(url, headers=choose_headers(), timeout=12)
            if resp.status_code != 200:
                break
        except Exception:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select("article.jobTuple, div.jobTuple, div.list")
        if not cards:
            break

        for c in cards:
            title_tag = c.select_one("a.title") or c.select_one("a")
            company_tag = c.select_one("a.subTitle") or c.select_one(".company")
            location_tag = c.select_one("li.location, span.location, .loc")
            summary_tag = c.select_one(".job-desc, .desc")
            jobs.append({
                "Title": normalize_text(title_tag.get_text() if title_tag else ""),
                "Company": normalize_text(company_tag.get_text() if company_tag else ""),
                "Location": normalize_text(location_tag.get_text() if location_tag else ""),
                "Summary": normalize_text(summary_tag.get_text() if summary_tag else ""),
                "Link": title_tag["href"] if title_tag and title_tag.has_attr("href") else "",
                "Source": "Naukri"
            })
        time.sleep(PAUSE)
    print(f"[Naukri] Scraped {len(jobs)} jobs.")
    return jobs

# ================== TIMESJOBS SCRAPER ==================
def scrape_timesjobs(role: str, location: str, max_pages: int = 1) -> List[Dict]:
    """Scrape job listings from TimesJobs."""
    jobs = []
    role_q = quote_plus(role)
    loc_q = quote_plus(location)

    for page in range(1, max_pages + 1):
        url = (
            f"https://www.timesjobs.com/candidate/job-search.html?"
            f"searchType=personalizedSearch&txtKeywords={role_q}&txtLocation={loc_q}&sequence={page}"
        )
        print(f"[TimesJobs] Fetching page {page}: {url}")
        try:
            resp = requests.get(url, headers=choose_headers(), timeout=12)
            if resp.status_code != 200:
                break
        except Exception:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select("li.job-bx, .clearfix.job-bx")
        if not cards:
            break

        for c in cards:
            title_tag = c.select_one("h2 a")
            company_tag = c.select_one(".company-name a, .company")
            location_tag = c.select_one(".job-location, .loc")
            summary_tag = c.select_one(".job-desc, .jd")
            jobs.append({
                "Title": normalize_text(title_tag.get_text() if title_tag else ""),
                "Company": normalize_text(company_tag.get_text() if company_tag else ""),
                "Location": normalize_text(location_tag.get_text() if location_tag else ""),
                "Summary": normalize_text(summary_tag.get_text() if summary_tag else ""),
                "Link": title_tag["href"] if title_tag and title_tag.has_attr("href") else "",
                "Source": "TimesJobs"
            })
        time.sleep(PAUSE)
    print(f"[TimesJobs] Scraped {len(jobs)} jobs.")
    return jobs

# ================== AGGREGATOR ==================
def aggregate_search(role: str, location: str, keywords: List[str], max_pages_each: int = 1) -> List[Dict]:
    """Combine jobs from all sources and filter by keywords."""
    all_jobs = []

    all_jobs += get_jobs_jsearch(role, location, max_pages_each)
    if len(all_jobs) < 5:  # fallback if API returned few or none
        all_jobs += scrape_naukri(role, location, max_pages_each)
        all_jobs += scrape_timesjobs(role, location, max_pages_each)

    print(f"[Aggregator] Total before dedupe: {len(all_jobs)}")
    all_jobs = dedupe_jobs(all_jobs)
    all_jobs = filter_by_keywords(all_jobs, keywords)
    print(f"[Aggregator] Final job count: {len(all_jobs)}")

    return all_jobs

# ================== MAIN FUNCTION ==================
def get_jobs(role, location, keywords):
    """Used by Flask app (app.py)."""
    return aggregate_search(role, location, keywords, max_pages_each=1)
