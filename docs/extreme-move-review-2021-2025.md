# Extreme-move review — December 2021 to December 2025

All 38 adjusted daily returns above 20% in absolute value were reviewed against the official candle, ARTHA corporate-action ledger, and event evidence recorded in `configs/extreme_move_reviews_2021_2025.csv`.

## Outcome

- 27 genuine unadjusted market moves: retain.
- 2 genuine post-split/bonus moves (EASEMYTRIP and CGCL): adjustment factors verified; retain.
- 1 missing split (INFIBEAM, 14 March 2022): correction required.
- 1 special-dividend discontinuity (ASTERDM, 23 April 2024): calculate total return using the Rs118 distribution.
- 6 demerger discontinuities: exclude from ordinary one-day labels until the spun-off entitlement is modeled.
- 1 first-listing reference discontinuity (RAYMONDLSL, 5 September 2024): exclude from ordinary one-day labels.

No erroneous NSE OHLC candle was found. The remaining work is transformation policy, not source-price repair.

## Required preprocessing changes

1. Add the INFIBEAM two-for-one split and regenerate adjusted history.
2. Incorporate cash distributions into total-return labels, beginning with the ASTERDM special dividend.
3. Add a discontinuity flag and suppress ordinary return labels on demerger and first-listing sessions.
4. Preserve the raw and adjusted prices; never overwrite exchange data.
