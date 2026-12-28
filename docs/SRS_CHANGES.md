# Changes to the SRS

Text to copy into the Word document. `inputs/` is never edited by development. Status is "Proposed" until the team has updated the document.

| ID | Where | Replace or add | Decision |
|---|---|---|---|
| SC-01 | Cover | "Version 1.7" | D-001 |
| SC-02a | FR-1.2 acceptance, O-1, UC-7, BR-T01 | "The Free plan crawls up to 10 pages per scan." | D-004 |
| SC-02b | FR-1.4, BR-T12 | "Each brand may run up to five website scans a day. A sixth is refused with HTTP 429." | D-004 |
| SC-02c | FT-54 | "One run per question per engine each week, and one more run when an answer flips or the mention rate is between 20% and 80%." | D-004 |
| SC-02d | UC-2, SI-3, Section 5.2, Table 6.7 | "Measuring uses no credits. A failed probe is retried and then shown as unavailable." In UC-2, Starter has 4 spot-checks a month | D-004 |
| SC-02e | UC-12, FT-20 | "Pages with a similarity above 0.85 are flagged. The threshold is configurable and is calibrated on labelled pages." | D-004 |
| SC-02f | S-12, FT-44, API-18 | "White-label PDF is available on Agency only. Other plans receive HTTP 402 with the required plan." | D-004 |
| SC-02g | FR-5.4 | "Article pull requests are available on Starter, Pro and Agency." | D-004 |
| SC-02h | FR-6.1 | "Page Builder is a locked page on Free and Starter." | D-004 |
| SC-02i | Section 4.4 | "Raw answers follow the history period of the plan (BR-49)." | D-004 |
| SC-02j | FR-4.10 | "On Free, the diagnosis is shown and suggestions are locked." | D-004 |
| SC-02k | O-8 and summaries | "Four plans"; 36 use cases, 53 business rules, 16 algorithms, 120 functional tests | D-004 |
| SC-03 | Table 1.4, Sections 4.7, 5, 6.9, 6.10 and the traceability table | The true status of each module from `docs/PROGRESS.md` on the submission date | D-006 |
| SC-04 | FR-4.7, UC-17, BR-14 | "Kyro connects through a GitHub App with access to contents and pull requests on the repositories the user selects. It commits only to a new branch that it creates, then opens a pull request. It never writes to the default branch and never merges, closes or deletes." | D-007 |
| SC-05 | FR-2.2, BR-5, data design | "Shared answers are stored in a table without user data, keyed by normalized question, engine, exact model, country, city, language, ISO week in UTC and run number. Brand-specific questions are never stored there. Spot-checks do not read it. Engines whose terms forbid caching are excluded." | D-008 |
| SC-06 | FR-2.7, FR-3.2, glossary | "Share of Voice is the percentage of answers to non-branded questions that name the brand. Shares of several brands can total more than 100%. A change inside the confidence band is labelled 'within noise'." | D-009 |
| SC-07 | FR-7.6, UC-14, SI-10 | "Future work. This version makes no request to Reddit and shows no monitor." | D-012 |
| SC-08a | FR-1.10, new specification | "The system shall split each page into passages with stable IDs, a content hash and an embedding. Re-crawling an unchanged page shall keep the same IDs and hashes. Verified by UT-19, IT-09." | None |
| SC-08b | FR-8.7, new specification | "When the assistant cannot answer from its context, or the user asks for a person, the system shall create a support ticket with the conversation, confirm it to the user and notify the team. Users can also open a ticket without the assistant. Verified by FT-32." | D-010 |
| SC-09 | "Verified by" lines | See the table below | None |
| SC-10 | FR-4.9, FT-30 | "The simulated prediction is disabled unless it has been shown to agree with later measurements." | D-013 |
| SC-11 | FR-4.8, Algorithm 6, UT-16, UT-17 | "Rejected: contradicts the original, drops a key point, or changes a protected element. Placeholder: unsupported number or quotation. Flagged: new entity without evidence, weak meaning match, or over length. A number must support the same claim as its evidence." | D-014 |
| SC-12 | FR-7.2 | "Review requests go to all customers, ask for an honest review, and contain no condition on satisfaction and no incentive." | D-015 |
| SC-13 | FR-9.6, FR-2.14, FT-47 | "The anonymous audit shows readiness and AI-crawler access only. AI measurement starts after email verification." | D-016 |
| SC-14 | FR-10.3, Algorithm 3 | "Credits are recorded in an append-only ledger with a unique idempotency key. A reservation is charged on delivery or released." | D-017 |
| SC-15 | API tables | Remove API-1, 5, 14, 19, 20, 21 and 31 in favour of API-48, 50, 38, 39, 42, 46 and 51 | D-018 |
| SC-16 | FR-9.4, FR-10.14 | "A feature that is not yet available is marked 'Coming soon' and is not used to sell a plan." | D-019 |
| SC-17 | Screen figures | Replace the old screenshots. They show projected points, a "Student" plan and an older layout; use the current prototype, then the real product | D-006 |
| SC-18 | Section 4.6 (SEC-1), BR-13 | "The browser never reads tables directly. The API verifies the token and runs each request as a database role that Row Level Security limits to the user's own rows through auth.uid()." | D-023 |
| SC-19 | Section 4.4, pages and passages | "One row per address, updated by each crawl. page_diagnostics keeps the result of every crawl. A page or passage that is no longer found is marked, not deleted." | D-024 |
| SC-20 | Section 4.4, indexes | "Similarity search compares all passages of one brand exactly. There is no approximate vector index, because it could hide a brand's passages behind those of other brands." | D-025 |
| SC-21 | Section 4.4 (usage_ledger, topups, addons), Algorithm 3 | Replace usage_ledger and topups with credit_grants, credit_reservations, credit_entries and usage_events: "Each grant of credits has an expiry. Each change of a balance is an entry that is never changed or deleted. A reservation is charged, released, or refunded after delivery when the user rejects every edit." Rename addons to subscription_add_ons, with add_ons and prices as configuration tables. | D-026 |
| SC-22 | FR-2.12, FR-3.1, data design | "The text of a question cannot change after it has been asked; an edited question is a new question. Removing a competitor, or moving to a plan with fewer, keeps its history. Only Kyro's measurements can set a task to Verified." | D-027 |
| SC-23 | FR-1.1, FR-1.6, FR-1.9, FR-2.9, BR-24, Algorithm 5, Section 5.2 | "The crawler reads the HTML that the server sends, through a guard that refuses private addresses, and follows RFC 9309 for robots.txt. Pages that need JavaScript are reported as hard to read. Relevance points rise from similarity 0.30 to 0.80, values set with labelled pairs. Readability is the average sentence length. Citation, Structured Data and AI Access: structured data 6, open to AI search robots 3, readable pages 3, outside profiles 3; llms.txt is shown and not scored. Bands: Critical below 40, Foundation from 40, Good from 65, Excellent from 85." | D-029 |
| SC-24 | FR-2.6, FR-2.13, BR-5, BR-30 | "An answer is shared between customers only when the terms of its provider clearly allow it. The sources of an answer are shown as clickable links. Before each call, its highest possible cost is held against a daily limit for the account and one for the whole service." | D-030 |
| SC-25 | Algorithm 14, FR-10.2, BR-46 | "A limit that a larger plan raises returns HTTP 402 with the cheapest larger plan that allows the action. A limit that is the same on every plan, such as the fair-use caps, returns HTTP 429. A trial counts as Starter until it ends, a cancelled plan until the end of the paid period, and a failed payment for 7 days, even before the job or webhook that ends them has run." | D-033 |
| SC-26 | FR-10.6, BR-52 | "An upgrade gives the new plan's full monthly credits at once. They replace what was left of the old plan's monthly credits, which do not roll over; top-ups are kept." | D-034 |
| SC-27 | FR-2.6, Section 5.2 | "Gemini is asked through the Interactions API with Grounding with Google Search, model `gemini-3.5-flash-lite` (configurable). Its answers are shown with Google's Search Suggestions, are not shared between customers, and the place of the customer is given in the question, because the API has no location field." | D-041 |
| SC-28 | FR-2.6, Section 5.2 | "Perplexity is asked through its Agent API with model `perplexity/sonar` and the `web_search` tool. Claude is asked through the Messages API with model `claude-haiku-5-5` and the web search tool. Model IDs are configuration and are stored with each answer." | D-042, D-043 |
| SC-29 | Algorithm 1, Section 5.1.1, FR-2.7, FR-2.8, FR-2.11 | "The weekly Measured Score and its Wilson band use only the first scheduled run of each question in the week (k = questions that name the brand, n = questions). Re-runs are stored and shown but not scored, because a re-run depends on the first answer and would bias the score. A re-run is added when the answer flipped since the last run or when the mention rate over the last 8 answers is between 20% and 80%. The 4-week rolling score uses the first runs of four weeks with n = distinct questions." | D-044 |
| SC-30 | Algorithm 4 | "Each active question is asked on its weekday in the user's time zone, or at the first planning pass after it if that day was missed, once per engine and week." | D-045 |
| SC-31 | FR-8.9, Section 5.3 (data design), API-35 | "One read-only Google consent per brand covers GA4 and Search Console (scopes `analytics.readonly`, `webmasters.readonly`, plus `openid email` to name the account). The refresh token is stored encrypted with a key held outside the database. Besides `gsc_metrics` (date, page, query, clicks, impressions, position) and `ga4_metrics`, Kyro stores daily totals (`gsc_daily`, `ga4_daily`) and Search Console clicks by country (`gsc_countries`), so the cards match Google's own reports. A GA4 session is an AI visit when its channel is AI Assistant or its source is a known assistant." | D-052 |
| SC-32 | FR-3.2 acceptance, Algorithm 16 | "For the fixture (You 16%→24%, Lahore Tax Advisors 30%→28% over 8 weeks, N = 50) the section shows 24%, +8 pts within noise, rank #2 of 4 within noise, leader Lahore Tax Advisors 28%. Step 1: n counts the first weekly answers to non-branded questions; failed answers are left out. Step 2: the band is Wilson 95% with n taken as distinct questions, so one question asked on several engines counts once." | D-055 |
| SC-33 | FR-3.3 | "Pages are represented by the mean of their passage embeddings and compared after the mean of all pages is taken out. A competitor page is covered when a page of the brand is at least 0.45 similar. The pages not covered, without those every site has (home, about, contact and the like), are clustered with spherical KMeans into at most 20 topics, the count with the best silhouette among those whose pages belong together. Each cluster is a topic gap, named after the competitor page nearest its centre. Coverage is Partial when the brand's nearest page is at least 0.3 similar to the centre (thresholds to be calibrated). With fewer than 6 competitor pages or no brand page, the section shows an explanatory empty state. Optimize creates one Blog Writer task per topic, In progress." | D-056, D-144 |
| SC-34 | FR-4.1, FR-4.10, Algorithm 9 | "A prompt where the brand is absent is an active question whose latest answer on every engine left the brand out. A page covers a question when its best passage has cosine similarity of at least 0.45 with it (to be calibrated). Diagnosis raises one technical task per failing eligibility check (blocking checks High), one content task per page that best covers lost questions, and one Blog Writer task per lost question no page covers. Content tasks are labelled High, Medium or Low by tertile of deficit × relevance, where the deficit adds 0.40, 0.35 and 0.25 for an open tier 2, 3 or 4. A technical task whose check passes on the next crawl is set Done by the system." | D-058 |
| SC-35 | FR-4.11, FR-4.12 | "Crawled facts are checkable sentences (a price, duration, year or count with its unit) read from the brand's pages after each crawl, at most 8 per page. A fact is stored once per brand; a deleted fact is never re-added by a crawl. An external fact needs an http or https address. The context pack holds up to 5 questions, the keyword when present, the target passage with its page, up to 3 competitor passages that answer the questions, the competitors named instead, and up to 60 live facts, each in a delimited data block." | D-059 |
| SC-36 | Algorithm 6, FR-4.8, UT-16 | "A number in an edit is supported only when the page, the evidence store or the original passage states the same claim: the same kind, value and currency, and the same unit or shared words around it. An unsupported number becomes [ADD VERIFIED STAT] and an unverified quotation [ADD VERIFIED QUOTE]; the edit is marked placeholder. A new name, a weak meaning match, a flipped negation or an edit beyond the length bound marks it flagged. A changed or added link, email address or phone number, a changed price, a dropped or contradicted key point, or an unknown evidence reference marks it rejected. The strongest outcome wins." | D-060 |
| SC-37 | FR-10.6 | Add: "A downgrade at the next billing date is set as the price of the next invoice; the current plan stays until the period ends. Changing from yearly to monthly billing is done by cancelling and choosing monthly at the end of the year." | D-074 |
| SC-38 | FR-10.5 | Add: "PKR plans are paid per period through Safepay. Kyro sends a reminder before each period ends; a period that is not paid gets the 7-day grace period and then moves to Free." | D-075 |
| SC-39 | BR-48, FR-10.15 | Replace "New accounts get one 14-day Starter trial without a card." with "A new account gets one 14-day Starter trial without a card, starting when its first brand is added. A website domain gets at most one trial." | D-076 |
| SC-40 | FR-10.19 | Add: "Deleting the account stops any paid plan at the payment provider first; if that fails, nothing is deleted." | D-078 |
| SC-41 | FR-10.18 | Add: "The renewal reminder is sent 7 days before a yearly plan renews or a prepaid PKR period ends." | D-079 |
| SC-42 | FR-9.1 | Replace "a live demo clearly labelled “sample data”" with "a walk-through of the four steps, labelled sample, that shows no invented score or count". | D-082 |
| SC-43 | FR-10.18 | Add: "Only notifications that Kyro sends in this version have a working switch; the others are shown as not available yet. Every non-billing email carries a signed one-click unsubscribe link (RFC 8058) that works without signing in. A permanent bounce or a spam complaint stops non-billing email to that address until the address changes." | D-083 |
| SC-44 | FR-8.2 | Add: "The weekly email is sent once per brand after Monday 08:00 in the owner's time zone, for the ISO week that ended. It reports only stored measurements with their bands, marks engines without a score as not updated, says 'No visible change yet' when nothing moved beyond noise, and is not sent for a week with no measurement." | D-084 |
| SC-45 | FR-5.2, FR-5.6 | In FR-5.2 replace "external facts are off by default and carry a source URL when on" with "external facts are off by default; when on, only facts the owner added with a source URL are used". In FR-5.6 add: "Verification compares the target prompts' weekly mention rate in the 4 full weeks before and after the live week, on the engines measured on both sides, with 95% bands, after at least two full weekly snapshots; an article is not part of the held-out comparison in this version." | D-086 |
| SC-46 | FR-5.3 | Add: "Discarding a generated draft before any copy, download or pull request refunds its credits, at most twice per account in 30 days." | D-087 |
| SC-47 | FR-5.3 | Add: "In generated text, a number the evidence states but with other words beside it (what, who, when or how often) is not replaced by a placeholder: the passage is left out and listed in Checks." | D-088 |
| SC-48 | FR-7.2, FR-7.8 | FR-7.8, add: "The disclosure line comes first and names the business. A reply that would repeat an earlier one is refused without counting." FR-7.2, add: "The only link allowed is the owner's review link on the platform itself. The message offers nothing in return and asks for an honest review, not a good one." | D-091 |

