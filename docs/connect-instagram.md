# Connect Instagram, click by click

You make a small app of your own on Meta's developer site. It gives you a **token**: one long password that lets Control Room read your numbers and post the Reels you approve. It's free, and it needs no company, no website and no review by Meta, because the app only ever touches your own account.

Do it once, on a computer. Checked against Meta's own pages and a real setup on December 26, 2026. Meta renames its buttons often, so if a name here is gone, look for the closest one.

![The path: your Instagram account goes into a business portfolio, the portfolio owns a Meta app, the app gives you a token, and you paste the token into Control Room](pictures/instagram-path.svg)

**Keep two things to yourself:** the token and the app secret. Paste the token only into Control Room, and keep both out of chats and screenshots.

## Before you start

- **A Facebook account.** Meta only lets you register as a developer with one. An account you've had for a while works best, because Meta limits brand new ones.
- **Your Instagram username and password,** and your phone for the codes Meta sends.

## Part 1: Make your Instagram account professional

Skip this if your profile already shows a professional dashboard.

1. In the Instagram app, open your profile and tap the three lines at the top.
2. Tap **Account type and tools**.
3. Tap **Switch to professional account**.
4. Pick a category, then **Creator** or **Business**. Both work here.

   *You should see* a line called **Professional dashboard** on your profile. Professional accounts are always public.

## Part 2: Put it in a business portfolio

A portfolio is Meta's name for the folder that owns your accounts. You don't need a real business.

