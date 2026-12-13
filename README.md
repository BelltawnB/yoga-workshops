# Yoga workshop finder

Once a month a GitHub Action checks ~45 yoga studios and event sites within 40 miles of Carrboro.
Claude reads the pages and pulls out workshops, retreats, trainings, series, sound baths and
other special events. A separate web search catches events that aren't on studio sites. The
results go to a GitHub Pages site, an `.ics` calendar feed and (optionally) an email.

**Expected cost:** roughly $1–3/month in Anthropic API usage. The first run costs a bit more
because it also looks up the ~30 studios that don't have a website listed. GitHub Actions and
Pages are free for public repos.

---

## Setup (about 30 minutes)

### 1. Create the repo
1. On GitHub, go to **New repository** → name it e.g. `yoga-workshops` → **Public** → Create.
2. Click **uploading an existing file**, drag in everything from this folder (including the
   hidden `.github` folder), and commit.
   *If the `.github` folder won't upload, create `.github/workflows/monthly.yml` by hand
   (**Add file → Create new file**) and paste the contents in.*

### 2. Add your API key
**Settings → Secrets and variables → Actions → New repository secret**

| Secret | Value |
|---|---|
| `ANTHROPIC_API_KEY` | From console.anthropic.com → API Keys. Set a monthly spend limit there (e.g. $10). |

### 3. Turn on the web page
**Settings → Pages** → Source: *Deploy from a branch* → Branch `main`, folder `/docs` → Save.
Your page will be at `https://belltawnb.github.io/yoga-workshops/triangle-nc/`.

### 4. Optional: email
Gmail needs an **app password**, not your normal password. Turn on 2-Step Verification, then
go to myaccount.google.com → Security → App passwords → create one.

| Secret | Value |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `465` |
| `SMTP_USER` | the Gmail address that sends |
| `SMTP_PASS` | the 16-character app password |
| `EMAIL_TO` | where to send it (comma-separate several addresses) |

### 5. First run
**Actions → Monthly yoga workshop update → Run workflow**. For a quick test, set *limit* to `3`
first. Then run it again with `0` for the full list. A full run takes about 20–40 minutes.
After that it runs automatically on the 1st of every month.

### 6. Calendar feed (optional)
In Google Calendar → **Other calendars → + → From URL**, paste
`https://belltawnb.github.io/yoga-workshops/triangle-nc/events.ics`.

---

## Maintaining it

- **Add or remove studios:** edit `regions/triangle-nc.csv`. Only `name`, `town`, `lat` and
  `lon` are required. If you leave `website` blank, it's looked up once and saved to
  `data/resolved.json`. If a lookup is wrong, put the correct URL in the CSV, which takes priority.
- **Fixing problem sources:** the bottom of the page lists studios that failed (site down,
  closed, no text). Usually the fix is to put the studio's actual workshops page in `events_url`.
- **Changing the window or models:** see `config.yaml`.
- **"NEW" badges** mark events that weren't on the list last month. History is kept in `data/`.

## Germany region
`config.yaml` already has a `bergstrasse-de` region (Lorsch + 40 miles), switched off. To use it,
fill in `regions/bergstrasse-de.csv` (same columns) and set `enabled: true`. It gets its own page
at `/bergstrasse-de/`. Both regions can run side by side.

## Optional: Instagram (phase 2)
This uses Meta's official **Business Discovery API**. It can read public posts from studios
that have Instagram *Business or Creator* accounts (most studios do), but not personal accounts.
1. Make an Instagram account and switch it to a **Professional** account.
2. Create a Facebook Page and link the Instagram account to it.
3. At developers.facebook.com create an app (type *Business*). Add the Instagram API
   product (*Instagram API with Facebook Login*).
4. In Meta Business Suite → Business settings → **System users**, create a system user,
   assign it the app and Page, and generate a token with `instagram_basic` and
   `pages_show_list`. System-user tokens don't expire the way normal 60-day tokens do.
5. Add the secrets `IG_USER_ID` (your Instagram professional account ID) and
   `IG_ACCESS_TOKEN`.
6. Fill in the `instagram` column in the CSV (handle without @).

Recent post captions are then read along with each studio's website.

## Running locally
```bash
pip install -r requirements.txt && python -m playwright install chromium
export ANTHROPIC_API_KEY=...
python -m yogaws.run --region triangle-nc --limit 3 --no-email
open docs/triangle-nc/index.html
```