## SC-09: corrected test references

Tests were renumbered, and these requirement blocks still name the old numbers.

| FR | Now says | Should say |
|---|---|---|
| FR-2.4 | FT-05, FT-52, FT-99 | FT-34, FT-52, FT-99 |
| FR-2.7 | UT-01, FT-53 | FT-07, UT-03 to UT-05, FT-53 |
| FR-2.8 | UT-04, FT-54 | UT-07, FT-54, BR-T08 |
| FR-2.11 | FT-07, FT-55 | FT-11, FT-55 |
| FR-2.12 | FT-08, FT-56, FT-100 | FT-04, FT-56, FT-100 |
| FR-2.13 | FT-11, FT-57 | FT-13, FT-57 |
| FR-3.1 | FT-12, FT-58 | FT-14, FT-58 |
| FR-3.2 | FT-13, FT-59, FT-102 | FT-53, FT-59, FT-102 |
| FR-3.4 | FT-21 | FT-15 |
| FR-3.5 | FT-15 | FT-16 |
| FR-4.1 | FT-16, FT-61 | FT-26, FT-61, UT-18 |
| FR-4.3 | FT-18 | FT-36 |
| FR-4.6 | FT-19 | FT-18 |
| FR-7.5 | FT-43 | FT-21 |
| FR-7.6 | BR-T10 | FT-43 |
| FR-8.2 | FT-23 | FT-22, IT-08 |
| FR-8.6 | FT-32, FT-75 | FT-23, FT-75 |
| FR-8.9 | IT-10, FT-93 | FT-73, FT-93, IT-10 (to be added) |
| FR-9.5 | BR-T11 | BR-T10 |
| FR-10.1 | FT-47, FT-76, FT-106 | FT-48, FT-76, FT-106 |
| FR-10.6 | FT-48, FT-110 | FT-49, FT-110 |
| FR-10.7 | UT-03, FT-111 | UT-08, FT-111, BR-T05 |

