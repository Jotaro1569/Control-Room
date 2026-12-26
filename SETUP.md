# Control Room: setup guide

Control Room runs on your PC and opens in your browser. It reads your YouTube and Instagram numbers straight from Google and Meta, shows where viewers leave, posts videos after you confirm them, and has Claude built in.

## Already have it? Update in two steps

1. Close the black Control Room window. Extract the new zip over your old Control Room folder, and choose **Replace the files** when Windows asks.
2. Double-click **Start Control Room**. Your channels, sign-ins, drafts and chats are still there, because they live outside that folder.

**Coming from 1.0?** Press **Refresh** once on each channel, so the app can read your page's name and bio.

**Want the version before back?** Close the app and extract the 1.2 zip over the same folder in the same way. All versions use the same data, so nothing is lost either way.

What's new is in [CHANGELOG.md](CHANGELOG.md).

## 1. Start it (2 minutes)

1. On the GitHub page, press **Code**, then **Download ZIP**. Right-click the zip, choose **Extract All**, and keep the folder somewhere permanent, like Documents. (Or `git clone` it.)
2. Double-click **Start Control Room**. Windows may ask whether to run it, because it's a script from the internet.
3. Your browser opens with sample channels. Click around. Nothing is connected yet and nothing can be posted.

A small black window stays open while the app runs. Close it to stop the app.

It needs Python 3.9 or newer. If it's missing, the window tells you where to get it. There is nothing else to install.

## 2. Turn on the Claude chat (1 minute)

The chat uses the Claude Code you already have, signed in to your own plan. It counts toward your plan's normal limits and never uses a paid API key.

1. Open a terminal and type `claude`. If it asks, sign in once.
2. In Control Room, open **Connections** and press **Check again**. It should say Ready.

## 3. Connect YouTube (about 10 minutes, once)

You make your own free Google sign-in, so no other company sits in between. Every click is in **[Connect YouTube](docs/connect-youtube.md)**.

