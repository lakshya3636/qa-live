# QA Live

A live list of QA and AI news for testers, grouped by topic. No AI and no keys are used.

- `collect.py` reads public feeds and APIs: QA blogs, QA videos, new versions of test tools, Hacker News, dev.to, GitHub, npm, Stack Exchange, arXiv and Hugging Face.
- `.github/workflows/live.yml` is set to run it every hour and update the page. GitHub may start it later or skip a run.
- `site/` is the page. While it is open it asks dev.to and Hacker News for new items on testing, Claude, MCP and AI agents every minute, and the other open APIs every 15 minutes. Marks such as "Seen" stay in the reader's own browser. "Main points" on a card reads the item's own page (dev.to article, GitHub README or release notes, Stack Exchange question) only when it is tapped, and shows a few lines picked by rules in `index.html`: no AI, no key. "Explain" opens Claude in a new tab with a ready question about that item: only its public title and link are in it, and nothing is sent before you tap.

Every item links to its source. Titles and short texts belong to their authors.
