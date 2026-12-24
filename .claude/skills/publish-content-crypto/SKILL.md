---
name: publish-content-crypto
description: Publish content to thecrypto.wiki - suggest topics, write the article (Claude writes it directly; n8n generation is fallback only), quality-gate it, stage locally for review, then push (deploy-gated) and share to social media. Use when the user wants to create/publish/share a crypto post, exchange review, or crypto OG bio. For Tinnitus Help use publish-content-tinnitus instead.
---

# Publish Content — Crypto Wiki

Full agent loop: **suggest topics → user picks → Claude writes the article → quality gate → backlinks from older articles → stage locally → fetch main-image candidates (user picks) → user reviews → push (deploy gate) → share → verify.**

**Claude writes the articles; n8n posts them.** The three "New" generation workflows are kept as a fallback but are not the path - see Step 2.

This skill covers **thecrypto.wiki only**. For tinnitushelp.me, use `publish-content-tinnitus` in `tinnitus-help-automation` — it is a separate copy, not a shared script, so a fix here does not apply there automatically.

**Repo paths (absolute; this skill works from any directory):** automation repo `~/Coding/crypto-wiki-automation`; site (production) repo `~/Coding/crypto-wiki`. The `.n8n-api-key`, `.n8n-backups/`, and workflow-editing all live in `crypto-wiki-automation`.

**Production URLs (do NOT guess these - a wrong host returns curl `000` forever and looks exactly like a slow deploy):**

| Domain | Article URL | Main image URL |
|---|---|---|
| `https://www.thecrypto.wiki` | `/posts/<slug>`, `/exchanges/<slug>`, `/crypto-ogs/<slug>` | `/images/posts/<slug>.jpg` |

301s to `www`, so always `curl -L`. A `000` status is DNS/connection failure, not a pending deploy - re-check the host before continuing to poll.

**Where this skill lives / cross-device:** the real files are versioned in the `crypto-wiki-automation` repo at `.claude/skills/publish-content-crypto/`; `~/.claude/skills/publish-content-crypto` is a **symlink** into it, which is how Claude Code discovers the skill. So edits to `SKILL.md` or `scripts/` are committed like any repo change (backup workflow JSON to `.n8n-backups/` still applies for workflow edits, but the skill files themselves just commit). **To set up a new device:** clone `crypto-wiki-automation`, then `ln -s <repo>/.claude/skills/publish-content-crypto ~/.claude/skills/publish-content-crypto`, and recreate the two gitignored secrets locally (`.n8n-api-key`, `.pexels-api-key`).

## Prerequisites
- **n8n must be running** at `http://localhost:5678` (it is NOT always on). **If it is down, start it yourself - never ask the user to** (rule set by the user 2026-10-29): run `n8n` with Bash `run_in_background`, wait until `curl -s http://localhost:5678/healthz` returns 200, do the work, then **stop it when you finish** (TaskStop on that background task, confirm `/healthz` no longer answers). If it was already running when you started, leave it running. Since the Step 2 migration this is needed for **Step 6 (Share)** and the video workflows, not for writing - an article can be written and gated with n8n down.
- Prefer the `mcp__n8n-local__*` MCP tools. If they're not loaded in this session, call the MCP endpoint directly with curl: POST `http://127.0.0.1:5678/mcp-server/http` (JSON-RPC `tools/call`), auth `Authorization: Bearer <token>` - read the token from the `n8n-local` server entry in `~/.claude.json`. Poll executions via REST: `http://127.0.0.1:5678/api/v1/executions/<id>?includeData=true` with header `X-N8N-API-KEY` from the gitignored `~/Coding/crypto-wiki-automation/.n8n-api-key`.
- **Triggering a Form Trigger without the MCP tools** (reading the MCP bearer token out of `~/.claude.json` may be blocked by the permission classifier): fetch the workflow over REST, read the form trigger's `webhookId`, and POST to `http://127.0.0.1:5678/form/<webhookId>`. Two non-obvious requirements, both of which fail *quietly*:
  - It must be **`multipart/form-data`** (`curl -F`, not `--data-urlencode`). Form-encoded returns HTTP 500 `Workflow could not be started!`, and the real reason (`Expected multipart/form-data`) only shows up in the execution record.
  - Fields are named **`field-0`, `field-1`, ... by index**, NOT by field label. `-F "topic=..."` returns **HTTP 200** and the trigger emits `topic: null`; the AI then invents an unrelated topic and the run looks completely normal. A `New Post` run triggered with `topic=` produced a full, gate-passing article about crypto wallets. **Always confirm the Form Trigger node's output actually carries your topic/slug before trusting a run.**
