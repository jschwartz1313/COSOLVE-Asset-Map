#!/usr/bin/env bash
set -euo pipefail

# Run only after the build succeeds, before serving the new application.
# Production reads these simple commands with apply_release_steps to reuse one Django process.
python manage.py migrate --noinput
python manage.py setup_staff_roles
python manage.py seed_real_data --add-missing
python manage.py seed_real_data --add-missing --catalog data/asset_expansion_2026_12_04_civil.json
python manage.py seed_real_data --add-missing --catalog data/asset_expansion_2026_12_06_civil.json
python manage.py seed_real_data --add-missing --catalog data/asset_expansion_2026_12_06_test_facilities.json
python manage.py apply_catalog_corrections
python manage.py apply_catalog_corrections --corrections data/asset_corrections_2026_09_06.json
python manage.py apply_catalog_corrections --corrections data/airport_website_corrections_2026_09_06.json
python manage.py apply_catalog_corrections --corrections data/airport_website_corrections_2026_09_15.json
python manage.py apply_catalog_corrections --corrections data/profile_improvements_2026_09_06.json
python manage.py apply_catalog_corrections --corrections data/capability_profiles_2026_09_07.json
python manage.py apply_catalog_corrections --corrections data/airport_display_names_2026_09_07.json
python manage.py fill_airport_display_names
python manage.py apply_catalog_corrections --corrections data/asset_corrections_2026_09_16.json
python manage.py apply_catalog_corrections --corrections data/asset_website_corrections_2026_09_24.json
python manage.py apply_catalog_corrections --corrections data/capability_profiles_2026_09_29.json
python manage.py apply_catalog_corrections --corrections data/aerospace_report_corrections_2026_09_29.json
python manage.py apply_catalog_corrections --corrections data/maap_profile_corrections_2026_10_02.json
python manage.py apply_catalog_corrections --corrections data/asset_website_corrections_2026_10_06.json
python manage.py apply_catalog_corrections --corrections data/escc_grant_correction_2026_10_06.json
python manage.py apply_catalog_corrections --corrections data/faa_baa_corrections_2026_10_09.json
python manage.py apply_catalog_corrections --corrections data/orange_contact_correction_2026_10_20.json
python manage.py apply_catalog_corrections --corrections data/asset_corrections_2026_10_20.json
python manage.py apply_catalog_corrections --corrections data/asset_reference_corrections_2026_10_21.json
python manage.py apply_vipc_portfolio
python manage.py apply_catalog_corrections --corrections data/asset_reference_profiles_2026_11_02.json
python manage.py apply_catalog_corrections --corrections data/test_site_criteria_2026_11_03.json
python manage.py apply_catalog_corrections --corrections data/decision_profiles_2026_11_05.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_11_06.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_11_10.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_11_10_followup.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_12_03.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_12_03_followup.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_12_04.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_12_04_uas_followup.json
python manage.py apply_catalog_corrections --corrections data/facility_profiles_2026_12_04_round3.json
python manage.py apply_catalog_corrections --corrections data/university_identity_2026_12_01.json
python manage.py enrich_asset_profiles --guarded-corrections data/faa_baa_corrections_2026_10_09.json
python manage.py apply_catalog_reviews
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_08_24.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_08_24_expansion.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_08_24_locations.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_08_25_hampton_roads.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_08_30_manufacturing.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_09_04.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_09_16.json
python manage.py apply_source_audit
python manage.py apply_source_audit --path data/source_audit_2026_10_06.json
python manage.py apply_source_audit --path data/source_audit_2026_10_13.json
python manage.py seed_manufacturing_fit --apply --add-missing-sources
python manage.py seed_peer_states --apply
python manage.py correct_peer_websites --apply
python manage.py enrich_peer_profiles --apply
python manage.py enrich_peer_profiles --apply --profiles data/multistate/uas_profiles_2026_12_04.json
python manage.py enrich_peer_profiles --apply --profiles data/multistate/uas_profiles_2026_12_04_round3.json
python manage.py classify_companies --apply
python manage.py apply_catalog_corrections --corrections data/education_program_corrections_2026_12_01.json
python manage.py consolidate_catalog_profiles
python manage.py apply_catalog_corrections --corrections data/asset_corrections_2026_12_10.json
python manage.py apply_catalog_corrections --corrections data/xelevate_range_corrections_2026_12_10.json
python manage.py seed_profile_photos --apply
python manage.py scan_asset_duplicates
python manage.py populate_history --auto --batchsize 500
python manage.py apply_catalog_corrections --corrections data/virginia_contacts_and_labs_2026_12_10.json
python manage.py seed_manufacturing_fit --seed data/manufacturing_fit_2026_12_10.json --apply --add-missing-sources
python manage.py apply_catalog_corrections --corrections data/virginia_catalog_scope_2026_12_10.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batch_01_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_02_04_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_05_07_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_08_10_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batch_11_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_12_14_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_15_17_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_18_20_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_21_23_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_catalog_owner_decisions_2026_12_11.json
python manage.py apply_catalog_reviews --reviews data/asset_editorial_reviews_2026_12_11_fredericksburg.json
python manage.py consolidate_catalog_profiles --after-corrections
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batch_21_23_followup_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_24_26_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_27_29_2026_12_11.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_30_32_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_33_35_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_36_38_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_39_41_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_42_44_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_45_47_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batches_48_49_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_review_resolutions_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batch_decision_followup_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_acceptance_batch_render_alignment_2026_12_12.json
python manage.py apply_catalog_corrections --corrections data/virginia_profile_consistency_2026_12_13.json
python manage.py apply_catalog_corrections --corrections data/virginia_activity_evidence_2026_12_13.json
python manage.py apply_catalog_corrections --corrections data/virginia_contact_followup_2026_12_13.json
python manage.py apply_catalog_corrections --corrections data/virginia_reference_repairs_2026_12_13.json
python manage.py apply_catalog_corrections --corrections data/virginia_contact_sources_2026_12_14.json
python manage.py apply_catalog_corrections --corrections data/virginia_activity_contacts_locations_2026_12_14.json
python manage.py apply_catalog_corrections --corrections data/virginia_profile_evidence_followup_2026_12_14.json
python manage.py apply_catalog_corrections --corrections data/virginia_airport_contacts_2026_12_25.json
python manage.py seed_real_data --add-missing --catalog data/asset_expansion_2026_12_26.json
python manage.py seed_manufacturing_fit --seed data/manufacturing_fit_2026_12_26.json --apply
python manage.py apply_catalog_corrections --corrections data/virginia_longbow_website_2026_12_26.json
python manage.py ensure_admin_user --skip-recovery
