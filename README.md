# Shorts Factory: automated faceless YouTube Shorts

A GitHub Actions workflow that writes, voices, animates, renders and uploads a 45–55 second
vertical YouTube Short up to 10 times a day. There are no servers to run: it uses Claude for the
script, free edge-tts for the voice, Pexels for stock footage, Remotion for motion graphics,
and the YouTube Data API for uploads.

```
generate_script.py  Claude brainstorms 5 topics, scores their hooks, writes 5-7 timed beats (JSON)
        │           deduplicated against data/history.json
generate_tts.py     edge-tts narration + word-level timestamps (words.json / captions.vtt)
        │           scenes aligned to the exact moment their first word is spoken
fetch_stock.py      Pexels vertical HD clips for "pexels_stock" beats (never reuses a clip ID)
        │           FFmpeg: cover-scale, crop to 1080x1920, 30 fps, trim/loop to the beat
render_video.py     Remotion renders 1080x1920@30: kinetic type, stat charts, stock + Ken Burns,
        │           transitions, word-by-word captions, progress bar, music ducked to -22 dB
        │           FFmpeg masters loudness to -14 LUFS → output/short.mp4
upload_youtube.py   uploads with #Shorts, madeForKids=false, logs the video ID/URL to history.json
        │
workflow            commits data/history.json back to main as github-actions[bot]
```

## What's in the repo

| Path | Purpose |
|---|---|
| `.github/workflows/daily-shorts.yml` | Runs 10 times a day on a cron schedule, or on demand from the **Run workflow** button. Has a dry-run mode. |
| `scripts/generate_script.py` | Claude script generation with structured JSON output, hook scoring and dedup. |
| `scripts/generate_tts.py` | edge-tts voice-over, word timestamps and scene alignment. |
| `scripts/fetch_stock.py` | Pexels search, download and FFmpeg normalisation. |
| `scripts/render_video.py` | Builds the Remotion props, renders, then masters with FFmpeg. |
| `scripts/upload_youtube.py` | Non-interactive YouTube upload using a refresh token. |
| `scripts/get_youtube_token.py` | A helper you run once on your own computer to get `YOUTUBE_REFRESH_TOKEN`. |
| `scripts/make_placeholder_music.py` | Synthesises a royalty-free placeholder music bed at `assets/bg-music.mp3`. |
| `scripts/run_pipeline.py` | Runs every step locally with one command. |
| `scripts/daily_cap.py` | Skips a run before it spends anything once today's upload cap is reached. |
| `remotion/` | The Remotion project: the `Short` composition and its components. |
| `data/history.json` | Published topics, YouTube IDs and used Pexels clip IDs. Committed after each upload. |
| `data/sample_script.json` | An offline script, so dry runs work without an Anthropic key. |
| `assets/bg-music.mp3` | The background music bed (a placeholder; replace it with your own track). |
| `docs/` | The app's home page and privacy policy, served by GitHub Pages. Google needs both links before the OAuth app can be published. |

### Remotion components (`remotion/src/components`)

- **KineticText**: words spring in one after another, and the key word gets an accent highlight that wipes in behind it. The hook is fully composed on frame 0, because that frame doubles as the thumbnail in the feed.
- **StatCallout** (`remotion_chart`): a counting hero number with a progress ring, or animated comparison bars that highlight the largest value.
- **StockScene** (`pexels_stock`): footage with a slow Ken Burns push and pan, a brand colour grade, legibility gradients and a kicker headline.
- **Captions**: Hormozi-style captions showing 1–3 huge uppercase words with a thick outline. The word being spoken pops and turns the accent colour. Timing comes from edge-tts `WordBoundary` events.
- **Overlays**: a segmented progress bar (one segment per beat), four scene transitions (zoom-blur, whip pan, rise, RGB glitch), and a flash plus light-sweep on every cut.
- **MusicBed**: music sits at **-22 dB** while the narrator speaks and rises gently to -16 dB in pauses. It has a fast attack, a slow release, and fades in and out.
- **Background**: drifting colour glows over a dark gradient, a scrolling grid, and a large outlined word in the background. Four colour themes are available; each video picks one from its title.

---

## Setup

You need four repository secrets: an Anthropic API key and three YouTube OAuth values. A
Pexels API key is optional: without one, the beats that would show stock footage use kinetic
typography instead. Setup takes about 20 minutes.

### 1. Put this code in a GitHub repository

Create a new repository (private is fine) and push this folder to its `main` branch:

```bash
git init -b main && git add . && git commit -m "Shorts factory"
```

```bash
git remote add origin https://github.com/<you>/<repo>.git && git push -u origin main
```

### 2. `ANTHROPIC_API_KEY`

