# Cyber Brief

A daily, tailored cybersecurity news brief delivered by email. It pulls from security news sites, government advisories, threat intel blogs and the CISA Known Exploited Vulnerabilities (KEV) catalog, uses an LLM to triage and summarize what matters, and runs for free on GitHub Actions.

Built for a financial-sector security analyst. Priorities are exploited vulnerabilities, ransomware and breaches, financial-sector and regulatory news, and threat intel and TTPs.

## How it works

```
RSS feeds (12) ─┐
                ├─> dedupe ─> watchlist tagging ─> LLM scoring (all articles)
CISA KEV JSON ──┘                                        │
      │                                       rank + select top N
      │                                                  │
      │                                  fetch full text ─> LLM writes brief
      │                                                  │
      └───────────────> render HTML/text email <─────────┘
                                   │
                             Resend API ─> inbox
```

- **Two-stage LLM:** a cheap pass scores every article from 0 to 10 and assigns a category. Only the top items get their full text fetched and summarized.
- **Deterministic where it matters:** KEV entries come straight from CISA's JSON and are never summarized by the model. Ranking adds boosts for watchlist matches and for stories covered by several outlets.
- **Fails soft:** if one feed fails, it's skipped. If the LLM step fails, you still get a headlines-only email. If every feed fails, the run fails, and GitHub notifies you.

## Security design

- **Prompt-injection resistant:** article text is treated as untrusted. It's HTML-escaped and wrapped in tags, and the model is told to treat it as data only.
- **No model-supplied links:** output comes back through forced tool calls and is validated against the article IDs we supplied. Every link in the email comes from the feed data, so a malicious article can't plant a phishing link in your brief.
- **Output encoding:** all dynamic content is HTML-escaped, and only `http(s)` links are emitted.
- **Secrets stay out of the repo:** API keys and the private watchlist live in GitHub Actions secrets. Workflows run with `contents: read` permissions only.
- **Supply chain:** Dependabot keeps pip packages and Actions up to date.

## Setup

### 1. Get API keys
- **Anthropic:** create a key at [console.anthropic.com](https://console.anthropic.com), add a little prepaid credit, and **set a monthly spend limit** (for example, $10).
- **Resend:** sign up at [resend.com](https://resend.com) and create an API key with *Sending access*. The default sender `onboarding@resend.dev` works without verifying a domain, but **it only delivers to the email address on your Resend account**. Use that address for `BRIEF_TO`, or verify your own domain.

### 2. Create the repo and push
```bash
git init && git add . && git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<you>/cyber-brief.git
git push -u origin main
```

### 3. Add secrets (Settings → Secrets and variables → Actions)

| Type | Name | Value |
|---|---|---|
| Secret | `ANTHROPIC_API_KEY` | your Anthropic key |
| Secret | `RESEND_API_KEY` | your Resend key |
| Secret | `BRIEF_TO` | your email (comma-separate multiple addresses) |
| Secret | `WATCHLIST` | YAML in the same format as `config/watchlist.example.yaml` |
| Variable (optional) | `BRIEF_FROM` | for example, `Cyber Brief <brief@yourdomain.com>` |
| Variable (optional) | `SCORE_MODEL` / `WRITER_MODEL` | defaults to `claude-haiku-5-5` |

> Keep your real vendor and product list in the `WATCHLIST` secret, not in the repo. Publishing your employer's tech stack helps attackers.

### 4. Test it
Go to **Actions → Daily Cyber Brief → Run workflow**:
- Tick **Dry run** first. The rendered brief is uploaded as a downloadable `brief-preview` artifact.
- Then run it again without dry run to get a real email.

After that, it runs daily at **13:07 UTC (6:07 AM Phoenix)**. GitHub's scheduler often starts late, which is why it begins about 20 minutes before 6:30. Edit the `cron` line in `.github/workflows/daily-brief.yml` to change the time. Cron times are always UTC.

> GitHub disables scheduled workflows in repos with no activity for 60 days. Dependabot PRs usually keep it active. If not, push any commit.

## Running locally
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # fill in keys; leave DRY_RUN=1
python -m cyberbrief        # writes output/brief.html
python -m pytest            # offline tests, no API calls
```

## Customizing
- **Sources:** edit `config/feeds.yaml`. `weight` nudges ranking.
- **Priorities and persona:** edit `PROFILE` in `cyberbrief/llm.py`.
- **Brief length:** set the `MAX_ITEMS` env var (default 12).
- **Better writing:** set `WRITER_MODEL=claude-sonnet-5-5` and keep Haiku for scoring.

## Cost
With Haiku for both stages, a typical day is about 30k input and 2.5k output tokens, which comes to well under $1 a month. Switching the writer to Sonnet costs roughly $1–3 a month. GitHub Actions minutes are free for public repos.

## Project layout
```
cyberbrief/
  sources.py    RSS + KEV fetching, full-text extraction
  filtering.py  URL normalization, dedupe, watchlist matching, ranking
  llm.py        scoring + brief writing, output validation
  render.py     HTML/text email rendering
  deliver.py    Resend API
  pipeline.py   orchestration + fallback
tests/          offline unit tests (fake LLM client)
```
