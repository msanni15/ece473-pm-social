# Additional professor-review checks · December 14, 2026, local time

These are diagnostics **after** the original experiments and the broader search. The questions and comparisons below were written before scoring the additional models. The same evaluation sample has already informed our thinking. No check here will be promoted to a new primary specification. No final NBA test games, human labels, paper changes or new external data.

## Senate pilot

1. Does prediction beat simply carrying forward the last price? Compare no change, original market + news and original full predictions on identical evaluation rows in both searches. Keep 1 h primary and show 6 h and 24 h as secondary.
2. Could a common political shock, market momentum or volatility explain any lift? Augment the political baseline with the mean of the two other contracts' concurrent 1 h and 6 h logit moves and the focal market's trailing 6 h return and 6 h realized volatility (square root of sum of squared hourly moves). Use no actual future settlement time. Keep the original lagged news proxy with a no-news sensitivity. Use strict right-edge availability, ridge alpha 1, scaling on fit only.
3. Do we learn more than posting volume? Compare stronger controls alone, plus log posts and authors, plus all four activity terms, plus the five extra fields. Also compare activity plus prior four hours' log count to the same model plus topic, novelty and link counts divided by 1+n and the existing directional tone. Report each individual content feature separately. Test a full model built after a five-minute delay and another capped at the earliest post per author, race and hour.
4. Is timing or alignment special? Refit after pairing each race with the same-hour social features of each other race, using both cyclic permutations. Separately compare true social features with the same race 24 hours earlier on identical fit and evaluation rows after warmup. These are negative controls, not valid randomization p-values. No future posts or circular time wrap.
5. Is the result driven by the last day or overlapping labels? Use the original fixed forecasts and score all h possible nonoverlapping hourly offsets for horizon h. Also omit targets ending after November 3 00:00 UTC. Refit once per evaluation day on an expanding sample with label endpoints no later than that day's start. Do not pool correlated rows as independent trials. Keep both search definitions visible.

## NBA platforms

6. How often is a direct comparison possible? Count common active game-minutes by horizon after eligibility filtering, their games and authors. Compare support to all validation rows and keep all pre-existing scores. Check how much matched results move across 100 within-minute draws without replacement (seeds 473–572). Report ranges across draws, not confidence intervals.
7. Can sparsity alone explain a near-zero contribution? Thin Bluesky randomly at a constant rate learned from development in-game Mastodon / Bluesky post counts, independent of validation activity, over 100 seeds. Refit and score at 1, 5 and 15 minutes. Compare those descriptive distributions with unthinned Bluesky and Mastodon. Restrict all work to eligible development and validation games. Retain the already reported forward-only check.

All comparisons use pooled log-odds RMSE and the project sign convention for gains, 100 × (1 − error_model/error_reference). A shared election and repeated use of validation data preclude confirmatory claims.