In short: make a **Desktop app** sign-in on [Google's page for personal apps](https://console.cloud.google.com/auth/overview/personal), download the JSON file, enable the three YouTube services, then give the file to Control Room under **Connections** and sign in.

## 4. Connect Instagram (once)

You make a small free app on Meta's site, and it gives you a token to paste. Every click, with drawings and what to do when something looks different, is in **[Connect Instagram](docs/connect-instagram.md)**.

In short: make the account professional, add it to a business portfolio, make a Meta app, give it four permissions (`instagram_basic`, `instagram_manage_insights`, `instagram_manage_comments`, `instagram_content_publish`), generate a token, and paste it under **Connections**. Paste it only there: a token works like a password.

## 5. Use it on your phone (optional)

Open **Connections**, turn on phone access and scan the code. How it works, what a phone may do and what to check when it doesn't open is in **[Use Control Room on your phone](docs/use-on-your-phone.md)**.

Use it at home or on your own hotspot, not on hostel, college or café Wi-Fi, and never forward it to the internet.

All three guides open inside the app too, from Connections.

## What you'll see, and when

| | YouTube | Instagram |
|---|---|---|
| Views, likes, comment counts | Minutes | Up to 2 days for full numbers |
| Where viewers leave, second by second | Yes, 2 to 3 days after posting | Meta doesn't give this to apps |
| Lost in the first 3 seconds | Read from the graph | Yes, Meta's skip rate |
| Average watch time | Yes, 2 to 3 days | Yes |
| "Viewed or swiped away" | Google doesn't give this to apps. The video page has a button to Studio | Not applicable |
| Thumbnail impressions and clicks | Turn on in Connections, then a day or two | Not available |
| Comments, as text | Not read. Google only allows it together with permission to edit and delete | Newest 25 per post |

Numbers refresh every 30 minutes while the app is open.

## Writing a script

Open **Write a script**, or ask Claude for ideas.

1. **The first line:** try three hooks in different shapes. The app times each one and points out common mistakes, like a greeting or a line that takes too long to say.
2. **The script:** one line per idea. Each line is as wide as it takes to say, and an orange line marks when your average viewer leaves (or your usual curve shows behind it, on YouTube).
3. **Press play on the phone** to read it through at your pace. If your voiceover runs faster or slower, change **Words a minute**: words divided by seconds, times 60.
4. **The caption:** you see what shows before "more", and what's missing.
5. **After you post it,** pick the video it became. From then on Claude knows how that hook did.

**How this channel sounds** is worth filling in once. Claude reads it before it writes.

These checks catch mistakes. They can't tell which good hook will take off, so the app never shows a score or a forecast.

## Reading a posted video

- **The strips of light** are your audience. Each strip is a moment in the video, and its height is how many people are still there. Orange is where they left. Move across the strips to read any second, or click one to play the video from there.
- **Four questions, in order:** did the hook hold them, did the middle, did they pass it on, did they follow. Each is compared with your own usual. Instagram doesn't tell apps who followed from which Reel.
- **A hit** is 3 times your usual views or more, at the same age.
- **What your best videos do differently** compares your best and weakest. Under 8 videos, treat it as a hunch.
- **Does your page win followers?** Under 1 follower per 1,000 views, the app warns you to look at the page before the videos. That line is this app's own, not a platform rule.

These comparisons are the app's own arithmetic. YouTube's rules limit apps that work out their own figures from its data unless YouTube has approved them, so ask for that review before you offer this app to other people.

## Posting

1. Open **Post a video**, or ask Claude to write a draft.
2. Add the file, choose the channels and answer who can see it.
3. Press **Check it before posting**. You see exactly what goes out.
4. Press the post button. If anything changed after that check, the app refuses and shows it again.

- **YouTube:** Public, Unlisted or Private, and you can set a time to go public. YouTube holds it, so your PC can be off.
- **Instagram:** Reels only, sent right away, because Meta has no scheduling for apps.
- **Instagram upload:** the app sends the file straight to Meta. Meta's guide lists that for one of its sign-in types and doesn't say whether the new Unified login has it. If Meta refuses, nothing is posted, and the draft has a field for a public link to the same file.
- **If the connection drops at the last step,** the app says "Check it" and never sends twice by itself.

## Claude, and what it can reach

- **In the app:** Claude can read your numbers, and write scripts and drafts that stay in the app. It can't post, run programs, open your files or browse the web.
- **In Claude Code on this PC:** Connections has one command that gives any Claude Code chat the same numbers and drafts.

The numbers Claude reads go to Anthropic, like anything you type to Claude.

## Where your data lives

- Everything is in `%LOCALAPPDATA%\ControlRoom`, not in the app folder. A newer version of the app keeps your data.
- Sign-ins are encrypted by Windows for your user account. They never appear in the page, the chat or the log.
- The app answers only on this PC (127.0.0.1), and only in the browser window it opened. If you turn on phone access, it also answers the phones you paired, on your own network.
- **Disconnect** in Connections deletes a channel's sign-in and all its numbers.
- To remove everything, disconnect your channels, close the app and delete both folders.

## If something goes wrong

- **Too dark or too bright:** press the sun in the top bar and pick Bright, Soft or Dim.
- **You'd rather have no animation:** turn off **Animation effects** in Windows, under Settings, Accessibility, Visual effects. The app follows that setting.
- **"Claude just changed this script":** Claude saved while you were typing. You're looking at its version, and **Undo Claude's changes** brings yours back.
- **"Open it from the start file":** the app was restarted. Double-click Start Control Room again.
- **An API "isn't turned on":** open the YouTube guide, go to Part 2 and check the project name at the top of Google's page.
- **Google says access is blocked:** you signed in with a different Google account from the one that made the app.
- **The Instagram token ended:** generate a new one (Part 5 of the Instagram guide) and paste it in Connections.
- **The phone can't open it:** the phone guide has the three usual reasons.
- **Anything else:** the log is `%LOCALAPPDATA%\ControlRoom\control-room.log`. It has no passwords or tokens in it.

## Credits

The hook shapes, stock phrases and writing checks are adapted from [instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill) by Jake Schincariol, under the MIT License. The licence is in the `licenses` folder. Its scoring was left out on purpose: in its author's own test it couldn't tell a creator's hits from their misses.

The way the screens move (the easing curves, and never hiding anything if an animation can't run) follows the notes in MotionSites' Web Builder skill, also under the MIT License. None of its designs, prompts or media are used. The fonts are Mona Sans and Archivo, under the SIL Open Font License.