## SC-37 (D-063): FR-4.5 JSON-LD from stored data

Replace FR-4.5's requirement with: "The system shall generate ready-to-paste JSON-LD for FAQPage, Organization, Article and Product from typed templates filled from stored data; FAQ text is written by the owner or the writing model and checked by the fact guard. A missing value is a marked placeholder and the block is labelled incomplete."

## SC-38 (D-066): FR-4.13 applied detection and FR-4.9 Measure tab

Add to FR-4.13: "After each crawl of the brand's own site, an exported change is detected as live when every accepted final text appears on the page and every deleted text is absent, after Unicode normalisation, case folding and whitespace collapsing. The owner confirms it to set the task to Done."

Add to FR-4.9: "The Measure tab pools the first weekly runs of the change's question panel on every engine, up to four weeks before the live week against every full week after it, each with a 95% Wilson band, and Search Console clicks and impressions for the page over 28 days on each side of the live date."

## SC-39 (D-067): FR-4.3 FAQ pairs and FR-4.4 heading suggestions

Add to FR-4.3: "FAQ pairs are proposed with the passage rewrite, up to three per generation, each labelled with the lost question it answers, and checked by the fact guard like any edit."

Add to FR-4.4: "Suggestions are built without a model from the brand profile, the page's crawled headings and its open lost questions; a missing fact is a typed placeholder."

