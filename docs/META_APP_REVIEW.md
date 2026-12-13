# Meta App Review — AdPilot

What to submit so that any customer, not only people with a role on the app, can click
"Connect Facebook & Instagram" and publish. Until the review is approved the app is in
*development mode*: only app admins, developers and testers can connect their Pages.

App: **AdPilot** (App ID 2136899073678163) · Live app: https://adpilot.daniel-dobos.workers.dev

## 1. What to ask for

Submit the two use cases that are already on the app, with these permissions
(Advanced Access):

| Permission | Why AdPilot needs it (paste into the review form) |
| --- | --- |
| `pages_show_list` | To list the Facebook Pages the person manages so they can pick which Page AdPilot may post to. Shown once, in the "Publishing connections" panel. |
| `pages_read_engagement` | To read the connected Page's name, picture and the Instagram professional account linked to it, and because Meta requires it next to `pages_manage_posts` for publishing as the Page. AdPilot reads no comments, reactions or follower data. |
| `pages_manage_posts` | To publish and schedule the photo, video and text posts the person approves in AdPilot to their own Page, and to delete a post they withdraw. Nothing is posted without the person pressing Publish or scheduling it in the Calendar. |
| `instagram_basic` | To show the Instagram professional account linked to the chosen Page (username and id) so the person can pick it as a destination. |
| `instagram_content_publish` | To publish the images, carousels and Reels the person approves in AdPilot to that Instagram account. |
| `business_management` | To read the Pages and Instagram accounts that are owned through a Business Portfolio rather than directly by the person, so agencies managing client Pages can connect them. |

Not in this submission: `ads_management`, `ads_read` (the Ads & analytics connection).
Submit those in a second review once publishing is approved; each extra permission is a
separate reason for a reject.

Prerequisites Meta checks before it even looks at the video:

* **Business verification** of "ADD Individual Solutions" in Meta Business Suite →
  Settings → Business info → "Start verification" (company registration document,
  address, phone or domain). Advanced Access to the `pages_*` and `instagram_*`
  permissions is only granted to a verified business.
* App settings → Basic complete (icon, privacy `/privacy`, terms `/terms`, data
  deletion `/meta/data-deletion`, App domains, Website platform). Done.
* Facebook Login settings: both redirect URIs, Deauthorize `/meta/deauthorize`. Done.
* Data Use Checkup answered (Section 5).

## 2. The reviewer's login

Meta's reviewer uses their **own** Facebook test account and Page. They need a login to
AdPilot itself.

1. Sign up at https://adpilot.daniel-dobos.workers.dev/app with a mailbox you control
   (for example a `meta-review@` address on your domain). Confirm the email.
2. Make sure that account has one brand (add any brand by URL) and credits on the
   Starter plan, so Create works without a card.
3. Settings → Team is not needed; the reviewer is the owner of that account.
4. Put the email and password in App settings → Basic → "Provide testing instructions"
   (Section 4 has the text). Change the password after approval.

Never give the reviewer your own login or the house workspace.

## 3. Screencast script

One video per use case is accepted, but a single video that shows everything is simpler.
Record at 1920×1080, no music, mouse visible, slow enough to read. Meta rejects videos
that skip a step, so follow the order exactly.

| # | On screen | Say or show |
| --- | --- | --- |
| 1 | Browser on https://adpilot.daniel-dobos.workers.dev/app, sign-in page | Sign in with the reviewer account. The URL bar stays visible for the whole video. |
| 2 | Studio → Settings → "Publishing connections" | Point at the empty state "No accounts connected yet", then click **Connect Facebook & Instagram**. |
| 3 | Facebook's login dialog | Log in with the Facebook test account. The permissions page lists Pages, Instagram and business permissions: leave all on, click Continue. Show the Page picker, tick one Page and its Instagram account, click Done. |
| 4 | Back in AdPilot, the connections panel | The Page and the Instagram account appear with green status. This demonstrates `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `business_management`. |
| 5 | Studio → Create | Pick the brand, click Generate. Wait for the creatives. |
| 6 | A creative card → Publish | The publish sheet opens: tick the Facebook Page, click **Check** (preview shows the caption and the link line), click **Publish now**. The result row shows "Posted" with a "View post" link. |
| 7 | Click "View post" | The post is open on facebook.com on the test Page, with the image and caption. This demonstrates `pages_manage_posts`. |
| 8 | Back in AdPilot, same creative → Publish | Tick the Instagram account this time, Check, Publish now. Open "View post": the post on instagram.com. This demonstrates `instagram_content_publish`. |
| 9 | Studio → Calendar | Show the two posts in the calendar with their "View post" links, and the Reschedule / Delete actions on one of them (`pages_manage_posts` also covers deleting a post the person withdraws). |
| 10 | Settings → Publishing connections → Disconnect | Click Disconnect on the Page, confirm. The panel is empty again, so the reviewer sees the person can revoke access inside the app. |

Length: 3 to 5 minutes. Upload the file in the review form of each use case
(Meta accepts MP4 up to 1 GB).

## 4. Testing instructions (paste into "Provide testing instructions")

```
AdPilot is an advertising studio: a business adds its website, AdPilot generates ad
creatives, and the business publishes them to its own Facebook Page and Instagram
professional account.

