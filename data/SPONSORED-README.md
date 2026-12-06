# Paid placements (brands that advertise on Butyfy)

Add one row per paid placement to `data/sponsored.csv`:

| column | meaning |
|---|---|
| brand | Brand name exactly as on the site (e.g. `CeraVe`). All its products move to the top. Leave empty to promote a single product. |
| product_id | One product's id (the end of its page URL, e.g. `cerave-moisturizing-cream-16oz`). Leave empty when promoting a whole brand. |
| label | Badge text. Must make clear it is paid, e.g. `Sponsored` (default) or `Sponsored · Recommended`. |
| start, end | Dates `YYYY-MM-DD`. The placement shows only between these dates (empty = no limit). |
| note | Private note (who paid, invoice). Not shown on the site. |

US law (FTC) and Google's rules require paid placements to be clearly labelled, so the site always shows the badge.