## SC-40 (D-070): Algorithm 10 counts questions, with Algorithm 10's error as a floor

Replace Algorithm 10, lines 2 to 7, with: "for each question q of each group: d_q ← (named after / runs after) − (named before / runs before), over the first runs of every engine of the plan; Δ ← mean d_q (changed) − mean d_q (held out); V_q ← s²_changed / q_changed + s²_held / q_held; V_p ← Σ p(1−p)/n over the four pooled proportions, a proportion of 0 or 1 taken as (k+1)/(n+2) over n+2; half ← max(t(1 − α/2T, Welch df) · √V_q, z(1 − α/2T) · √V_p); band ← Δ ± half; Helped if band low > 0 and the changed questions' own mean change > 0; Lower if band high < 0 and their own mean change < 0; otherwise Unclear. A group with fewer than two questions, or V_q = 0, gives Unclear without a band."

In BR-36, replace "correction when many changes are tested at once" with "a Bonferroni correction over the brand's changes under test in the same week".

In FR-8.8, add: "Without held-out pages the row says Higher after you published, Lower after you published or No visible change yet, and is never called Helped or Lower."

## SC-41 (D-090): Off-Site citation gaps and drafts

In FR-7.1, add: "A citation gap is a directory, review, media or video source cited in the latest week's answers that name another business and not the brand, and in none that name the brand."

