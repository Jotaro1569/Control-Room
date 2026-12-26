# Connect YouTube, click by click

You make your own free sign-in on Google's site, so your numbers go from YouTube straight to your PC with no other company in between. It takes about 10 minutes, once.

Checked against Google's help pages on December 26, 2026. If a button has a new name, look for the closest one.

## Part 1: Make the sign-in

1. Open [Google's page for personal apps](https://console.cloud.google.com/auth/overview/personal) with **the Google account that owns your channel**. Check the picture at the top right first.
2. Under **Personal mode project**, choose **Create a new project**. Any name works.
3. For the application type, choose **Desktop app**.
4. Read Google's terms. Tick the box if you agree, then press **Continue**.

   *You should see* a box called **OAuth client created**.
5. Press **Download JSON** before you close that box. Google shows the full secret only this once.

   *You should see* a file in Downloads whose name starts with `client_secret`.

## Part 2: Turn on YouTube for it

Your project can't read YouTube until you switch on three things. On each page, check that the project name at the top is the one you just made, then press **Enable**.

1. [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com): your videos, titles and counts, and posting.
2. [YouTube Analytics API](https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com): where viewers leave.
3. [YouTube Reporting API](https://console.cloud.google.com/apis/library/youtubereporting.googleapis.com): how often your thumbnail was shown and clicked.

   *You should see* **Manage** where **Enable** was on all three.

## Part 3: Sign in from Control Room

1. In Control Room, open **Connections** and press **Choose the JSON file**. Pick the file from Downloads.
2. Delete that file from Downloads. Control Room keeps its own encrypted copy. Never put that file in the app's folder or on GitHub.
3. Leave **Also let me post from here** ticked if you want to post. Untick it to connect for reading only.
4. Press **Sign in with Google** and choose your account, then your channel.
5. Leave every box ticked on Google's page and press **Continue**.

   *You should see* a page that says your channel is connected. Go back to Control Room, and the first numbers arrive in a few minutes. The graph of where viewers leave comes 2 to 3 days after a video goes up.

For a second channel on the same Google account, press **Sign in with Google** again and choose the other one.

## If you see this

- **Google says access is blocked:** you signed in with a different Google account from the one that made the sign-in. A personal one only works for its owner.
- **Your channels are on two Google accounts:** do Part 1 and Part 2 once for each. Connect the first channel, press **Replace the file**, then connect the second.
- **"Isn't turned on":** one of the three in Part 2 is missing, or was switched on in another project. Check the project name at the top.
- **You have to sign in again every 7 days:** the sign-in was made on Google's normal page as "External" and is still in testing. Make a new one on the personal page.
- **No page opens after signing in:** Control Room was closed. Start it and press **Sign in with Google** again.
- **To cut it off yourself:** press **Disconnect** in Connections, or remove it at [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
