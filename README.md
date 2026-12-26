# Control Room

A dashboard for YouTube Shorts and Instagram Reels that runs on your own PC. It shows the second viewers leave a video, helps you write the next one, lets you ask Claude about both, and posts only after you confirm the exact preview.

It's plain Python and JavaScript with nothing to install: no pip packages, no build step, no server in the cloud.

![The channel page, showing where viewers leave on a typical video](docs/screenshots/channel.png)

*Every screenshot here shows the app's built-in sample data. The channels and numbers are invented.*

## What it does

- **Finds where viewers leave.** For YouTube it draws the audience as strips of light that fall as people leave, second by second, marks the biggest drops in orange and compares the video with that channel's usual. For Instagram it uses skip rate and average watch time.
- **Puts both platforms in one place.** Views, watch time, followers, traffic sources and comments come straight from Google's and Meta's official APIs.
- **Judges a video in four questions.** Did the hook hold them, did the middle, did they pass it on, did they follow. Each is compared with that channel's own usual, never with raw views.
- **Helps you write the next one.** Three hooks in different shapes, a script timed line by line, a phone preview that reads it through at your pace, and a caption check. A line marks when your average viewer usually leaves.
- **Has Claude built in.** The chat runs the Claude Code on your PC, signed in to your own plan. It starts from what worked on your channel, and writes hooks, scripts and captions. It has no tool that posts.
- **Posts to YouTube and Instagram.** You see exactly what goes out, then press the button.
- **Works before you connect anything.** It opens with sample channels, so you can click around first.

![The best videos against the weakest, with their covers and results](docs/screenshots/best-videos.png)

![Writing a script: three hooks, and a phone preview that reads it through](docs/screenshots/write-a-script.png)

| Where viewers leave | The check before posting |
|---|---|
| ![A retention graph made of vertical strips, with the biggest drops in orange](docs/screenshots/where-viewers-leave.png) | ![The preview that has to be confirmed before anything is posted](docs/screenshots/check-before-posting.png) |

## Start it

You need Python 3.9 or newer.

1. Press **Code**, then **Download ZIP**, and extract it. Or clone the repo.
2. On Windows, double-click **Start Control Room.bat**. On macOS or Linux, run `./start.sh`.
3. Your browser opens with the sample channels.

To see your own channels, follow [SETUP.md](SETUP.md). YouTube needs a free Google sign-in of your own (about 10 minutes, once), Instagram needs a token from your own Meta app, and the chat needs [Claude Code](https://code.claude.com/docs/en/setup).

## How sign-ins are kept safe

- **Outside this folder.** Tokens, databases and logs go in `%LOCALAPPDATA%\ControlRoom` on Windows, so the code folder never holds a login.
- **Encrypted on Windows.** Each sign-in is sealed with DPAPI for your Windows account. On macOS and Linux the files are only locked to your user, not encrypted, and the app says so.
- **Only this PC.** The server listens on `127.0.0.1`. It checks the Host and Origin of requests, and needs a session cookie that only the browser window it opened has.
- **A short list of hosts.** Requests go only to Google's and Meta's API and image hosts. Tokens travel in headers, and the log hides anything shaped like one.
- **Google sign-in** uses the system browser with PKCE, so your password never passes through the app.
- **Posting is tied to the preview.** The preview carries a fingerprint of the video's bytes, the words and the settings. If any of them changes, the app refuses to post.

DPAPI can't stop a program that already runs as you, and the numbers Claude reads go to Anthropic, like anything you type to Claude.

## What it can't do

- Instagram doesn't give apps a second-by-second curve, so Reels show skip rate and average watch time only.
- YouTube's watch data arrives 2 to 3 days after posting, and Instagram's full numbers can take 2 days.
- YouTube doesn't give apps "viewed or swiped away". The video page links to Studio for that.
- The writing checks catch common mistakes. They can't tell which good hook will take off, so there is no score and no forecast.
- Instagram doesn't tell apps which Reel a follower came from.
- Instagram posts go out right away, because Meta has no scheduling for apps.
- Meta may refuse a video sent straight from the PC. The app then asks for a public link to the same file.

## What has been tested

- **Automated:** 65 tests pass on Linux. They use no network: Google, Meta and Claude Code are played by stand-ins.
- **For real:** it runs on a Windows PC, with a real YouTube channel and a real Instagram account connected (version 1.0).
- **In a browser:** every screen at desktop and phone size, by keyboard, with contrast measured and with reduced motion on (version 1.2, in Chromium).
- **Not confirmed yet:** version 1.2 on Windows, a live Claude answer, and a real post to either platform.

```
python3 tests/run_tests.py
```

The chat tests use a stand-in script that needs macOS or Linux.

## How it's built

```
controlroom/      the app: local server, YouTube, Instagram, posting, chat
  net.py          the only file that reaches the internet
  secretstore.py  encrypted sign-ins
  insights.py     finds the drops and compares videos
  posts.py        drafts, the preview fingerprint and posting
  craft.py        hook shapes, script timing and caption checks
  scripts.py      the scripts you write
  mcp_server.py   the thirteen tools Claude gets
web/              the page: plain JavaScript and CSS
  js/charts.js    the strips of light and the other charts
  js/motion.js    how everything moves, with a still version for reduced motion
tests/            the automated tests
```

The hook shapes, stock phrases and writing checks are adapted from [instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill) by Jake Schincariol, under the [MIT License](licenses/instagram-agent-skill-MIT.txt).

The easing curves and the rule that nothing stays hidden if an animation can't run follow the notes in MotionSites' Web Builder skill, under the [MIT License](licenses/MotionSites-MIT.txt). None of its designs, prompts or media are used.

The fonts are [Mona Sans](licenses/MonaSans-OFL.txt) and [Archivo](licenses/Archivo-OFL.txt), under the SIL Open Font License. Control Room uses YouTube API Services and isn't made or endorsed by YouTube, Instagram, Meta or Anthropic.
