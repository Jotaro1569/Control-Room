# Use Control Room on your phone

Your phone can open Control Room while your PC runs it, as long as both are on the same Wi-Fi. It's off until you turn it on.

![Your PC and your phone on the same Wi-Fi: the PC shows a square code, and the phone scans it once](pictures/phone-pairing.svg)

## Turn it on and pair your phone

1. On your PC, open **Connections** and find **Your phone**. Press **Turn on phone access**.
2. The first time, Windows may ask whether to let Python use your network. Allow it on **private networks** only, and leave public networks unticked.
3. Press **Pair a phone**. A square code and six numbers appear, and they work for 3 minutes.
4. On your phone, join the same Wi-Fi, point the camera at the square code and open the link.
5. Your phone warns that the connection isn't private. That's expected here, and the next part says why. On Android, tap **Advanced**, then **Proceed**. On an iPhone, tap **Show Details**, then **visit this website**.

   *You should see* Control Room on your phone. If it asks for the six numbers, type them from your PC.
6. Add the page to your home screen or bookmark it. The phone stays paired until you remove it or don't use it for 90 days.

## Why your phone warns you

The line between your phone and your PC is encrypted, so other people on the Wi-Fi can't read it. Your PC made its own certificate for that, and no company vouches for it, so the phone can't confirm whose it is.

That leaves one gap: someone who controls the Wi-Fi could pretend to be your PC at the moment you accept the warning. So accept it only for the address your PC shows you, and only on Wi-Fi you trust.

- **Hostel, college or café Wi-Fi:** don't use it there. Turn on your phone's own hotspot and connect the PC to that instead. It also gets round networks that keep devices apart.
- **Never open it to the internet.** Don't forward its port on your router. The app refuses any address that isn't on a private network, and it's built to stay there.

## What the phone can do

- **On the phone:** all your numbers and graphs, writing scripts, editing drafts, and the Claude chat.
- **Only on the PC:** posting a video, adding a video file, connecting or disconnecting accounts, and pairing other phones. A lost phone can't post anything or reach your sign-ins.

## Remove a phone

On your PC, open **Connections**, find the phone under **Your phone** and press **Remove**. It stops working right away. Do that if you lose it or lend it.

## If you see this

- **The page never loads on the phone:** three things can cause it.
  1. The phone is on mobile data or another Wi-Fi. Check that both show the same network name.
  2. Windows is blocking it. Open **Windows Security**, **Firewall & network protection**, **Allow an app through firewall**, press **Change settings**, and tick **Private** beside Python. Then check that Windows treats your Wi-Fi as private: **Settings**, **Network & internet**, **Wi-Fi**, your network's properties, **Private network**. Only do this for Wi-Fi at home or your own hotspot.
  3. The Wi-Fi keeps devices apart, which is common in hostels, colleges and guest networks. Use your phone's hotspot.
- **"Can't reach your PC":** the PC is asleep, off, or on another Wi-Fi. Wake it, and the phone reconnects by itself. To stop it sleeping, open **Settings**, **System**, **Power** on the PC.
- **It worked yesterday and doesn't today:** your router gave the PC a new address. Connections shows the new one. Press **Pair a phone** and scan again.
- **"Phone access is paused":** the PC is on a different network from the one where you turned it on, so the app closed the door by itself. It opens again when you're back.
- **"Too many wrong tries":** five wrong codes cancel a code, whoever typed them. Press **Pair a phone** for a new one.
- **The app says this PC has no private address:** some college networks hand out public addresses. Phone access stays off there. Use a hotspot.

Allowing Python in the Windows firewall lets any Python program on your PC take connections from private networks, not only this one. If you stop using phone access, you can untick it again on the same page.
