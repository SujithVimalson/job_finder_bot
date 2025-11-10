import re
import pandas as pd
from datetime import datetime

def clean_text(t):
    return re.sub(r'\s+', ' ', t).strip() if t else ''

def save_jobs(jobs, filename):
    df = pd.DataFrame(jobs)
    if df.empty:
        print("No new jobs to save.")
        return
    # Deduplicate by Link or Title+Company
    df.drop_duplicates(subset=['Link'], inplace=True)
    # Add timestamp
    df['ScrapedAt'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        # Append if file exists
        old = pd.read_csv(filename)
        combined = pd.concat([old, df], ignore_index=True)
        combined.drop_duplicates(subset=['Link'], inplace=True)
        combined.to_csv(filename, index=False)
    except FileNotFoundError:
        df.to_csv(filename, index=False)
    print(f"Saved {len(df)} new jobs to {filename}")
