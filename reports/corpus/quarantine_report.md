# Corpus Quarantine Report

Corpus version: `corpus-v1.0`
Dataset SHA-256: `94c475140c21e7f9a72236e84a2c280f048c4320eee5f408980090b8afc8dede`

| Category | Count |
| --- | ---: |
| documents_with_zero_text_pages | 4 |
| pages_without_text_layer | 19 |
| fully_textless_documents | 0 |
| duplicate_sha256_groups | 0 |
| possible_non_health | 9 |
| possible_group_policy | 14 |
| possible_rider_or_addendum | 10 |
| possible_non_policy_or_out_of_scope | 3 |
| owner_audit_pending | 98 |
| quarantined_pending_owner_audit | 98 |

## Text-layer gaps

A page with no extracted text is a scan candidate, not confirmed scanned content; no OCR was run.

| doc_id | pages without text | total pages |
| --- | ---: | ---: |
| policy:15-hdfc-ergo-secure-4in1-old-494947503689 | 5 | 106 |
| policy:17-hdfc-ergo-secure-old-4in1-553237733260 | 5 | 106 |
| policy:20-hdfc-ergo-secure-4in1-v03-old-926363493687 | 5 | 106 |
| policy:hdfcergosecure4in1-newadd-21-05-2026-pw-962455142325 | 4 | 158 |

## Quarantine status

All role and scope categories are filename-derived review hints only. No owner audit was performed; all documents remain pending and quarantined.