In FR-7.4, replace "writes drafts only from the evidence store through the fact guard" with "builds drafts from the evidence store and fixed templates, without a model call, and checks them with the fact guard".

## SC-42 (D-101): Page Builder patterns, rows and what credits pay for

In FR-6.1, add: "A pattern is a frame of fixed words shared by three or more tracked prompts that differ only in one or two places of one to three words each. A word that every matching prompt shares stays fixed. On Starter the patterns are listed and the batch is locked."

In FR-6.3, add: "A row holds the variable values, one to ten facts separated by semicolons, the 'we really serve this place' tick for location patterns, and optional address and phone. A row whose facts are the same as an earlier row's only changes a name and is rejected (BR-41)."

In FR-6.4, replace "charge 2 credits per generated page" with "reserve 2 credits for each validated row, and charge them only for the pages delivered; the writing model writes only the opening, the metadata and FAQ answers of each page, from the row's facts".

## SC-43 (D-102): Algorithm 13 compares the text that changes per page

In Algorithm 13, replace line 2 with: "sim(p) ← max cosine similarity of the variable text of p (its values, facts and written parts) to that of the other pages in P".

In FR-6.7, replace "all are configurable and shall be calibrated on known good and known thin page sets before they are fixed" with "all are configurable. Evaluation 9 checked them on 48 labelled pages (accuracy 0.812, no good page flagged, 59% of thin pages flagged), and they are re-calibrated on pilot pages".

