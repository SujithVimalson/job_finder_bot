import requests
from bs4 import BeautifulSoup
import pandas as pd

# =============================
# CONFIGURATION
# =============================
RAPIDAPI_KEY = "your_rapidapi_key_here"  # 🔑 Replace with your key from RapidAPI (JSearch)
HEADERS = {"User-Agent": "Mozilla/5.0"}

# =============================
# FUNCTION: FETCH FROM JSEARCH (RapidAPI)
# =============================
def fetch_jsearch_jobs(role, location):
    url = "https://jsearch.p.rapidapi.com/search"
    querystring = {"query": f"{role} in {location}", "num_pages": "1"}
    headers = {
        "x-rapidapi-key": "385821df0dmsh2211e6462742a9fp1f2d78jsnac4f85589a6e",
        "x-rapidapi-host": "jsearch.p.rapidapi.com"
    }

    print("🔍 Fetching jobs from JSearch API...")
    try:
        response = requests.get(url, headers=headers, params=querystring, timeout=10)
        if response.status_code == 200:
            data = response.json()
            jobs = []
            for job in data.get("data", []):
                jobs.append({
                    "title": job.get("job_title"),
                    "company": job.get("employer_name"),
                    "location": job.get("job_city"),
                    "url": job.get("job_apply_link"),
                    "source": "JSearch"
                })
            return jobs
        else:
            print(f"⚠️ JSearch returned status code: {response.status_code}")
    except Exception as e:
        print("❌ Error fetching from JSearch:", e)
    return []

# =============================
# FUNCTION: SCRAPE FROM NAUKRI
# =============================
def scrape_naukri(role, location):
    url = f"https://www.naukri.com/{role.replace(' ', '-')}-jobs-in-{location.replace(' ', '-')}"
    print("🌐 Scraping Naukri jobs...")
    jobs = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "lxml")
        for job in soup.select(".jobTuple"):
            title = job.select_one(".title").get_text(strip=True) if job.select_one(".title") else "N/A"
            company = job.select_one(".subTitle").get_text(strip=True) if job.select_one(".subTitle") else "N/A"
            loc = job.select_one(".loc").get_text(strip=True) if job.select_one(".loc") else "N/A"
            link = job.select_one("a")["href"] if job.select_one("a") else "N/A"
            jobs.append({"title": title, "company": company, "location": loc, "url": link, "source": "Naukri"})
    except Exception as e:
        print("❌ Error scraping Naukri:", e)
    return jobs

# =============================
# FUNCTION: SCRAPE FROM TIMESJOBS
# =============================
def scrape_timesjobs(role, location):
    url = f"https://www.timesjobs.com/candidate/job-search.html?searchType=personalizedSearch&from=submit&txtKeywords={role}&txtLocation={location}"
    print("🌐 Scraping TimesJobs...")
    jobs = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(resp.text, "lxml")
        for job in soup.select(".job-bx"):
            title = job.select_one("h2 a").get_text(strip=True) if job.select_one("h2 a") else "N/A"
            company = job.select_one(".company-name").get_text(strip=True) if job.select_one(".company-name") else "N/A"
            loc = job.select_one(".location").get_text(strip=True) if job.select_one(".location") else "N/A"
            link = job.select_one("h2 a")["href"] if job.select_one("h2 a") else "N/A"
            jobs.append({"title": title, "company": company, "location": loc, "url": link, "source": "TimesJobs"})
    except Exception as e:
        print("❌ Error scraping TimesJobs:", e)
    return jobs

# =============================
# MAIN FUNCTION
# =============================
def main():
    print("🚀 Welcome to Job Finder Bot!")
    role = input("Enter job role: ").strip()
    location = input("Enter location: ").strip()

    all_jobs = []
    all_jobs += fetch_jsearch_jobs(role, location)
    all_jobs += scrape_naukri(role, location)
    all_jobs += scrape_timesjobs(role, location)

    if not all_jobs:
        print("😕 No jobs found. Try again with a different role or location.")
        return

    # Save results
    df = pd.DataFrame(all_jobs)
    df.to_json("jobs_combined.json", orient="records", indent=4)
    df.to_csv("jobs_combined.csv", index=False)
    print("\n💾 Saved results to 'jobs_combined.json' and 'jobs_combined.csv'")

    # Display top 10 jobs neatly
    print("\n📋 Top 10 Jobs Found:\n")
    print(df.head(10).to_string(index=False))

    print("\n✅ Done! Check your folder for the saved job files.")

# =============================
# RUN SCRIPT
# =============================
if __name__ == "__main__":
    main()
