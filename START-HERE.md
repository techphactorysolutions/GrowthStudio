# Growth Studio for Instagram

Use Growth Studio for your personal Instagram or an account about any subject. The desktop app opens in personal mode. Pick a focus and audience, draft original posts, share them in Instagram and track results. Connecting a professional account enables the scheduled publisher and automatic insights. The queue and account history survive restarts.

## First run

1. Install Python 3.10 or newer if needed. On Windows, extract the entire ZIP, then double-click **Start-Windows.cmd**. On Mac or Linux, open a terminal in the extracted GrowthStudio folder and run `python3 studio.py`. The core studio and hosted media links use Python’s standard library. Local imports and generated visuals have the dependencies below.
2. The dashboard opens at **http://127.0.0.1:8765** on that computer. On a phone you can use your existing remote desktop connection to that computer. The bot itself runs on the computer.
3. In **Studio**, start with **Personal / everyday life** or click **Change focus**. In **Setup → Account profile**, enter any subject, the people you want to reach and how you speak. Click **Save preferences**. The studio adapts its starter ideas and AI writing brief to that account.
4. Click an experiment and replace the prompt with what your own media shows. Write or generate a caption and click **Save draft**.

## Run Autopilot

1. Start Ollama on this computer. In **Setup**, choose an installed chat model (for example your local Qwen), describe this account and save your preferences.
2. Open **Autopilot**. Choose your goal, enter topics on separate lines, and pick an interval. The default is one post every 24 hours. Under **Media bank**, choose **Photo** or **Reel**, select a file on this computer and describe what it shows. Click **Add to bank**. You can also enter a direct HTTPS media link. The studio uses these in order, once each.
3. For an ongoing supply after the bank runs out, enable **Generate posts**. On Windows run **Install-Card-Support.cmd** once, or run `python -m pip install "Pillow>=11" pillow-heif` with the same Python that runs the studio. Photo cards are 1080×1350. For 1080×1920 animated text Reels, also install [FFmpeg](https://ffmpeg.org/download.html) with H.264 and AAC and make `ffmpeg` available on PATH. Reopen the studio. Select photo cards, animated Reels, or alternate between both. A generated Reel reveals the text in two stages and has a silent audio track. Uploaded original Reels retain their own footage and sound.
4. **Start automatic drafts** works with a standard personal or private account. No Instagram token or media host is required. The studio creates the media and caption on schedule. Download the file from Autopilot posts or the post queue, copy its caption and post in Instagram. Once an item becomes a draft it is consumed from the bank. Starting live mode later applies to new cycles.
5. For hands-off publishing on your own handle, connect your **Instagram Creator or Business account** in Setup, then select **Start live publishing**. If you use local imports or generated visuals, first save the `cloudinary://…` environment URL from your Cloudinary API Keys page under **Media hosting**. You can also set `CLOUDINARY_URL` when starting the app. The studio uploads prepared local files to that host for Meta to fetch. Existing direct media URLs need no separate hosting integration. Cloudinary stores the uploaded files in your own account and its plan limits apply.
6. The first eligible cycle runs within about 15 seconds, plus generation, upload and Instagram processing time. Keep the Windows computer awake and online and leave the studio and Ollama running. The browser tab can close. For launch after a Windows sign-in, place a shortcut to **Start-Windows.cmd** in your Startup folder (Win+R, `shell:startup`). The saved mode survives restarts. After downtime the studio runs one due cycle; it does not publish a backlog.
7. **Pause autopilot** stops future cycles and returns its queued, unpublished posts to drafts. Actions already sent to Instagram may finish. Manual scheduled posts keep their own schedule. Change the content plan while paused. Your existing drafts, historical metrics and account bindings persist through the update.

The writer uses your focus, tone, goals, topics and eligible recent measurements to select an angle and write captions. It checks previous titles and caption fingerprints before adding generated content. New accounts start with editorial experiments until qualifying results arrive. Generated graphics are general content for your niche. Use the media bank for true personal stories, actual repairs or genuine footage.

### Import photos and videos

If your photos are on your phone, first copy them to the computer running the studio. **Install-Card-Support.cmd** installs support for JPEG, PNG, WebP and HEIC photos. For MOV or MP4 clips, install FFmpeg with H.264 and AAC. Each input file can be up to 64 MiB. The studio prepares a separate JPEG or MP4, preserves photo orientation, removes photo EXIF metadata and keeps the clip’s first audio track when available. It leaves the original on your computer. Use **Preview import** in the bank to check the result. You can remove an unused import or download a prepared file from its draft.

### Optional public comment replies

In live mode you may enter one `Question? | Your approved answer` per line under **Optional replies**. Grant `instagram_business_manage_comments` to the Meta app and reconnect with the updated token. Every 30 minutes the bot checks up to 25 top-level comments on each of the five newest posts. It considers new questions since activation, matches the entire question ignoring case, whitespace and punctuation, and skips threads with replies. It sends up to five matching public replies per rolling 24 hours. Ambiguous send results are logged for inspection without resending. Leave the field empty to disable replies. Direct messages, account settings and following decisions remain in Instagram.

### Recovering unattended runs

Activity shows processing or service errors. A failed generation or media upload backs off from five minutes to two hours. If the bank is empty and generated media is disabled, add more originals and the next retry will pick one up. For uncertain publications the studio checks the existing container before preparing another live post. If a live post returns to drafts with a publishing error, inspect the queue and fix the cause before restarting. In live mode the studio periodically renews eligible long-lived Instagram tokens. An expired or revoked token needs a new authorization in Setup. Credentials are stored locally in the private data folder or your environment. Keep those files private.

[Meta publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/) · [Meta comment moderation](https://developers.facebook.com/docs/instagram-platform/comment-moderation/) · [Cloudinary uploads](https://cloudinary.com/documentation/upload_images)

## Use a standard personal account

- Click **Copy caption**. In Instagram, select your original photo or video, paste the caption, and publish. You can keep your current account type and privacy settings. This workflow requires no Instagram token or hosted media URL.
- After you post, choose **Mark as posted** on that saved draft. In **Results → Manual results**, select the post and enter the likes displayed in Instagram. You can update a previous count. Enter the total followers shown on your account to track change from your first entry.
- Compare likes for posts of the same format after similar amounts of time. If you choose **Earn likes**, the AI can use manually entered like counts recorded at least 48 hours after marking a post. It uses these when comparable API data is unavailable. Follower totals describe the whole account. Manual mode cannot attribute a new follower to a specific post.

## Use it for another niche or account

For a different niche on the same account, change **Setup → Account profile** at any time. Examples include fitness, coffee, art, tech repair or small business. You can also type a specific subject such as urban bird photography.

For a different Instagram account, extract the clean ZIP into its own folder and launch that copy after closing the first. Each account then has its own preferences, drafts, results and connection.

**Updating an earlier copy?** Close the running studio and copy the new program files into your existing GrowthStudio folder. Keep its existing `data/` folder for your drafts, preferences and account history.

## Enable AI writing

Install and start [Ollama](https://ollama.com/download) locally. An already installed chat model works. If you need a starting model, run `ollama pull qwen2.5:7b` in a terminal. In **Setup**, enter your audience and tone, click **Find models**, choose your model and save. Back in Studio, enter the facts from your original photo or video, choose your goal and click **Draft with AI**. It generates a caption and one experiment. You can edit the caption. Large models can take a few minutes. The writer sends its prompt, your brief and recent performance examples to Ollama on this computer.

## Connect a Creator or Business account for automation

1. Use a **Creator** or **Business** account. A personal profile can be switched to a professional account in Instagram if you choose.
2. Open the [Meta App Dashboard](https://developers.facebook.com/apps/), create or select a business app for Instagram, and add the Instagram product/API with Instagram Login. Choose **Instagram → API setup with Instagram business login**. Add the account you manage. Accept the Instagram tester invitation in that account if Meta prompts you.
3. Enable `instagram_business_basic`, `instagram_business_content_publish` and `instagram_business_manage_insights`. In the app dashboard use **Generate token** beside your account and authorize Meta's account prompt. A dashboard-generated token normally lasts 60 days. Generate a replacement when needed.
4. Paste that Instagram user token into **Setup → Instagram user access token** on your private local dashboard. Click **Connect account** and check the displayed @username. The initial connection reads the account and starts an insights sync. Publication begins only for items you schedule.
5. Tokens are stored as a local file under `data/`. Keep that folder private and out of Git, cloud shares and ZIPs. **Disconnect** deletes the studio’s token and returns queued posts to drafts. To revoke access at Meta, remove the app in the Instagram account’s app permissions. This workspace is bound to the first connected account. Use a separate extracted folder for another account and run one copy at a time.

[Meta's first API call and dashboard token guide](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/get-started/)

## Schedule original media

For a draft that already contains a local file, configure **Autopilot → Media hosting**, keep the media URL blank and select **Schedule post**. Scheduling uploads the prepared file. For other drafts, supply a **direct, publicly accessible HTTPS file URL** for your own JPEG photo or MP4/MOV Reel. For a Reel, a vertical 9:16 MP4 using H.264 video and AAC audio is a practical starting point. Use a URL from your website or media host. Open it in a private browser window and check that it serves the actual file without a sign-in or preview page. A signed URL must still work when the post is due. The bot gives this URL to Meta to fetch the file. You provide the footage or photo.

Select a date and time in your browser’s displayed timezone. **Schedule post** saves the draft and arms that individual post for publication. Keep the computer awake, online, and the Python process running. The browser tab can close. To withdraw a scheduled post before publication begins, select **Return to drafts**. A post more than 15 minutes overdue returns to drafts for rescheduling. Allow a few minutes for Meta to process media.

If an interruption leaves the outcome unclear, the queue shows **Verify**. Click **Check publication status**. The bot retains the original container and checks it without repeating the publish request. If Meta cannot confirm it yet, check your profile and wait before scheduling another copy.

[Meta’s publishing guide and media requirements](https://developers.facebook.com/docs/instagram-platform/content-publishing/)

## Learn what earns followers and likes

**Results** imports up to 12 recent media items per sync, keeps feed posts and Reels, and displays up to 50 tracked posts. The bot syncs at connection and roughly every 12 hours while it runs. **Sync insights** refreshes on demand. The account total and net change use real follower counts from your first recorded baseline. That change includes both follows and unfollows across the entire account.

The table lets you compare likes, shares, saves and available follows per 1,000 accounts reached within each format. Missing figures appear as a dash. The writer uses same-format examples measured at least 48 hours after publication. Each table row shows its measurement time. If a new sync omits a previously known metric, the app keeps the earlier measurement together so the rate uses counts from the same update. For a follower goal it uses attributed follows on feed posts and shares on Reels as an indication of distribution. For a likes goal it uses likes per reach. When choosing examples for the AI, the studio smooths each post’s rate toward your own average for that format, using the median reach of your comparable posts as the weight. This reduces the influence of tiny samples. The results table reports raw counts and rates. The recommendations show how many posts qualify. Treat a high rate from a small audience as a reason to repeat the test.

### Compare caption openings

In **Results → Caption opening tests**, choose the source, format and goal. Autopilot assigns a question or a statement as the opening line of each new post. The comparison groups photos and Reels separately. **Assigned** counts drafts as well as published posts. **Measured** counts only posts whose opening matches the assignment and whose result was recorded 48–72 hours after posting. A changed opening, missing count or missing API reach cannot enter that comparison. In manual mode the studio uses the saved caption, so keep its opening when you paste it into Instagram.

For a standard personal account, select **Earn likes** in Autopilot, mark each draft as posted when you share it and open **Results → Manual results**. Select the post to see its exact measuring window. The last like count you enter inside that window is used. Connected accounts use the first eligible insights reading in the window. Likes and attributed photo follows are measured per 1,000 reached. For Reels, the follower goal uses shares per 1,000 reached as a signal of distribution.

Once both openings have four measured posts and their medians differ, Autopilot gives the higher-median opening a 75% chance on the next comparable post. With fewer samples or equal medians, it balances assignments. Topics, media and audiences also affect outcomes. Use similar subjects and repeat the comparison over time.

[Meta's metric availability by format](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/)

## Troubleshooting

- **Ollama unavailable** — Launch Ollama on the computer running the studio, pick a local chat model, and try again. Manual drafting and scheduling work independently.
- **Expired token or permission error** — Generate a new token for the same account with the required scopes and reconnect. Check any drafts with a publishing error, then reschedule them.
- **Blank insights** — New media can take up to 48 hours to report. Some media and metrics have limited coverage. Check the insights scope and sync again.
- **Port busy** — Open the existing studio at the local address. Avoid running two processes against the same data folder.
- **Graph API version** — The default is v27.0. Set the environment variable `IG_API_VERSION` before starting the studio if your app uses a different supported version.

## Run the offline checks

From the extracted GrowthStudio folder, run `python -m unittest discover -s tests -v` (or `python3` on Mac or Linux). The checks use temporary databases and simulated service responses. They do not require an Instagram token or an installed Ollama model.
