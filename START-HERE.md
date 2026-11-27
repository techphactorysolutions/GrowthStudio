# Growth Studio for Instagram

Use Growth Studio for your personal Instagram or an account about any subject. The desktop app opens in personal mode. Pick a focus and audience, draft original posts, share them in Instagram and track results. Connecting a professional account enables the scheduled publisher and automatic insights. The queue and account history survive restarts.

## First run

1. Install Python 3.10 or newer if needed. On Windows, extract the entire ZIP, then double-click **Start-Windows.cmd**. On Mac or Linux, open a terminal in the extracted GrowthStudio folder and run `python3 studio.py`. There are no Python packages to install.
2. The dashboard opens at **http://127.0.0.1:8765** on that computer. On a phone you can use your existing remote desktop connection to that computer. The bot itself runs on the computer.
3. In **Studio**, start with **Personal / everyday life** or click **Change focus**. In **Setup → Account profile**, enter any subject, the people you want to reach and how you speak. Click **Save preferences**. The studio adapts its starter ideas and AI writing brief to that account.
4. Click an experiment and replace the prompt with what your own media shows. Write or generate a caption and click **Save draft**.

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

Supply a **direct, publicly accessible HTTPS file URL** for your own JPEG photo or MP4/MOV Reel. For a Reel, a vertical 9:16 MP4 using H.264 video and AAC audio is a practical starting point. Use a URL from your website or media host. Open it in a private browser window and check that it serves the actual file without a sign-in or preview page. A signed URL must still work when the post is due. The bot gives this URL to Meta to fetch the file. You provide the footage or photo.

Select a date and time in your browser’s displayed timezone. **Schedule post** saves the draft and arms that individual post for publication. Keep the computer awake, online, and the Python process running. The browser tab can close. To withdraw a scheduled post before publication begins, select **Return to drafts**. A post more than 15 minutes overdue returns to drafts for rescheduling. Allow a few minutes for Meta to process media.

If an interruption leaves the outcome unclear, the queue shows **Verify**. Click **Check publication status**. The bot retains the original container and checks it without repeating the publish request. If Meta cannot confirm it yet, check your profile and wait before scheduling another copy.

[Meta’s publishing guide and media requirements](https://developers.facebook.com/docs/instagram-platform/content-publishing/)

## Learn what earns followers and likes

**Results** imports up to 12 recent media items per sync, keeps feed posts and Reels, and displays up to 50 tracked posts. The bot syncs at connection and roughly every 12 hours while it runs. **Sync insights** refreshes on demand. The account total and net change use real follower counts from your first recorded baseline. That change includes both follows and unfollows across the entire account.

The table lets you compare likes, shares, saves and available follows per 1,000 accounts reached within each format. Missing figures appear as a dash. The writer uses same-format examples at least 48 hours old. For a follower goal it uses attributed follows on feed posts and shares on Reels as an indication of distribution. For a likes goal it uses likes per reach. When choosing examples for the AI, the studio smooths each post’s rate toward your own average for that format, using the median reach of your comparable posts as the weight. This reduces the influence of tiny samples. The results table reports raw counts and rates. The recommendations show how many posts qualify. Treat a high rate from a small audience as a reason to repeat the test.

For a first experiment, make two posts in the same lane for the same audience. Keep the format and subject similar. Open one with the result and the other with the question it answers. Compare after roughly the same time in market and check both the raw counts and rates. Repeat the stronger approach on a new example before turning it into a series.

[Meta's metric availability by format](https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights/)

## Troubleshooting

- **Ollama unavailable** — Launch Ollama on the computer running the studio, pick a local chat model, and try again. Manual drafting and scheduling work independently.
- **Expired token or permission error** — Generate a new token for the same account with the required scopes and reconnect. Check any drafts with a publishing error, then reschedule them.
- **Blank insights** — New media can take up to 48 hours to report. Some media and metrics have limited coverage. Check the insights scope and sync again.
- **Port busy** — Open the existing studio at the local address. Avoid running two processes against the same data folder.
- **Graph API version** — The default is v27.0. Set the environment variable `IG_API_VERSION` before starting the studio if your app uses a different supported version.
