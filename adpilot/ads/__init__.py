"""Paid ads per tenant: ad-account connections, the confirmed launch flow, spend caps,
insights ingestion and the closed loop.

* ``accounts``  per-account ad-account connections (Meta via OAuth with ads_management,
                ads_read, business_management; pickers for ad account, Page and pixel;
                connection structure for TikTok, Google Ads and LinkedIn).
* ``safety``    spend caps per launch / per day / per month and per-launch confirmation.
* ``launch``    preview -> confirm -> create PAUSED campaigns with the account's own creds.
* ``insights``  ad-level insights ingestion job, creative reporting, fatigue detection.
* ``loop``      fresh variants from winners -> approval (Ask) or auto-swap (Autopilot).
"""
