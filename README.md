# QA Live

A live list of QA and AI news for testers, grouped by topic. No AI and no keys are used.

- `collect.py` reads public feeds and APIs: QA blogs, QA videos, new versions of test tools, Hacker News, dev.to, GitHub, npm, Stack Exchange, arXiv and Hugging Face.
- `.github/workflows/live.yml` runs it every hour and updates the page.
- `site/` is the page. Marks such as "Seen" stay in the reader's own browser.

Every item links to its source. Titles and short texts belong to their authors.
