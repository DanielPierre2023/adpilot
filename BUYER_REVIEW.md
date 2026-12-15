# Would they buy it? Three buyers review AdPilot

*Written 15 December 2026 against the code on branch `claude/focused-gates-vht7ke`. Each
review is deliberately unkind: the point is the list of fixes at the end, not the verdict.*

The same product, seen by three people with very different money and skills:

1. a global agency network with about $1 billion in revenue,
2. an independent agency billing about €500,000 a year,
3. a person with no marketing or technical training who must publish at a professional
   level and cannot afford an agency.

What AdPilot offers today (plans from `adpilot/entitlements.py`): Free €0 with 10 credits
once, 3 publishes, 1 brand, no video and a watermark; Creator €29 with 150 credits and
video; Business €79 with 500 credits, 3 brands, 3 seats; Agency €199 with 1,400 credits,
10 brands, 5 seats; Agency Pro €449 with 3,500 credits, 30 brands, 15 seats; Enterprise on
request. A 15-second video block costs 30 (draft), 59 (standard), 130 (premium) or 200
(4K) credits; a standard picture 3.

---

## 1. The $1 billion agency network

**Verdict: would not buy a subscription. Might license the production engine.**

Why not, in their words:

- **Procurement, not a credit card.** They buy on an enterprise agreement with a security
  questionnaire, a data-processing agreement, SOC 2 or ISO 27001 evidence, SSO (SAML or
  OIDC), SCIM user provisioning and an audit log. AdPilot has two-factor sign-in, roles,
  seats, GDPR export and erasure, and a Convex backend key, but no SSO, no SCIM, no formal
  audit log and no third-party attestation. That alone ends the conversation with IT.
- **Their work is media buying and measurement, not only creative.** AdPilot publishes
  organic posts and schedules them; it does not buy paid media through the Meta, Google or
  TikTok ads APIs, does not manage budgets across accounts and does not report ROAS. They
  would need AdPilot to feed their own stack, which the REST API and MCP server allow, but
  only at the creative level.
- **Scale.** Thirty brands on the top plan is one client team's week. They would need
  hundreds of brands, hundreds of seats, client-level billing and a white-label that goes
  beyond the review page (their own domain for the whole studio, their own emails).
- **Governance.** They need approval chains with named approvers, versioned brand kits
  with legal sign-off, rights management for every picture and every face, and reports
  per client per month that an account director can forward. Client sign-off exists; the
  rest is partial.

What they would actually pay for: the engine behind the studio, through the API, under
their own brand, with usage-based pricing and a contract. That is an Enterprise deal, not
the pricing page.

**Fixes this implies** (decisions for Daniel, not done): SSO and SCIM; an audit log of who
changed what; a security page with the real controls listed; usage reports per client per
month as a PDF; media-buying as a roadmap item with a clear "not yet" today.

## 2. The €500,000 independent agency

**Verdict: would buy Agency (€199) or Agency Pro (€449) for creative production, and keep
their existing scheduling tool until AdPilot's publishing covers every network they sell.**

What convinces them:

- **The creative team in a box.** Brand kit, specialist council in every prompt, pictures
  with real typography, product lock, spots with brand fonts and captions, presenters,
  twins, cartoons and remixes: that replaces freelancers they pay per asset. At €449 for
  3,500 credits they get roughly 1,100 pictures or 59 standard 15-second spots a month.
- **Clients and sign-off.** A client record, review by email, reminders, a white-labelled
  review page, and a pipeline view: enough to run approvals without a second tool.
- **Multi-brand and seats.** Ten to thirty brands with five to fifteen seats fits a small
  agency exactly.

What stops them buying today, or makes them cancel after a month:

- **Consistency.** Their reputation is on every asset. One amateur spot (wrong fonts, a
  zoomed picture, an invisible title) and the account director stops trusting the tool.
  The fixes in 46dc69e and 47cc4af address the causes seen; the proof is the first live
  render after deploy, judged by an examiner, not by the engineer.
- **Explaining the tool to juniors.** Until this round, fields had labels and no
  explanation; a junior could not fill a brand kit well. Now every field has a "?" hint in
  five languages with an example and a link to the article. **Done.**
- **Templates and examples.** They want to open Presenter or Twin and see a finished
  script to copy, not an empty box. **Next** (avatar and presenter script templates).
- **Bulk work.** Exporting a whole campaign as a ZIP exists; bulk-importing a product
  catalogue and bulk-scheduling a month do not. Campaign OS and the production team
  cover the month from a brief, which is close to what they need.
- **Reporting to the client.** They want a one-page monthly report per brand (what ran,
  what it cost in credits, what performed). The review loop measures; a client-facing
  PDF does not exist yet.

**Fixes this implies:** the examiner render after deploy; templates everywhere (next);
client monthly report PDF (decision); bulk product import (decision).

## 3. The person with no training and no budget

**Verdict: would subscribe to Creator at €29 if the first campaign works in two clicks and
looks like something an agency made. Would leave in the first ten minutes if a field
confuses them or the first result looks amateur.**

What works for them:

- **Two clicks.** Paste the website, press Create. The site is read, the brand kit is
  written, the ads are produced. The hero flow is right.
- **Hints everywhere.** They do not know what "objective", "variants" or "aspect" mean.
  Every field now has a "?" next to it that says, in their language, what to put there,
  with an example, and what it changes. **Done** this round.
- **Credits in plain numbers.** The price of a picture or a spot is shown before the
  button is pressed.
- **Help in their language.** Five languages, articles with steps, deep links from hints.
- **Delete.** A wrong campaign or video can be removed from the dashboard. **Done.**

What loses them:

- **The free plan has no video.** Ten credits once, no video, a watermark. They cannot see
  the one thing that would make them pay. A single draft spot on the free plan (30
  credits' worth, watermarked) would show it. **Decision for Daniel** (billing).
- **Empty boxes.** "Script" and "Brief" fields with a placeholder are frightening to
  someone who has never written an ad. They need three example scripts per format, one
  click to insert, in their language. **Next.**
- **Quality they cannot judge.** They cannot tell a good spot from a bad one until the
  comments arrive. The critic round and the quality score must say in plain words "this
  is ready to publish" or "fix the title". The score exists; the sentence should be
  louder on the card. **Decision** (studio UI).
- **Connecting networks.** Facebook and Instagram connection is explained step by step
  with pictures; TikTok, LinkedIn, Google and X need the same walkthrough.

**Fixes this implies:** templates with one-click insert (next); one watermarked draft spot
on Free (decision); a plain-words readiness line on each creative (decision); connection
walkthroughs for every network (next).

---

## The common thread

All three say the same thing in different words: **the first output decides.** The engine
list is right (`MODEL_RESEARCH.md`), the specialist council is in every prompt, the gates
exist (brand kit, storyboard, fit, captions, critic). What they still want is proof on a
real render after deploy, examples in every form, and reporting they can forward. The
first two are engineering and are in this round or the next; the third is product scope.
