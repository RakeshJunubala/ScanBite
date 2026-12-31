# Phase 3 product data review queue

The [machine-readable register](phase-2e-verification.json) lists public barcodes by overlapping review reason, derived from the disposable 930-record snapshot and frozen reports. Counts describe 922 real products except where groups are counted. These are triage signals. No record has been corrected, merged or reclassified.

| Priority | Queue | Count | Evidence to request before a decision |
|---|---|---:|---|
| First | salt_with_zero_sodium | 17 | Compare the complete ingredient declaration, sodium unit and serving basis with current pack images. Check rounding, OCR and formulation date. |
| First | eligible_comparison_hold | 16 | These numerically eligible anchors meet the existing comparison guard. Keep that guard. Examples include Amul Butter 8901262010320 and Good Day Cashew 8901063093287. |
| First | declaration_review | 444 | Distinct real barcodes with at least one different legacy and review status string in the [frozen warning register](phase-2b4a-warnings.jsonl). Different status vocabularies and unresolved evidence can produce differences. This is a broad screen, not 444 confirmed conflicts. Start with direct contradictions and the five previously held corrections. |
| Next | missing_or_unusable_core | 275 | Verify all four core measurements, including energy units, label basis and missing versus explicit zero. |
| Next | missing_ingredients | 256 | Obtain original declaration, compounds, quantities and precautionary allergen text. |
| Next | inferred_dry | 58 | Verify the label basis for each inferred dry product and any preparation instructions. |
| Next | unclassified_preparation | 21 | Review unsupported noodles, pasta and breakfast products for preparation and subtype ambiguity. No blanket dry assumption. |
| Next | unknown_additive | 164 | Resolve identifiers against the label. Preserve raw spelling and source. |
| Next | origin_uncertain | 314 | Seek manufacturer evidence for origin. An identifier alone cannot establish dietary compatibility. |
| Later | matching_groups | 2 groups | MAGGI 70 g / 280 g and Parachute coconut oil. Compare manufacturer, declarations and pack date across barcodes. Keep different flavours and conflicting declarations separate. |

The salt test is literal whole-word salt plus measured sodium zero. Even the same word in an address or a compound ingredient needs human review. No unresolved history flag appeared in this snapshot. That does not settle possible discrepancies across declarations. Use the existing evidence workflow to record dated sources and independent review in a separately approved data phase. The [replay instructions](phase-2e-review.md#reproduce-the-checks) rebuild this register.
