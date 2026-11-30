import sys
from signal_digest.fetcher import fetch_recent_articles
from signal_digest.agent import run_agent
from signal_digest.deliver import send_digest

dry_run = "--dry-run" in sys.argv
ignore_cache = "--ignore-cache" in sys.argv  # redo a digest that already ran

try:
    articles = fetch_recent_articles(dry_run=dry_run, ignore_cache=ignore_cache)
    digest = run_agent(articles)

    print("\n" + "="*60)
    print("SIGNAL DIGEST — WEEKLY DIGEST")
    print("="*60 + "\n")
    print(digest)

    if dry_run:
        print("\nDRY RUN — cache not updated, email not sent")
    else:
        send_digest(digest)

    sys.exit(0)

except Exception as e:
    print(f"\nFATAL ERROR: {e}")
    sys.exit(1)