## SC-49 (D-113): One free scan for each website, and the human check

In BR-51, replace "One free scan per domain." with "One free scan per domain: an account on Free or on the trial cannot add a website that another such account has already had scanned. A paid plan can. An account on Free or on the trial can have at most 3 websites scanned. Before a sign-up and before a free scan, Kyro checks with Cloudflare Turnstile that a person is there."

In FR-10.1, after "reset passwords by email link", add "(the link works once, in the browser that asked for it), store the full name and the accepted version of the Terms and the Privacy Policy with the time,".

## SC-50 (D-114): Two-factor sign-in

In FR-10.19, after "optional two-factor sign-in", add "(a code from an authenticator app; turning it on or off needs a code, and turning it on signs out every other device)". In FR-10.1, add: "When an account has two-factor sign-in, the API refuses every request of a session that has not given a code (HTTP 403)." Remove API-55: the web app calls the sign-in service; the API counts the tries at `POST /api/account/second-factor/attempts` (at most 10 an hour).

## SC-51 (D-115): What the index is made of each week

In FR-2.3, add: "The measured part is the mean of the engines that have a score in the latest scored week; an engine without one is left out and named. Its band is the mean of the engines' bands. The change against the week before is shown only when both weeks have the same engines and the same parts." In FR-8.1, add: "The period menu (7, 30 or 90 days) applies to the Google cards and graphs."

## SC-52 (D-116): What setup asks and chooses

In FR-2.1, remove "language and goal (leads, calls or sales)" from the advanced details until a feature uses them. In FR-2.12, add: "On Agency, the recommended set of a new brand is the pool divided by the plan's number of brands; the owner may choose more while the pool has room." In FR-2.14, add: "After the first measurement has started, Back shows the questions without letting them be changed."

## SC-53 (D-118): Test new query

In FR-2.12, add: "Test new query asks one new question at once on every engine of the plan and uses one spot-check. The answers are shown and never scored. When the plan has room, the question is asked weekly, and scored, from the next ISO week; otherwise it is paused."

## SC-54 (D-119): Support tickets

In FR-8.7, add: "The user opens a ticket on the Help page, on every plan, and sees its status (Waiting for the team, Answered, Closed) and the answers there. Emails to the team and to the user name no text of the ticket. An account can open 5 tickets and send 20 messages a day." In S-14, add the Help page.

## SC-55 (D-120): The assistant's model and checks

