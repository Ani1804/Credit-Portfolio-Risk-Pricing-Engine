# Design review

Reviewed from Playwright screenshots of all nine pages at 1440 and 390 px, light and dark (`e2e/screenshots/`).
Rules applied: one warm near-black ink, hairlines instead of boxes, one accent (burnt orange) used for the second chart series, the nav marker and focus, one radius, one button style, sentence case, nothing under 12px, JetBrains Mono throughout, tabular numerals.

## Round 0: owner feedback on the first build
- The first build read as generic: blue accent, boxed cards, pill badges, tinted notices, two typefaces.
- Fix: rebuilt the theme on shadcn tokens with a paper and ink palette; removed card boxes and coloured badges (state is a dot plus word); KPI tiles became hairline-topped figures; switched to JetBrains Mono; replaced the hand-drawn pipeline with a TikZ diagram compiled to SVG.

## Round 1
Found in screenshots:
1. Bar charts on Stress and the SHAP chart rendered empty (entry animation still running when captured).
2. KPI labels truncated ("Expected vs realise...").
3. Rotated y-axis titles overlapped tick labels and chart legends.
4. SHAP feature labels collided (15 bars in 256 px).
5. Select controls narrower than text inputs in the pricer; reason-code labels cut off.
6. Pricer section titled "Applicant" twice.
Fixes: disabled chart animation, KPI labels wrap and are shorter, y titles centred with `textAnchor: middle` and wider axes, SHAP chart 28rem high, selects full width, wider label column, section renamed "Inputs".

## Round 2
Found:
1. Approval policy x-axis ticks showed floats ("34.999%"); y title collided with ticks.
2. Pricing dumbbell scaled up to 20px text and clipped "-936 bp".
3. On a phone the pricer result sat below a long form.
Fixes: explicit ticks at 10/25/50/75/100, wider y axis and shorter titles; dumbbell capped at 760px with a wider right margin; sticky bottom bar on phones showing the decision, PD and break-even, linking to the full result.

## Round 3
Re-shot all pages. Remaining notes, accepted: the TikZ diagram is set in Latin Modern so its equations read as mathematics, and it scrolls sideways inside its container on a 390px phone.
Owner follow-ups applied: theme switch moved above the footer (the framework dev badge no longer covers it), new favicon, "built by" line with a source link, Vercel config.

## Round 4 (owner follow-ups)
- Credit link and theme switch moved to the top block of the sidebar and the framework dev badge turned off, so nothing sits over them.
- Readable project title in the sidebar, mobile bar and browser tab; each page has its own tab title.
- Phone check: Stress scenario tabs, the IFRS 9 heat table and the policy tables were pushing the page sideways; grid children now shrink and tables scroll inside their own container. An e2e test now fails if any page scrolls sideways at 390px.