- **Polling gotcha:** `GET /api/v1/executions` **excludes running executions by default**, so right after a trigger the newest entry is the previous run - easy to misread as "my run failed." Use `?status=running` to find the new id, then poll `/executions/<id>` directly.
- `git pull` both relevant repos first: `crypto-wiki-automation` and `crypto-wiki`. Use `git pull --autostash` - the automation repo often carries uncommitted skill edits, which make a plain rebase pull abort.
- **Main-image fetch (Step 4)** needs a free Pexels key at `crypto-wiki-automation/.pexels-api-key` (gitignored, shared with the tinnitus skill's copy of this key). If missing, ask the user to create it from `https://www.pexels.com/api/`. Only `sips` + `cwebp` are available locally (no ImageMagick); `sips` does the resize/JPEG re-encode.
- Workflow-edit gotcha: the n8n public-API PUT rejects `settings.binaryMode`; filter `settings` to allowed keys (executionOrder, callerPolicy, availableInMCP, ...) or the PUT 400s.

## Workflow registry (Form Triggers; run with `inputs: {type:"form", formData:{...}}`)

The three **New \*** rows are **fallback only** - Claude writes articles now (Step 2). The
Share and Publish rows are the live path and are unaffected.

| Action | Workflow ID | formData |
|---|---|---|
| New Post (fallback) | `aPOOMzK1MuUcr6sM` | `{ topic }` |
| New Exchange (fallback) | `pEfGTfVz5FdtLTGM` | `{ name, website }` |
| New Crypto OG (fallback) | `MYaoP3c6N5qLFX3U` | `{ name }` |
| Share Post | `LUkP4LjfcWefJZpJ` | `{ slug }` |
| Share Exchange | `KYJga45bwixvg8DY` | `{ slug }` |
| Share Crypto OG | `5dyD2hHUqfHCV8Rw` | `{ slug }` |
| Publish Reel | `uIV6956N14pMGMZ5` | `{ videoUrl, coverUrl, caption, durationSeconds }` |
| Publish Facebook Video | `zS3xX6tbXpXnF32N` | `{ videoUrl, title, description, thumbUrl }` |

**Publish Reel** is driven by the `publish-video` skill, not by this one. It posts one
vertical video as an Instagram Reel and a Facebook Reel; `videoUrl` and `coverUrl` must
be publicly reachable for the length of the run (the skill opens a cloudflared quick
tunnel over the render folder). Facebook Reels accepts 3 to 90 seconds only, which is
why `durationSeconds` is required and checked before anything uploads.

**Publish Facebook Video** posts a long-form video natively to the Page feed - not a
Reel, no duration cap, `POST /me/videos` with `file_url` rather than the three-phase
Reels upload. Built 2026-08-20 to test whether native video earns more organic reach
than posting a YouTube link; all four existing crypto long-form videos went out this
way as the first test - see CHANGELOG for the results once there is data. **It replaced
the Share Video workflow**, which posted a YouTube URL to Facebook and Telegram and let
them unfurl it into a card. It was deleted on 2026-08-20 - a link post sends the
viewer to YouTube and earns the reach an outbound link earns, which is the thing native
upload exists to avoid. The last JSON is in `.n8n-backups/*.before-delete.json` -
**local only**, since `.n8n-backups/` is gitignored, so that safety net does not survive
a fresh clone. Pulls `title`/`description` straight from `youtube-audit video <id>`
rather than writing Facebook-native copy, since the source videos are already public on
YouTube.

**Pass the full YouTube description; the workflow trims it.** `Normalise Input` keeps
the first paragraph and the line carrying the article link, and drops the rest - the
second summary, the chapter list, and the repeat of the same URL at the bottom. A whole
YouTube description under a Facebook video buries the one line a reader acts on and
prints the URL twice. The trim lives in the workflow rather than at the caller so it
cannot be forgotten. It carries the link's own line **verbatim** rather than relabelling
it: the workflow expects a line like `Full article: <url>`.

**If the source folder has no thumbnails, pull each video's `maxresdefault.jpg` from
YouTube** rather than rendering new ones - that is the poster already live on the
channel, so the Facebook cover matches. **Match files to YouTube videos by duration,
not by title**: filenames drift from published titles.

**The `FB Reel Upload` node posts to `rupload.facebook.com`, not `graph.facebook.com`.**
Meta documents its auth as an `Authorization: OAuth <token>` header; the node instead
uses the existing Facebook Graph credential as a *predefined credential type*, which
n8n injects as `?access_token=` on the query string. **Verified working on 2026-08-20** -
rupload accepts the query string as well as the header, so no Header Auth credential is
needed. If it ever starts 401ing, that is the first thing to suspect and a Header Auth
credential (`Authorization` = `OAuth <page token>`) on that one node is the fix.

## Step 1 - Suggest 10 topics
Read `content-database.json` in `crypto-wiki-automation` (`posts`/`exchanges`/`crypto_ogs`). Gap-analyze vs existing titles; use WebSearch for trends (CMC exchange rankings page is JS-rendered - WebSearch only). Present 10 options with a one-line "why" each. **The chosen topic becomes title AND slug verbatim - keep it short.**

## Step 2 - Write the article (Claude writes it; n8n is fallback only)

**Claude writes the article directly. Do NOT trigger the "New Post" / "New Exchange" /
"New Crypto OG" workflows** - they still exist and still work, but they are a fallback,
not the path. Migrated 2026-10-03; the reasoning and the evidence are in CHANGELOG.

Why the change: the generation node runs `gpt-5-2025-08-07`, whose training predates
most of what these pages have to be current about. A measured example from the
2026-09-30 tokenized-stocks run, raw GPT-5 output versus what actually shipped: it wrote
"tokenized U.S. Treasury funds grew past $1 billion by 2024" when the figure was $26.4
billion by March 2026 - **off by 26x, stated with full confidence, and the quality gate
passed it**. It also opened with scene-setting ("Imagine buying a fraction of Apple...")
in violation of the answer-first rule, which the gate does not check either. Mechanically
its output was clean; the gate scored it 0 fail / 2 warn. The gap is factual currency and
framing, which is exactly what a gate cannot see.

**The cost of this change, stated plainly:** you lose the two-model check. GPT-5 used to
write and Claude used to audit, so their blind spots did not line up. Now Claude does
both. The sourcing discipline below is what replaces that independence - treat it as
mandatory, not advisory.

### Sourcing discipline (this is the part that replaces the second model)

- **Search before writing, not after.** Specifically search for events *after* the
  model's cutoff and after any existing page's `date`. The gap is always in what happened
  since, never in what is already written.
- **Every figure carries its own date in the sentence**, the same rule AGENTS.md sets for
  infoboxes, now applied to body prose too: "280 authorised CASPs as of 3 July 2026", not
  "roughly 280 CASPs".
- **Omit rather than estimate.** These are YMYL finance pages and, for OGs, living
  people. A missing number costs nothing; a confident wrong one is the whole risk.
- **Verify anything externally checkable.** `curl -sL -o /dev/null -w '%{http_code}'`
  every App Store / Play Store / social URL before it goes in. GPT-5 invented
  `apps.apple.com/app/asterdex` and `id=com.asterdex`, both nonexistent; that class of
  error is only caught by actually fetching it.
- **Look at the images before writing alt text.** `Read` each body image. Alt text
  written against an imagined picture is a documented failure here, and it bites in both
  directions: `law.jpg` looks like the obvious pick for a regulation article but contains
  a **US flag**, which is wrong on an EU topic.

### Procedure

1. Read the matching guidelines doc in the automation repo as the brief:
   `post_guidelines.md`, `exchange_guidelines.md`, or `crypto_og_guidelines.md`. They
   remain the source of truth for structure, tone, categories, and the body-image list.
   Some lines in them exist to patch GPT-5 habits; follow the substance, not the scolding.
2. Read `content-database.json` for valid link targets, and confirm each target against
   the MDX actually on disk - the DB drifts.
3. Research the topic. Note what is new since the last comparable page.
4. Write the MDX **directly into the site repo** (`crypto-wiki/content/{posts|exchanges|crypto-ogs}/<slug>.mdx`).
   This replaces the old two-hop route where n8n committed to the automation repo and
   Step 4 copied it across. Nothing is committed yet.
5. **Register it in `content-database.json`** in the automation repo - this is the step
   the `Update Database` node used to do and the easiest one to forget (it was missed on
   the first migrated post). Replicate it exactly:
   - key = slug with hyphens replaced by dots (`what-is-mica` -> `what.is.mica`)
   - value = `{ "slug": "<slug>", "title": "<display title>" }`
   - increment `next_orders.<type>` by 1
   - the file has **no trailing newline**; keep it that way or every future diff carries noise
6. Go to Step 3 and gate it. The gate is unchanged and now carries more weight, since it
   is the only automated check left.

## Step 3 - Quality gate (check the MDX you just wrote)
**Run the automated gate first:** `python3 scripts/quality_gate.py <path-to.mdx>` (script dir is this skill's folder). It checks all of the below deterministically and exits non-zero on any hard FAIL - fix those, re-run, then eyeball anything a script can't judge (image relevance, factual/date accuracy, link *aptness*).

It resolves the DB + image archive itself and infers the type from the path (`/exchanges/` -> exchange, `/crypto-ogs/` -> og, else post). Override with `--db` / `--archive` / `--type`, but the bare one-argument call is normally right. It echoes the resolved `type` as its first line - **check that line**.

Known non-issues it deliberately tolerates: markdown table separator rows (`| --- |`) are stripped before the dash check, `#anchor`/`?query` links validate against the base page, and link targets are checked against the DB **union the MDX actually on disk** (the DB can drift and miss live posts).

Checks: 1,200-2,500 words; 8-15 internal links, **bold** `**[Text](/path)**`, each page linked at most once, all slugs valid vs DB; exactly 2 body images **from the real archive** (never invented names) and **not repeated in posts published close together** - reusing an archive image across the site is fine and expected; what matters is that someone reading a few recent posts back to back never sees the same picture twice. The gate warns when a body image also appears in any of the 5 most recent other posts by frontmatter date (`--recent-window`). On a warning, swap in a different archive file, or fetch a new one with `pick_main_image.py`; no em/en dashes or `--` (plain `-` only); **no curly quotes** (`'`/`'`/`"`/`"` -> straight; applies to body AND the frontmatter description); no trailing metadata JSON (fenced or bare); ads never adjacent to images; images and ads never under a heading, after a `:` lead-in or inside a list (see **Image and ad placement** below); no References section; author `Oktay Shakirov`.
The Build node's auto-fixes (curly quotes, dashes) no longer run, because Claude writes the MDX directly - **get these right while writing** rather than expecting a cleanup pass. If a violation recurs across articles, fix the guidelines doc, not a workflow node. The notes below about workflow-node fixes apply only if you fall back to n8n generation.
**Persisting workflow fixes:** live n8n edits only survive in the gitignored `.n8n-backups/`. When a fix is **important/major** (fixes a broken workflow, changes a contract, or prevents a defect on every future run), also sync the live workflow into the repo's committed JSON snapshot (`crypto-wiki-automation/{new_post,share_post,...}.json`) and commit, so it survives an n8n reset - minor tweaks can stay live-only. Known deterministic fix already committed: Share `Set Slug` reads `={{ $json.slug }}` (was hardcoded, shared the wrong post). Live-only (not yet in committed JSON): New Post Build node curly-quote normalization.

Per-type conventions:
**Answer-first opening (all types).** The first paragraph must directly answer the question the title implies, in the first ~40-60 words. A "what is X" post opens with the one-sentence definition; a "X vs Y" or "best X" post opens by naming the answer and who it suits; an exchange/OG page opens with a plain one-line definition of what the entity is. This is the sentence Google lifts into a featured snippet and ChatGPT/Gemini quote - burying it behind scene-setting costs the citation. For question-shaped topics, also use a heading that matches the exact search phrase.

- **Post**: starts `## Heading`; `<ArticleAd />`; images `![alt](/images/posts/x.jpg)`; main image ≠ body images; frontmatter `categories` (fixed list) + optional `crypto-ogs`/`exchanges` (Title Case) + `draft: false`; description 150-160 chars. Proactively link relevant existing crypto-OGs. Avoid brand-heavy/ad-like archive images. **Every name in `crypto-ogs`/`exchanges` must actually be linked in the body** - the AI tends to list OGs it never mentions (the gate now fails on this); either add a real mention+link or drop the name. If you trim a body link, drop the matching frontmatter entry too.
- **Exchange**: `## Heading` (recent pages are plain, older ones bold - either passes); `<ArticleAd />`; body images `![alt](/images/posts/x.jpg)` from the archive; main image is a **brand logo** at `/images/exchanges/<slug>.png` (~16:9, 600-1200px wide, <100 KB) that the user supplies by hand - never Pexels. Frontmatter needs `title, meta_title, image, description, date, updated, order, authors, quickFacts, faqs, social` - **`meta_title`, `quickFacts` and `faqs` are mandatory** (both render in `layouts/ExchangeSingle.js`, and `faqs` feeds the `faqSchema()` JSON-LD, so omitting it silently costs the FAQ rich result; the AI leaves both out). description **90-125 chars** - the exchange card is a fixed tile and past ~125 chars it wraps to a 5th row and looks off next to the rest of the grid. `social` keys are limited to what `layouts/components/Social.js` destructures (website, twitter, discord, github, telegram, apple, android, facebook, instagram, linkedin, youtube, reddit, medium, wikipedia, ...) - anything else, e.g. `docs`, is silently dropped. Verify each social URL via WebSearch and drop unverified ones. **Always add `apple` and `android` links when the exchange ships mobile apps** - nearly all of them do, and the AI omits them or invents plausible-looking fakes (it guessed `apps.apple.com/app/asterdex` and `id=com.asterdex`, both nonexistent). Find the real listings via WebSearch or the exchange's own site/X account, then **confirm the developer name on the listing matches the exchange** (Aster's Play listing is developer "Aster DEX" / contact@asterdex.com) - store search is full of copycat wallet apps. `curl -sL -o /dev/null -w '%{http_code}'` both URLs before committing. Apple storefronts are per-country and a listing missing from one 404s there while working elsewhere, so if `/us/` 404s try `gb`, `de`, `ch`, `ee` and use one that returns 200 (Aster is not in the US/UK/DE stores; the page uses `ch`). Play Store URLs are global - no `hl=` needed. Fact-check the protocol/company specifics: GPT-5 tends to emit a generic exchange template with the name swapped in, so confirm founders, launch year, native token, architecture, and any major incident actually made it into the body.
- **Crypto OG**: `## **Bold Heading**`; quotes `> "..." - Name`; social block in frontmatter (verify links via WebSearch; drop unverified); no tags; ISO date + order; description 90-125 chars (same card grid as exchanges). **`meta_title`, `quickFacts` and `faqs` are mandatory here too** - `CryptoOgSingle.js` renders them as `PersonQuickFacts` and `ExchangeFaq` and feeds `faqSchema()`, exactly like the exchange layout, and all 33 live OG pages carry both. The skill used to list them under exchanges only and the gate only checked exchanges, so an OG could ship without them and silently lose the FAQ rich result plus the whole quick-facts panel; the gate now checks both types. Same failure mode as exchanges - the AI leaves both out unless told. Fact-check recent events (GPT-5 may miss them, e.g. verdicts/sentencings).

### Image and ad placement (all types)

This overrides the guideline docs wherever they differ. The GPT-era docs said to place images
"strategically within this section", and the result shipped on 13 exchange pages and 7 others:
an image wedged between a lead-in ("Bitpanda emphasizes security and regulation:") and the
list it introduces, which reads as if the picture were the first bullet. Fixed by hand on
2026-10-15. The site convention is:

- **A body image closes a section.** Put it after the section's last paragraph or list,
  directly before the next `##` heading. Never directly under a heading, never after a
  lead-in ending in `:`, never between list items. Choose a section whose content the
  image actually illustrates.
- **Spread the two images out.** Put them in different sections: one in the first half of
  the article and one in the second half. Never put one in the opening section or in the
  Conclusion.
- **Each section end holds one image or one ad, never both.** The gate fails an ad and an
  image with only a blank line between them.
- **Ads go at clean breaks:** after a finished paragraph or list. The same bans apply as for
  images: never under a heading, never after a `:` lead-in, never inside a list. A break
  between two paragraphs inside a section is fine, and so is the break between the two
  Conclusion paragraphs. Keep the first ad out of the intro (100+ words in, typically
  300-650). Spread the rest evenly so that ads and images roughly alternate down the page.
- **When an image's section already ends with an ad, keep the image there.** Move that ad
  to the clean spot farthest from its neighbouring ads and images, and keep the ad count.
  Don't solve it by pushing the image back up into the section.

The gate enforces all of this. It fails an image or ad placed under a heading, after a
lead-in or inside a list. It warns when an image is not the last block of its section,
when both images share a section, and when the first ad is under 100 words in.

## Step 3b - Freshness: the `updated` field

**Crypto facts decay faster than anything else this pipeline publishes**, and
`updated` is how the site says so. `PostSingle.js` feeds it to `dateModified` in
the article schema *and* prints a visible `Last updated:` line; without it both
fall back to the original `date`, so a page that was revised last week still
tells Google and the reader it is from whenever it was written. Only 6 of 63
posts carry it.

- **On a new post: omit it.** `date` alone is correct - the page has never been
  revised, and a `updated` equal to `date` is noise.
- **On any edit to a live post, set or bump `updated` to the edit date** (ISO,
  same format as `date`). This is the step that gets forgotten, because the edit
  itself feels like the whole job.
- **The things that go stale** are worth naming, because they are what a
  re-generation will not catch: protocol upgrades and hard forks, L1/L2
  landscape claims, exchange status and rankings, token models, "as of" figures,
  and anything phrased as a current state ("the largest", "recently", "so far").
  A real case on 2026-08-25: the Emin Gün Sirer OG page had no mention of
  Avalanche9000, the December 2024 Etna hard fork that restructured the entire
  subnet model - the single biggest change to the network the page is about.
- When fact-checking an existing page, **search for events after its `date`**
  specifically, rather than re-reading what is already there. The gap is always
  in what happened since, not in what was written.

## Step 3c - Backlinks: link older articles to the new page

A new page is an orphan until older articles link to it. Run, from anywhere:

```
python3 scripts/backlinks.py --target /<posts|exchanges|crypto-ogs>/<slug>          # report
python3 scripts/backlinks.py --target /<posts|exchanges|crypto-ogs>/<slug> --apply  # write
```

(script dir is this skill's folder; it defaults to `~/Coding/crypto-wiki`).
On posts it also appends the entity to the frontmatter `crypto-ogs:` /
`exchanges:` list, which the gate requires to match the body links.

**OGs and exchanges are matched by their title automatically. A new post is
not** - post titles are questions ("What Are Perpetual Futures?") that never
appear in prose. So for a new post, first add it to
`scripts/link_aliases.json` with the 1-3 phrases an article would actually
use ("perpetual futures", "perps"). Add nicknames for new OGs there too
(`"SBF"`, `"CZ"`), and mark a name `"review": true` if it is also an ordinary
word. When a match is the wrong sense in one article ("Enron's
liquidation"), add that article's slug to the alias's `skip_files` so later
sweeps do not re-add it.

A full-site sweep (`backlinks.py --apply` with no `--target`) is worth running
after a batch of new pages, or whenever the alias file grows.

Rules the script enforces, so you do not have to re-check them by hand:
one link per target per article, never a self-link, only in paragraph and
list prose (never headings, quotes, tables, images, components or their
props, existing links or bold spans), never a second link in a sentence that
already has one, and it stops once an article reaches 15 internal links -
the gate's upper bound. Articles already at 15 show as `CAPPED`; leave them.
`REVIEW` matches are words with a second meaning (Gemini, Bullish, Gate,
Lighter): read the context, and if it really is the entity, re-run with
`--target <path> --files <file> --approve-review --apply`.

**Do not bump `updated` for backlink edits.** Adding a link is not a content
revision, and moving `dateModified` on a dozen pages for that is noise.

Then gate every older file it touched and compare against the file's own
result before the edit - many older pages already fail checks the current
gate added later (image counts, description length), and the job is "no new
failures", not "fix every old page". Commit the edited older files together
with the new page in Step 5.

Why this exists: on 2026-11-20 a first full sweep found 223 missing links
across 103 of ~130 articles, including the brand-new Jeff Yan page that
nothing linked to. New pages only ever linked *outward*; nothing went back
and linked *in*, so every new page started as an orphan.

## Step 4 - Stage locally + pick the main image
The MDX is already in `crypto-wiki/content/{posts|exchanges|crypto-ogs}/` from Step 2 - do NOT commit yet. (The old copy-from-the-automation-repo hop is gone.)

### `meta_title` on exchanges and crypto-OGs

Both layouts fall back to a shared boilerplate title when `meta_title` is absent
(`<X> Review | In-Depth Exchange Analysis - Crypto Wiki`, `<X> | Achievements,
Contributions & Impact - Crypto Wiki`). That filler is byte-identical on every
page, spends ~30 of the ~60 usable characters saying nothing, and - the reason
this became mandatory - it answers the wrong intent. Search Console shows the
demand on these pages is encyclopedia-shaped: `trade republic wiki` (909
impressions, position 12), `michael saylor wiki`, `nexo crypto wiki`,
`coinex wikipedia`. Roughly 5,800 impressions across `*wiki*` queries. The
domain is `thecrypto.wiki`, so Google already treats the site as a plausible
answer for those; the word "Review" in the title reads as the wrong page type.
Meanwhile the bare brand terms (`okx`, `coinex`, `nexo`) sit at position 50-80
and are not winnable - the exchange's own site and Wikipedia own them.

Write it per page, max 60 characters, no em/en dashes:

- **The entity has "wiki" search demand** -> lead with wiki framing:
  `Kraken Wiki: Company Profile, Fees, Security & Staking`,
  `Ruja Ignatova Wiki: The Cryptoqueen, OneCoin & Where She Is`
- **It does not** -> keep review/bio intent but name what is actually
  distinctive, never generic filler:
  `MEXC Review: 1,500+ Altcoins, Zero-Fee Spot & 200x Futures`,
  `Do Kwon: Terra-LUNA Collapse, Arrest & Criminal Charges`

**Never put "Wikipedia" in a title, description or heading.** "Wiki" is a
generic term and free to use; "Wikipedia" is a Wikimedia Foundation trademark.
Ranking for the query `<entity> wikipedia` is legitimate; implying the page *is*
Wikipedia is not. The gate fails on this. For the same reason, never paste
Wikipedia prose - it is CC BY-SA, whose share-alike terms would attach to the
page. Facts are not copyrightable, so research and restate them instead.

**Encyclopedia intent wants scale and leadership facts**, and the AI omits them:
`founder`, `ceo`, `owner`, and where a figure is genuinely sourceable `users`,
`assets`, `valuation`. `ExchangeQuickFacts.js` renders these; anything not in
its `FIELDS` list is silently dropped. Every figure must be sourced and dated in
the value itself ("Around EUR 12.5 billion (December 2025 secondary share
sale)") - a bare number goes stale invisibly. Leave a field out rather than
guess: these are YMYL finance pages and living people.

**Main image (posts only - auto-fetched from Pexels).** Skip for crypto-OGs and exchanges - those need a specific person's photo or a brand logo, which stock search can't supply; ask the user to drop those in manually at the frontmatter path (OGs are 500px PNGs, ~500px wide).

Flow for a post:
1. Derive a concrete visual search query from the topic (e.g. `What Are Layer 2 Blockchains` -> `blockchain network technology abstract`; avoid brand-heavy/ad-like results). Aim for an editorial, aesthetically strong photo, not a clinical or literal one. Add a demographic word when the topic is adult-facing (`adult`, `mature man`, `woman`) - a bare query like `person covering ear` returns almost entirely children and teenagers.
   **Query the topic's headline subject, not a supporting mechanism inside it.** When a topic names two things (e.g. "AI" and "Bitcoin miners"), pick the one a reader scanning a feed would expect to see, which is usually the more novel or attention-grabbing noun - not whichever one happens to be structurally central to the article's argument. A real case on 2026-09-15: for `Why Wall Street Is Betting Big on Bitcoin Miners for AI?`, the query `industrial power plant electricity grid infrastructure` was reasoned from the article's mechanism (miners win because they already have cheap power) and returned three technically-relevant but flat substation photos; the editor rejected all three and supplied a humanoid-robot photo instead, because the piece is fundamentally an AI story and a reader expects to see AI, not the electrical grid underneath it. When in doubt, default toward whichever subject the title leads with.
2. Run `scripts/pick_main_image.py --query "<query>" --slug <slug> --out <scratchpad>/imgpick --archive crypto-wiki/public/images/posts [--width 800]` (script dir is this skill's folder; default width 800 for posts). It downloads candidates, resizes to the standard width, re-encodes JPEG < 200 KB, and prints a JSON manifest (file path, KB, photographer, Pexels URL).
   **Always pass `--archive`.** Pexels re-serves its popular stock constantly, so candidates are frequently a photo already published under another slug - the script aHashes each candidate against the archive, drops anything within `--dup-threshold` (default 6), backfills a replacement, and reports what it rejected on stderr.
3. `open` the `candidate_*.jpg` AND send them with `SendUserFile` (`display: "render"`) so they appear inline in chat, then ask which to use. Offer a re-roll (`--page 2`, or a new `--query`); expect to need 2-3 rounds before one lands, and vary the *direction* between rounds rather than just re-running the same query.
4. On pick, copy the chosen candidate to `crypto-wiki/public/images/posts/<slug>.jpg` and delete the preview dirs. The main image is frontmatter-only and has no alt text, so there is nothing to rewrite there - instead `Read` both **body** images and check their alts, which are written blind against an imagined image (a real case: `futuristic-ui.jpg`, a person at a laptop with data overlays, was captioned "an AI agent approving and signing a crypto transaction").

   If the user supplies a specific Pexels photo URL instead of picking a candidate, pull it by id via `GET https://api.pexels.com/v1/photos/<id>` (auth header is the bare key), download `src.original` with `?w=1600`, then `sips -Z 800` + JPEG re-encode. Still dup-check it against the archive - `pick_main_image.ahash` / `archive_hashes` are importable for exactly this. Pexels needs no attribution, but the manifest keeps the photographer/URL if the user ever wants to credit.

Site standards: posts ~800px wide JPG (existing archive is 800-900px, ~70 KB); crypto-OGs 500px. The script already keeps every candidate < 200 KB.

Then let the user review (offer dev server). Fold their feedback into guidelines/workflow so the next run is right by default.

## Step 5 - Push (only on explicit approval)
Commit post + ALL new images (check `git status` for untracked images - a missing image ships a broken page) + every older article Step 3c edited to `crypto-wiki`, push. Then **DEPLOY GATE**: poll the production article URL AND main-image URL until both return 200, using the exact hosts + path shapes from the **Production URLs** table at the top of this skill (`curl -sL`). If the first poll returns `000`, stop and fix the URL - that is a bad host, not a slow deploy. Never share before this passes - the banner generator fetches the main image from production (black-spot banner otherwise).

### Step 5b - Push notification (automatic)
**Nothing to run.** The push to main triggers `.github/workflows/notify-new-content.yml`, which waits for the deployment to go live and then syncs to Firestore, which sends the notification. Check the repo's Actions tab to confirm the run went green - it takes a few minutes because it waits on the deploy.

If the run failed or timed out, re-run it from the Actions tab, or send it by hand from the site repo with `npm run sync-content`. Never move the sync into `npm run build` - it used to live there, which is exactly why taps in the first ~15s hit a 404.

## Step 6 - Share (only on explicit approval - posts publicly)
Before running: confirm the share image doesn't already exist in the automation repo (`images/posts/<slug>.png` or `images/crypto-ogs/<slug>.png` via GitHub API; if present from a previous run, `git rm` + push first - the Upload node is create-only and fails with "sha wasn't supplied").
**Render the banner privately and look at it first - every time:** `python3 scripts/preview_banner.py --type <post|exchange|og> --slug <slug> --out <scratchpad>`, then `Read` the PNG. It runs a throwaway copy of the workflow up to the image node, so nothing uploads or posts. If the photo area is black, wait a minute and re-run; do not share until it is right. The deploy gate alone does not prove this: it polls from here, while APITemplate fetches the photo from elsewhere. On 2026-12-24 the gate passed, the share started about a minute later, and a banner with a black photo went out.
Run the matching Share workflow. It posts to Telegram (binary upload), Instagram + Facebook (Twitter nodes are intentionally disconnected - no X API). Verify: every node success; Telegram result has a `photo` array (**nested at `result.photo`, not top-level** - checking the top level looks like a failure on a perfectly good run); Facebook/Instagram outputs each carry an `id`; download the run's APITemplate `download_url_png` and view it to confirm the banner rendered (title + photo, no black spot).
**If a bad banner still gets out:** only Telegram and Instagram carry it. Facebook is a link post whose preview comes from the page's `og:image`, so check it before calling it broken - it is usually fine. Replace the PNG in the automation repo, use the commit-pinned raw URL (`raw.githubusercontent.com/<owner>/<repo>/<sha>/...`), re-post those two channels, then delete the bad Telegram message. Deleting public posts needs the user's OK, channel by channel.
**Single-channel re-share**: temporarily remove the other channel targets from `Format Social Post`'s connections, run, then restore.

## Safety
- Never push or share without the user's explicit go for that step.
- Secrets: `.n8n-api-key` (REST), `.pexels-api-key` (Step 4 images), and the MCP bearer token (in `~/.claude.json`) - never commit or echo them.
- Workflow edits: backup JSON to `.n8n-backups/` first; verify the PUT response.