1. Sign in at <https://console.anthropic.com>.
2. Add credits under **Settings → Billing**. Each Short costs roughly $0.01–0.05.
3. Go to **Settings → API Keys → Create Key**, name it `shorts-factory`, and copy the key (it starts with `sk-ant-`).

The default model is `claude-sonnet-5-5`. (`claude-sonnet-4-5` was retired on 2026-11-30.) To
use a different model, set the repository variable `ANTHROPIC_MODEL`.

### 3. `PEXELS_API_KEY` (optional)

> As of December 2026 Pexels has paused new API keys ("New API key issuance is currently
> paused"). Skip this step if you can't get one: the factory still runs and publishes, with
> kinetic typography in place of stock footage. Add the secret later and footage comes back.

1. Create a free account at <https://www.pexels.com/join/>.
2. Open <https://www.pexels.com/api/new/>, fill in the short form ("personal YouTube Shorts automation" is fine) and submit it.
3. Copy the key shown under **Your API Key**. The free tier allows 200 requests an hour and 20,000 a month, which is plenty.

### 4. YouTube OAuth: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`

Before you start, sign in to YouTube with the Google account that owns the channel. If the
channel doesn't exist yet, create it at <https://www.youtube.com/create_channel>.

1. **Create a Google Cloud project.** Go to <https://console.cloud.google.com/projectcreate>, name it `shorts-factory`, and click **Create**.
2. **Enable the API.** Open <https://console.cloud.google.com/apis/library/youtube.googleapis.com>, check that your new project is selected, and click **Enable**.
3. **Set up the consent screen.** Open **Google Auth Platform** (<https://console.cloud.google.com/auth/overview>); older consoles call it **APIs & Services → OAuth consent screen**.
   - **Branding**: enter an app name (for example `Shorts Factory`) and your email for both the support and developer contact fields.
   - **Audience**: set the user type to **External**.
   - **Data Access**: click **Add or remove scopes** and add `.../auth/youtube.upload` and `.../auth/youtube.readonly`.
   - **Audience → Publishing status**: click **Publish app** to move it to **In production**.

   > ⚠️ Don't skip publishing. While the app is in *Testing*, Google expires refresh tokens after **7 days** and the scheduled uploads start failing. A personal app doesn't need Google's verification. You'll see an "unverified app" warning once during sign-in; click **Advanced → Go to Shorts Factory (unsafe)**.
4. **Create the OAuth client.** Go to **Clients → Create client** (in older consoles: **Credentials → Create credentials → OAuth client ID**), choose **Application type: Desktop app**, click **Create**, then **Download JSON**.
5. **Get the refresh token.** Run this once on your own computer. It opens a browser so you can sign in.

   ```bash
   pip install google-auth-oauthlib google-api-python-client
   ```

   ```bash
   python scripts/get_youtube_token.py --client-secrets ~/Downloads/client_secret_XXXX.json
   ```

   Sign in with the account that owns the channel. If the channel belongs to a Brand Account, pick the Brand Account. The script confirms the channel name and prints the three values: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` and `YOUTUBE_REFRESH_TOKEN`.

   If the GitHub CLI (`gh`) is signed in, add `--github-repo YOUR_USER/YOUR_REPO` and the script saves the three values as repository secrets itself instead of printing them, so you can skip them in step 6.

> ⚠️ **Public uploads require a YouTube API audit.** YouTube locks videos uploaded through
> the API to **private** until the Cloud project passes Google's free compliance audit. This
> applies to every project created after July 2020. The pipeline still uploads and logs every
> video; they just stay private until the audit is approved. Apply with the
> [YouTube API Services audit form](https://support.google.com/youtube/contact/yt_api_form);
> approval usually takes a few days to a few weeks. Until then, set the variable
> `YT_PRIVACY=private` and publish videos by hand in YouTube Studio.

### 5. Add the secrets to GitHub

In your repository, go to **Settings → Secrets and variables → Actions**. On the **Secrets**
tab, use **New repository secret** to add each of these five:

| Name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | `sk-ant-...` from step 2 |
| `PEXELS_API_KEY` | the key from step 3 (optional) |
| `YOUTUBE_CLIENT_ID` | printed by `get_youtube_token.py` |
| `YOUTUBE_CLIENT_SECRET` | printed by `get_youtube_token.py` |
| `YOUTUBE_REFRESH_TOKEN` | printed by `get_youtube_token.py` |

Optionally, on the **Variables** tab, add any of these:

| Variable | Default | Meaning |
|---|---|---|
| `AUTO_PUBLISH` | *(unset)* | Set to `true` to turn on the schedule. See step 7. |
| `MAX_UPLOADS_PER_DAY` | `6` | The most Shorts published per day (Pacific time). Raise it to `10` once Google approves more quota. See [Posting 10 a day](#posting-10-a-day). |
| `NICHE_TOPIC` | `Mind-blowing tech, science, and history facts` | The channel niche. |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Any current Claude model ID. |
| `TTS_VOICE` | `en-US-AndrewNeural` | Any edge-tts voice. Run `edge-tts --list-voices` to see them. |
| `YT_PRIVACY` | `public` | `public`, `unlisted` or `private`. |

Also check **Settings → Actions → General → Workflow permissions**. It should be **Read and
write permissions**, which lets the bot push `data/history.json`.

### 6. Test it with a dry run

1. Open the **Actions** tab and select **Daily Shorts** in the sidebar.
2. Click **Run workflow**, leave **Dry run** checked, and click **Run workflow** again.
3. When the run finishes (about 8–15 minutes on the first run; caching makes later runs faster), open it and download the **short-N-dry-run** artifact. It contains `short.mp4` together with the script, timeline, captions and stock credits.

A dry run never uploads anything and never changes `history.json`. If a secret is missing,
the dry run still finishes using offline fallbacks (the sample script and generated placeholder
clips), so you can test the rendering side before every key is set up.

### 7. Go live

1. Click **Run workflow** again, this time with **Dry run** unchecked. That run uploads the Short, logs its URL in `data/history.json`, and commits the file to `main`.
2. When you're happy with the result, add the repository variable **`AUTO_PUBLISH` = `true`**. From then on the workflow runs 10 times a day, about every 2.4 hours (at :17 past 00, 02, 05, 07, 10, 12, 14, 17, 19 and 22 UTC). With YouTube's default quota, only the first 6 runs of each day publish; the rest skip themselves in a few seconds. To change the times, edit the `cron:` line in the workflow.

## Posting 10 a day

The schedule already runs 10 times a day. What limits you is YouTube's API quota: each Google
Cloud project gets 10,000 units a day, an upload costs about 1,600, so the default allows **6
uploads a day**. The quota resets at midnight Pacific time. `MAX_UPLOADS_PER_DAY` (default `6`)
matches that limit. Once the day's cap is reached, the remaining runs stop in their first few
seconds, before spending any Claude credits or render time, rather than rendering a video that
YouTube would reject with `quotaExceeded`.

To publish 10 a day:

1. **Request more quota.** Use the [YouTube API Services audit and quota extension form](https://support.google.com/youtube/contact/yt_api_form), the same form as the public-upload audit in step 4. You can apply for both at once. Ask for at least **20,000 units a day** (10 uploads × 1,600, plus some margin).
2. **Verify the channel** at <https://www.youtube.com/verify>. Unverified channels have a lower daily upload limit of their own, which the API reports as `uploadLimitExceeded`.
3. **Raise the cap.** After Google approves the increase, set the repository variable `MAX_UPLOADS_PER_DAY` to `10`.

Don't create extra Cloud projects to get around the quota. YouTube's API policies forbid it,
and it can get your API access revoked.

**GitHub Actions minutes:** 10 runs a day at 10–15 minutes each is about 3,000–4,500 minutes a
month. That's free in a public repository. A private repository includes 2,000 free minutes a
month, so expect to pay for the overage (about $0.008 a minute on Linux runners), or lower the
schedule.

**Quality:** YouTube's "inauthentic content" policy targets channels that mass-produce
near-identical videos, which can cost you monetisation. At 10 a day, vary the niche and check
the videos regularly.

---

## Running locally

You need Python 3.10 or newer and Node 20 or newer. You don't need a system FFmpeg, because
the `imageio-ffmpeg` wheel provides one.

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

```bash
(cd remotion && npm ci && npx remotion browser ensure)
```

```bash
cp .env.example .env
```

Fill in `.env`, then run one of these:

```bash
python scripts/run_pipeline.py --dry-run --offline
```

```bash
python scripts/run_pipeline.py --dry-run
```

```bash
python scripts/run_pipeline.py
```

- `--dry-run --offline` uses no API keys: it renders `data/sample_script.json`.
- `--dry-run` uses Claude and Pexels and renders the video, but doesn't upload it.
- With no flags, the pipeline renders, uploads, and logs the video in history.

The result is written to `output/short.mp4`. You can also run each step on its own, for
example `python scripts/generate_tts.py`; they pass data to each other through `build/`.

To call Claude locally without an API key, sign in with `ant auth login` and run the pipeline
with `--online`.

Remotion development:

```bash
cd remotion && npm run studio
```

```bash
cd remotion && npm run test:still && npm run test:clip
```

`npm run studio` opens a live preview of the `Short` composition using the built-in sample
props. `npm run test:still` and `npm run test:clip` render a sample frame and a sample clip to
`remotion/out/`. To preview a real run, render it with that run's props:
`npx remotion render src/index.ts Short --props=../build/props.json --public-dir=../build`.

## Configuration reference

All settings are environment variables. Locally they go in `.env`; in GitHub they are secrets
or variables.

| Variable | Default | |
|---|---|---|
| `DRY_RUN` | `false` | `true` renders the video but never uploads it. |
| `NICHE_TOPIC` | tech/science/history facts | The niche for topic brainstorming. |
| `ANTHROPIC_MODEL` / `ANTHROPIC_EFFORT` | `claude-sonnet-5-5` / `medium` | The model and its effort level. Refusal fallbacks are on for models that support them. |
| `MIN_HOOK_SCORE` | `7` | The script is regenerated (up to 3 tries) when the chosen hook scores lower than this. |
| `TTS_VOICE` / `TTS_RATE` / `TTS_PITCH` | `en-US-AndrewNeural` / `+5%` / `+0Hz` | edge-tts settings. If the narration comes out shorter than 44 s or longer than 57 s, it's re-voiced once at a corrected rate. |
| `MUSIC_DUCK_DB` / `MUSIC_GAP_DB` | `-22` / `-16` | The music level under speech and in pauses. |
| `DISABLE_MUSIC` | `false` | Turns the music bed off. |
| `PEXELS_FALLBACK_QUERY` | `technology abstract` | The search used when a beat's own query finds nothing new. |
| `REMOTION_CONCURRENCY` / `RENDER_CRF` | `100%` / `20` | Render parallelism and quality. |
| `YT_PRIVACY` / `YT_CATEGORY_ID` | `public` / `28` | `28` is Science & Technology; `27` is Education. |
| `YT_SYNTHETIC_MEDIA` | `true` | Declares altered or synthetic content (the AI voice) to YouTube. |

## Background music

`assets/bg-music.mp3` is a placeholder pad that `scripts/make_placeholder_music.py` generated
with FFmpeg, so it carries no third-party rights. Replace it with a track you have the rights
to, such as one from the YouTube Audio Library (Studio → Audio library) or Pixabay Music. You
can also drop several `.mp3` files into `assets/music/`, and each video will use one at
random. To recreate the placeholder:
`python scripts/make_placeholder_music.py --force`.

## Deduplication and state

`data/history.json` keeps every published Short (topic, title, hook score, YouTube ID and URL,
date) and every Pexels clip ID used so far. Each new run works like this:

- The 60 most recent topics and titles are sent to Claude as an avoid-list.
- The new script is fuzzy-matched against the whole history. A near-duplicate is rejected and regenerated.
- Pexels clip IDs that appear in the history are skipped, and no clip is used twice in the same video.

## Costs and limits

- **Claude**: about $0.01–0.05 per Short.
- **edge-tts**: free, and needs no key.
- **Pexels**: free, with attribution in the description added automatically.
- **YouTube Data API**: 10,000 quota units a day. An upload costs about 1,600, so the limit is about 6 uploads a day per Cloud project unless Google grants more. See [Posting 10 a day](#posting-10-a-day).
- **GitHub Actions**: about 8–15 minutes per run. Skipped runs take under a minute. Free for public repositories; private repositories have 2,000 free minutes a month.
- **Remotion license**: free for individuals and companies with up to 3 employees. Larger companies need a [company license](https://www.remotion.pro/license).
- **Scheduled workflows**: GitHub disables them in public repositories after 60 days without activity. The history commits normally count as activity.

## Content quality and policy

YouTube demonetises "inauthentic" (mass-produced, repetitive) content. The prompts aim for
specific, accurate, varied facts, and the pipeline discloses the AI narration through
`containsSyntheticMedia`. Still, watch the first batch of videos, adjust `NICHE_TOPIC`, the
prompt in `scripts/generate_script.py` and the visuals, and spot-check facts from time to time.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `could not refresh the YouTube token` / `invalid_grant` | The consent screen is still in *Testing* (tokens expire after 7 days), or access was revoked. Publish the app, then re-run `get_youtube_token.py` and update the secret. |
| Uploads always end up private | Your Cloud project hasn't passed the YouTube API audit yet. See the warning in step 4. |
| `quotaExceeded` | `MAX_UPLOADS_PER_DAY` is set higher than your quota allows. Lower it, or request more quota (see [Posting 10 a day](#posting-10-a-day)). |
| `uploadLimitExceeded` | The channel reached YouTube's own daily upload limit. Verify the channel at <https://www.youtube.com/verify>. |
| Runs finish in seconds with "Skipped" | The daily upload cap was reached. This is expected; it resets at midnight Pacific time. |
| Push of `history.json` fails | Set **Workflow permissions** to *Read and write* (step 5). |
| edge-tts errors on CI | The step retries 4 times. If it keeps failing, check the edge-tts project for a newer release and bump `requirements.txt`. |
| A beat shows kinetic text instead of footage | Pexels found no unused vertical clip for that query. The beat is downgraded on purpose rather than failing the run. |