| doc_id | source | density | review hints |
| --- | --- | ---: | --- |
| policy:10-mhs-old-265174517390 | policy | 1.0 | policy_scope_and_identity_review |
| policy:11-easy-health-standard-pw-old-281698166505 | policy | 1.0 | policy_scope_and_identity_review |
| policy:12-easy-health-exclusive-pw-old-698355308268 | policy | 1.0 | policy_scope_and_identity_review |
| policy:14-optima-secure-revision-pw-old-645973723462 | policy | 1.0 | policy_scope_and_identity_review |
| policy:15-hdfc-ergo-secure-4in1-old-494947503689 | policy | 0.95283 | policy_scope_and_identity_review |
| policy:17-hdfc-ergo-secure-old-4in1-553237733260 | policy | 0.95283 | policy_scope_and_identity_review |
| policy:18-group-health-insurance-pw-old-895616208969 | policy | 1.0 | possible_group_policy |
| policy:19-optima-secure-revision-pw-v05-old-60444028916 | policy | 1.0 | policy_scope_and_identity_review |
| policy:20-hdfc-ergo-secure-4in1-v03-old-926363493687 | policy | 0.95283 | policy_scope_and_identity_review |
| policy:23-energy-pw-v04-old-326431062721 | policy | 1.0 | policy_scope_and_identity_review |
| policy:24-easy-health-old-672817731377 | policy | 1.0 | policy_scope_and_identity_review |
| policy:25-optima-restore-revision-old-550434594961 | policy | 1.0 | policy_scope_and_identity_review |
| policy:7-sarv-suraksha-plus-group-pw-old-377468887842 | policy | 1.0 | possible_group_policy |
| policy:8-hdfc-ergo-ghi-old-173571350437 | policy | 1.0 | possible_group_policy |
| policy:9-os-old-863242624403 | policy | 1.0 | policy_scope_and_identity_review |
| policy:abcd-chronic-care-policy-wordings-588300043193 | policy | 1.0 | policy_scope_and_identity_review |
| policy:arogya-sanjeevani-policy-group-pw-103668459667 | policy | 1.0 | possible_group_policy |
| policy:arogya-sanjeevani-policy-retail-pw-570443039657 | policy | 1.0 | policy_scope_and_identity_review |
| policy:ayushtreatments-914243884484 | policy | 1.0 | policy_scope_and_identity_review |
| policy:chomp-pw-433457127673 | policy | 1.0 | policy_scope_and_identity_review |
| policy:critical-advantage-rider-pw-cis-515499185500 | policy | 1.0 | possible_rider_or_addendum |
| policy:critical-illness-policy-wordings-361994503788 | policy | 1.0 | policy_scope_and_identity_review |
| policy:cumulative-bonus-plus-group-1-855251331096 | policy | 1.0 | possible_group_policy |
| policy:cumulative-bonus-plus-219401572140 | policy | 1.0 | policy_scope_and_identity_review |
| policy:day2day-pw-476258543812 | policy | 1.0 | policy_scope_and_identity_review |
| policy:dengue-cis-pw-671855809030 | policy | 1.0 | policy_scope_and_identity_review |
| policy:energy-combined-pw-cis-919573709506 | policy | 1.0 | policy_scope_and_identity_review |
| policy:equicover-health-cis-pw-108534555408 | policy | 1.0 | policy_scope_and_identity_review |
| policy:excluded-hospital1 | policy | 1.0 | possible_non_policy_or_out_of_scope |
| policy:group-health-insurance-pw-100009864323 | policy | 1.0 | possible_group_policy |
| policy:group-mediclaim-insurance-pw-430387928882 | policy | 1.0 | possible_group_policy |
| policy:group-opd-care-add-on-pw-860894653556 | policy | 1.0 | possible_group_policy, possible_rider_or_addendum |
| policy:hdfc-ergo-group-protect-pw-509160030752 | policy | 1.0 | possible_group_policy |
| policy:hdfc-group-health-insurance-pw-96104533042 | policy | 1.0 | possible_group_policy |
| policy:hdfcergosecure4in1-newadd-21-05-2026-pw-962455142325 | policy | 0.974684 | policy_scope_and_identity_review |
| policy:health-suraksha-top-up-plus-pw-638815876665 | policy | 1.0 | policy_scope_and_identity_review |
| policy:health-suraksha-top-up-pro-policy-wording-760793548770 | policy | 1.0 | policy_scope_and_identity_review |
| policy:home-credit-assure-pw-1-351111390728 | policy | 1.0 | possible_non_health |
| policy:hospital-cash-sep-2021-131167290320 | policy | 1.0 | policy_scope_and_identity_review |
| policy:hospital-daily-cash-pw-80519085646 | policy | 1.0 | policy_scope_and_identity_review |
| policy:ican-enhance-516743223207 | policy | 1.0 | policy_scope_and_identity_review |
| policy:ican-essential-102186638081 | policy | 1.0 | policy_scope_and_identity_review |
| policy:individual-personal-accident-elite-sep-2021-62450688630 | policy | 1.0 | possible_non_health |
| policy:individual-personal-accident-essential-sep-2021-229434268364 | policy | 1.0 | possible_non_health |
| policy:individual-personal-accident-premium-sep-2021-225544775475 | policy | 1.0 | possible_non_health |
| policy:individual-personal-accident-advance-sep-2021-406216828418 | policy | 1.0 | possible_non_health |
| policy:individual-personal-accident-standard-sep-2021-443358790825 | policy | 1.0 | possible_non_health |
| policy:ipa-rider-pww-86653459419 | policy | 1.0 | possible_rider_or_addendum |
| policy:janata-personal-accident-cis-450481960912 | policy | 1.0 | possible_non_health |
| policy:limitlessv01-772632346631 | policy | 1.0 | policy_scope_and_identity_review |
| policy:list-of-withdrawn-product-1-411527700526 | policy | 1.0 | possible_non_policy_or_out_of_scope |
| policy:maxima-pw-cis-418068097035 | policy | 1.0 | policy_scope_and_identity_review |
| policy:mosquito-disease-protection-policy-group-pw-327260039211 | policy | 1.0 | possible_group_policy |
| policy:my-credit-personal-accident-group-pww-623813790410 | policy | 1.0 | possible_group_policy, possible_non_health |
| policy:my-health-suraksha-old-pws-913598733398 | policy | 1.0 | policy_scope_and_identity_review |
| policy:my-health-women-suraksha-890200567473 | policy | 1.0 | policy_scope_and_identity_review |
| policy:mycredit-comprehensive-suraksha-pw-215860523300 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-critical-illness-pww-593808504989 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-critical-suraksha-plus-pw-954531935739 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-koti-suraksha-pw-327779800227 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-medisure-super-top-up-insurance-569138917326 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-suraksha-pww-533762769949 | policy | 1.0 | policy_scope_and_identity_review |
| policy:myhealth-suraksha-hospital-cash-add-on-pw-41725000809 | policy | 1.0 | possible_rider_or_addendum |
| policy:notespertainingtoregulatorychanges2024-892382445782 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-cash-policy-wordings-a5-241621764074 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-plus-policy-wordings-579493504477 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-secure-revision-pw | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-senior-combined-pw-cis-hegi-757265377962 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-super-combined-pw-cis-hegi-503744224757 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-vital-oct-2021-983646956725 | policy | 1.0 | policy_scope_and_identity_review |
| policy:optima-wellbeing-add-on-pw-v01-579832232731 | policy | 1.0 | possible_rider_or_addendum |
| policy:optimasecureclaimform | policy | 1.0 | possible_non_policy_or_out_of_scope |
| policy:parenthood-613771733087 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policy-wordings-hca-shakti-605012200456 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-easyhealth-114935539788 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-essentialpersonalaccident-246954329116 | policy | 1.0 | possible_non_health |
| policy:policywordings-healthwallet-486034103328 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-limitless-727294559278 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-myoptimasecure-76673175551 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-optimarestore-811520192624 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-optimawellbeing-add-on-202041347369 | policy | 1.0 | possible_rider_or_addendum |
| policy:policywordings-seriousillnessbooster-941452609852 | policy | 1.0 | policy_scope_and_identity_review |
| policy:policywordings-unlimitedrestore-addon-220558092606 | policy | 1.0 | possible_rider_or_addendum |
| policy:pradhan-mantri-suraksha-bima-yojana-pmsby-1-443784640034 | policy | 1.0 | policy_scope_and_identity_review |
| policy:protector-rider-sep-2021-706687369885 | policy | 1.0 | possible_rider_or_addendum |
| policy:revisedproductlist-26-06-2026-931240427032 | policy | 1.0 | policy_scope_and_identity_review |
| policy:sarv-suraksha-plus-group-pw-101464007196 | policy | 1.0 | possible_group_policy |
| policy:stay-fit-to-benefit-454777783564 | policy | 1.0 | policy_scope_and_identity_review |
| policy:surrogacy-and-oocyte-protect-6557763009 | policy | 1.0 | policy_scope_and_identity_review |
| policy:unlimited-restore-add-on-pwv01-273354371763 | policy | 1.0 | possible_rider_or_addendum |
| policy:wellness-corner-group-endorsement-wording-338234546768 | policy | 1.0 | possible_group_policy, possible_rider_or_addendum |
| policy:wellness-corner-endorsment-document-2-171897235418 | policy | 1.0 | policy_scope_and_identity_review |
| regulatory:5-master-circular-on-health-insurance-business-2024 | regulatory | 1.0 | regulatory_scope_review |
| regulatory:consolidated-health-insurance-regulations-2016-with-amendments | regulatory | 1.0 | regulatory_scope_review |
| regulatory:irdai-insurance-products-regulations-2024 | regulatory | 1.0 | regulatory_scope_review |
| regulatory:irdai-protection-of-policyholder-s-interests-operations-and-allied-matters-of-insurers-regulations-2024 | regulatory | 1.0 | regulatory_scope_review, scanned_or_text_layer_review_required |
| regulatory:irdai-third-party-administrators-health-services-regulations-2016-amended-up-to-30-07-2026 | regulatory | 1.0 | regulatory_scope_review |
| regulatory:master-circular-on-protection-of-policyholders-interests-2024 | regulatory | 1.0 | regulatory_scope_review, scanned_or_text_layer_review_required |