1. On your computer, open [business.facebook.com](https://business.facebook.com) and log in with Facebook.
2. If you don't have a portfolio yet, choose **Create a business portfolio**. Any name works, plus your own name and email. Skip every offer to verify it or add people.
3. Open **Settings** in the left menu, then **Accounts**, then **Instagram accounts**.
4. Press **+ Add**. Read the terms it shows and tick them if you agree, then press **Add Instagram account**.
5. Log in to Instagram in the window that opens and press **Confirm**.

   *You should see* your Instagram account in the list.

## Part 3: Make your Meta app

1. Open [developers.facebook.com/apps](https://developers.facebook.com/apps).
2. If there's a **Get Started** button at the top right, press it and finish signing up. Meta sends a code to your phone and one to your email, and its terms are yours to read and accept.

   *You should see* **My Apps** where **Get Started** was.
3. Press **Create app**.
4. **App details:** type a name and an email you check, then **Next**. Leave out words like Insta, IG and Facebook, because Meta refuses them.
5. **Use cases:** tick **Manage messaging & content on Instagram**, then **Next**. If you can't find it, choose **Content management** in the filter.
6. **Business:** pick the portfolio from Part 2, then **Next**. Part 4 needs it.
7. **Requirements:** nothing to fill in. Press **Next**.
8. **Overview:** check it and press **Go to dashboard**. Some accounts see **Create app** here instead.

   *You should see* your new app's dashboard.

## Part 4: Choose what the app may do

This is where most people get stuck: Meta's ready-made list leaves out the permission for your numbers and adds two for ads.

1. In your app's left menu, open **Use cases**. Beside the Instagram one, press **Customize**.
2. Open **Permissions and features**. Press Ctrl+F, search for `manage_insights`, and press **Add** beside `instagram_manage_insights`. If there's also one with "business" in its name, that's the wrong one.

   *You should see* **Ready for testing** beside it.
3. On the left, open **API setup with Unified login**.

   ![The setup page: API setup with Unified login is open on the left, and on the right are the two boxes you need, Configure your app and Generate access tokens](pictures/instagram-setup-page.svg)
4. Under **Configure your app**, press **Create new configuration**.
5. In the preview, press **Edit permissions**. Tick exactly these four:
   - `instagram_basic`
   - `instagram_manage_insights`
   - `instagram_manage_comments`
   - `instagram_content_publish`
6. Untick `ads_management`, `ads_read` and **Ad accounts**. Untick `instagram_manage_messages` too if it lets you. Control Room uses none of them.

   ![What a good configuration looks like: a system-user access token, Instagram accounts only, and the four permissions](pictures/instagram-configuration.svg)
7. Check the two lines about the token. The type should be **System-user access token**. The expiration is your choice: with **never** you do this once, and with a time limit you make a new token when it ends.
8. Press **Use this configuration**.

   *You should see* your configuration chosen under **Configure your app**. You can leave the redirect URL and the webhooks alone. They're for apps that other people sign in to.

## Part 5: Get the token

1. On the same page, under **Generate access tokens**, open the **Roles** link and press **Add people**.
2. Meta asks for a role. Pick **Instagram Tester**, the last one. Type your Instagram username, choose it and press **Add**.

   ![The list of roles, with Instagram Tester at the bottom picked](pictures/instagram-role.svg)
3. Now accept your own invite. On [instagram.com](https://www.instagram.com), logged in to that account, open **Settings**, **Website permissions**, **Apps and websites**, **Tester invites**, and press **Accept**.
4. Go back to **API setup with Unified login**, refresh the page, and press **Add account**. Log in to Instagram if it asks.

   *You should see* your account in the table, with **Generate token** beside it.
5. Press **Generate token**. When it asks for a business, pick your portfolio. When it asks for accounts, tick only the one you want.
6. Stop at the last screen and read the list. It must have a line about **insights**. If it doesn't, press **Back** and go to "The last screen doesn't mention insights" below.

   ![The last screen, with the line about insights marked](pictures/instagram-review.svg)
7. Untick **Allow access to messages** if it's there, then press **Save**.
8. Copy the whole token right away. Meta shows it once.

## Part 6: Paste it into Control Room

1. In Control Room, open **Connections**.
2. Under Instagram, paste the token and press **Connect**.

   *You should see* your account under **Connected**. The first numbers take a few minutes. Reach and watch time for new posts can take Instagram up to two days.

## When the token runs out

- **You chose never:** nothing to do. It keeps working until you remove it.
- **You chose a time limit:** repeat Part 5 from step 5 and paste the new token. Your numbers and history stay.
- **Yours came from the older "Instagram login":** it lasts 60 days. Control Room renews it when you open the app before then, and Connections shows the date.
- **To cut it off yourself:** press **Disconnect** in Connections. Then, on instagram.com, remove the app under **Settings**, **Website permissions**, **Apps and websites**.

## If you see this

- **"Your account is too new", or Meta won't let you make a portfolio or register:** that's a limit on new Facebook accounts, not a mistake of yours. Try again in an hour, then the next day. Don't make more accounts, because Meta can lock those.
- **Meta refuses the app's name:** take out anything close to Instagram, Insta, IG, Facebook or Meta.
- **There's no Unified login, only "API setup with Instagram login":** your app is the older kind, and Control Room works with it too. Press **Add account**, log in, then **Generate token**. The four permissions start with `instagram_business_` there.
- **The Unified login page is missing completely:** the app isn't in a portfolio yet. In your app, open **App settings**, then **Basic**, and connect your portfolio there.
- **There's no Edit permissions, or the ads ones won't go away:** make the configuration by hand. In the left menu open **Facebook Login for Business**, then **Configurations**, then **+ Create configuration**, and don't start from a template. Choose **System-user access token**, then **Instagram accounts** only, then the four permissions, and press **Create**. Back on the setup page, choose it under **Configure your app**.
- **"Enter business information for new assets", asking for a website and an ad currency:** close the window. The configuration still asks for an ad account. Fix step 6 of Part 4, then generate the token again.
- **The last screen doesn't mention insights:** adding the permission to the app isn't enough, because a token follows the list its configuration was saved with. Make a new configuration with all four, choose it, and generate the token again.
- **The last screen still lists ads after you removed them:** Meta says that screen covers your current and earlier connections. If the insights line is there, you can go on. Control Room never touches ads.
- **Add account gives an error:** the tester invite is still waiting. Do step 3 of Part 5.
- **Control Room says Meta didn't accept the token:** part of it is missing. Generate it again and copy all of it, with no spaces at the ends.
- **Control Room says no Instagram account was shared:** in step 5 of Part 5, tick your account before you go on.
- **Your posts show up, but reach, watch time and skip rate stay empty:** the token was made without `instagram_manage_insights`. Fix the configuration and paste a new token.

Still stuck? Meta's own page is [Get started with Unified login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started).