In FR-8.5, replace "calling the writing LLM" with "calling the configured assistant model". In FR-8.6, add: "Before an answer is shown, the server checks that every number in it stands in the injected context and that it makes no promise, forecast or claim of cause. An answer that fails becomes a support ticket (BR-33). Answers are in English until the checks read other languages. A question that asks for a promise gets a fixed answer without a model." In API-17, the request is brand_id, module, message and up to three earlier questions; the reply is answer, link, ticket_id and the messages left today.

## SC-56 (D-122): The monthly report by email

In FR-10.18, add: "The monthly report email is sent on the 1st of the month, for each brand measured in the month before. It links to the print page of FR-8.3, which the user saves as a PDF. It attaches no file."

## SC-57 (D-125): The Connections step

In FR-2.14, replace the list of steps with "Website, Scan, Questions, Analysis, Competitors, Connections, Complete", and add: "In Connections the user may connect GitHub, Google Search Console and Google Analytics 4, in any combination, or skip the step. A user who signs in with GitHub is asked only for the repository. If GitHub gives access to one repository that the user can push to, it is chosen. After Google or GitHub, the user returns to this step. On Free the step shows the plan that is needed."

## SC-58 (D-127): The pricing section shows plans only

In FR-9.4, replace "a “How credits work” panel (credit costs and charging rules), an Add-ons panel (top-ups and extra questions, with the payment provider for the chosen currency)" with "a link to the Documentation page on credits and add-ons (credit costs, charging rules, top-ups and extra questions)".

## SC-59 (D-129): The design and the order of the dashboard

FR-9.3: the button of the address box reads "Check my business". FR-8.1: the dashboard starts with the Combined Visibility Index and the engines; the Google cards follow. The visual design is described in `docs/DESIGN.md` and replaces the prototype for look and layout.

## SC-60 (D-130): The board and the plan table

FR-9.1: the landing page opens with a board of sample answers, labelled as a sample. FR-9.4: the plans are one table with a button that shows every feature; on small screens they are a list of cards. FR-8.1: beside the Combined Visibility Index the dashboard shows "Where you are named": the tracked questions against the engines of the plan, from the latest measured week, where each tile opens the answer and its sources.

## SC-61 (D-131): Explanations behind an "i", and Settings

Add to S-3 to S-18: "An explanation of a heading may stand behind an "i" that opens on a press or with the keyboard. Errors, missing data and warnings before a permanent action are always shown." In FR-10.9, add: "The email address is part of the profile form. Saving a new address sends a link to the old and to the new address, and the address changes after both are opened." In FR-10.18, add: "A switch saves when it is pressed." In FR-7.1 and FR-7.8, add: "Opening a workspace makes its draft, which counts once in the month."

## SC-62 (D-132): Prices without the API, and the Documentation

In FR-9.4 and FR-9.5, add: "When the API cannot be reached, the public pages show a copy of the plans configuration and the scoring method. An automated test compares the copy with the database." In FR-9.5, add: "Each page starts with a one-line summary. Procedures are numbered steps."

## SC-63 (D-135): Blog articles

In FR-9.7, add: "Articles are original and are listed in order of value for a business owner. An article that states facts about another company's product links to the official page. The reading time is counted from the text."

## SC-64 (D-138): No free trial

Replace FR-10.15 and BR-48 with: "There is no free trial. A new account is on Free. A paid plan is active when its payment is confirmed. Yearly billing gives 2 months free." Remove UC-35 and the trial line in FR-9.4; FT-115 becomes "A new account that adds a website stays on Free". In FR-2.12, add: "On Free the recommended questions are shown and cannot be changed." In FR-7.2 and FR-7.3, add: "Free sees the top 3 rows." In BR-52, replace "questions above the new limit are paused, not deleted" with "questions and competitors above the new limit are paused, not deleted, and return after an upgrade".

## SC-65 (D-139): History shown by plan

In FR-10.20 and BR-49, add: "Screens show only the history of the plan in force. Older rows stay stored, and show again after an upgrade, until the retention job is allowed to delete them. The account export always holds every stored row." In FR-5.4, replace "(Pro)" with "(Starter and above)".

## SC-66 (D-146): Email and password only

In FR-10.1, remove sign-in with Google and GitHub. FT-76 no longer applies.