Test login (web app): https://adpilot.daniel-dobos.workers.dev/app
Email: <reviewer email>      Password: <reviewer password>

1. Sign in with the login above.
2. Click Settings in the left rail, scroll to "Publishing connections", click
   "Connect Facebook & Instagram".
3. Log in with your Facebook test account, keep all permissions, select a Page that
   has an Instagram professional account linked, click Done.
   -> pages_show_list, pages_read_engagement, instagram_basic, business_management
   are used here to list and store the Page and the Instagram account.
4. Click Create in the left rail, choose the brand "Demo brand", click Generate.
5. On any creative click Publish, tick the Facebook Page, click Check, then Publish now.
   Click "View post" to see it on Facebook.  -> pages_manage_posts
6. Repeat step 5 and tick the Instagram account.  -> instagram_content_publish
7. Click Calendar: both posts are listed with their links; a post can be deleted there.
8. Settings -> Publishing connections -> Disconnect removes the stored token.

No Facebook data is used for anything but the actions above. Page tokens are stored
encrypted; deauthorize and data deletion callbacks are implemented
(/meta/deauthorize, /meta/data-deletion).
```

Replace "Demo brand" with the brand name you added to the reviewer account.

## 5. Data Use Checkup and privacy answers

| Question in the dashboard | Answer |
| --- | --- |
| Does the app sell or share data with third parties? | No. |
| Where is data stored? | Cloudflare (EU region) and Convex, encrypted at rest; Page tokens encrypted with a key held only by the backend. |
| How long? | Until the person disconnects the account, deletes their AdPilot account, or Meta sends a deauthorize/data-deletion request. |
| Data deletion request callback | `https://adpilot.daniel-dobos.workers.dev/meta/data-deletion`, status page `/meta/data-deletion/status?code=…`. |
| Deauthorize callback | `https://adpilot.daniel-dobos.workers.dev/meta/deauthorize`. |
| Privacy policy / terms | `https://adpilot.daniel-dobos.workers.dev/privacy` and `/terms`. |
| Platform | Website only. No SDK, no native app. |

## 6. Where to click in the Meta dashboard

1. App Dashboard → **Use cases** → "Manage everything on your Page" → **Customize** →
   each permission → **Request advanced access**. Repeat for "Manage messaging &
   content on Instagram" (only `instagram_basic` and `instagram_content_publish`).
2. App Dashboard → **App Review → Requests**: the permissions appear as a draft
   submission. For each one fill the "How will your app use this permission" box with
   the text from Section 1 and upload the screencast.
3. Complete **Verification** (business) when the form asks for it, add the testing
   instructions, tick the policy confirmations, **Submit for review**.
4. Reviews take 2 to 10 working days. Replies arrive in the Alerts inbox of the app
   dashboard and by email.
5. After approval: App settings → Basic → switch **App mode** from Development to
   **Live**. Only then can customers connect.

## 7. Usual reasons for a reject, and the fix

* "We could not log in": the testing-instructions password changed or the account
  needs email confirmation. Keep the reviewer account untouched until the decision.
* "The video does not show the permission in use": every permission in the table
  needs a visible moment in the video (Section 3 maps them).
* "Business verification incomplete": start it before submitting; it runs in parallel.
* "Privacy policy URL unreachable": `/privacy` must open without login. It does.
* "App icon / category missing": Basic settings must be complete before the review
  starts.
