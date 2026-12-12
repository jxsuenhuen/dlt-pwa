---
name: suzhou-job-radar
description: Maintain the Suzhou Job Radar PWA, its job ingestion pipeline, deduplication, validation, and iPhone Web Push delivery.
---

# Suzhou Job Radar Skill

When maintaining this project:
- Keep all files inside `job-radar/`; do not modify the lottery PWA or license system.
- Target Suzhou citywide, prioritize Suzhou Industrial Park, German and other foreign-invested manufacturers.
- Prioritize Order Management, Order Processing, Order Fulfillment, Order Coordinator, Customer Service, Inside Sales, and Sales Support.
- Prefer roles involving order entry, end-to-end order tracking, delivery coordination, and cross-functional communication.
- Treat salary CNY 8–12K+ and daily written English as ranking preferences, not strict exclusions.
- Preserve source URL, official application URL, publication/update date, location, salary, duties, requirements, and last-checked timestamp.
- Deduplicate using normalized company + title + location + canonical URL. Re-list an existing role only for a material update.
- Never invent a publication date, salary, HR email, or active status. Mark unknown as unverified.
- Exclude closed roles from the active list; retain them in history if needed.
- Do not scrape behind login, bypass anti-bot controls, or violate source terms. Prefer official career pages and permitted feeds/APIs.
- Send a push only for a newly verified matching role or a material update; include a deep link to the job detail.
- Store VAPID private keys and service-role credentials only in server-side secrets. Never commit secrets or expose them to browser JavaScript.
- Test PWA installability, iOS standalone behavior, service-worker cache updates, notification permission flow, and push delivery.
