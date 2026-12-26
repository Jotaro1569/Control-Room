# Changelog

Every version of Control Room, newest first. Saved data carries over between all of them, in both directions.

## 1.3.0 (December 26, 2026)

### Added
- **Phone access.** Open the app on a phone over your own Wi-Fi. It's off until you turn it on, each phone is paired once with a code from the PC, and a phone can be removed at any time. Posting and connecting accounts stay on the PC.
- **A phone layout.** Pages sit in a bar at the bottom, Claude opens full screen above the keyboard, and every button is big enough to tap.
- **Click-by-click guides** for Instagram, YouTube and phone access, with drawings and a section on what can go wrong. They're in `docs/` and open inside the app too, without internet.
- **Room light.** A switch in the top bar: Bright, Soft or Dim. Soft is the default.

### Changed
- The background is lighter, with soft light that falls from the top, and small grey text is easier to read.
- Connections shows the short version of each setup and links to the full guide.

### Fixed
- The page could be scrolled sideways into empty space. The closed Claude panel still took up its width outside the page.
- One very long word or hashtag in a title could make a page wider than the screen.
- After losing contact, the page now says so in one line and reconnects by itself.

### Security
- Phones use a separate https door that listens on one private address and answers only private addresses. Unpaired devices get a pairing page and nothing else.
- A phone may use only the routes on a fixed list. Any new route is closed to phones until it's added there.

## 1.2.0 (December 26, 2026)

### Changed
- A new look on every screen. The retention curve is drawn as an audience in strips of light, with one orange for viewers leaving.
- Motion that eases in and out, with a still version when the system asks for less movement.

## 1.1.0 (December 26, 2026)

### Added
- **Write a script:** three hooks, a script timed line by line, a phone preview and a caption check.
- Posted videos are judged in four questions against the channel's own usual.
- A comparison of the best videos with the weakest, and a check of the channel page.

## 1.0.0 (December 26, 2026)

- First version: YouTube and Instagram numbers in one place, where viewers leave, posting after a confirmed preview, and Claude built in.
