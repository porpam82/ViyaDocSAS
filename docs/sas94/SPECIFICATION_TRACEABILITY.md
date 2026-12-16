# SAS 9.4 specification-to-test traceability

This matrix recovers the existing specification; it does not replace it. The [complete JSON matrix](SPECIFICATION_TRACEABILITY.json) records each requirement, all literal template fields, authoritative sources, Collector/parser implementations, normalization, Word mapping, expected formatting and exact behavioral test selectors.

Recovered existing docs/sas94/REPORT_RULES.md index, its section documents, original executable template contract, and explicit owner correction and complete-cover-catalogue amendments dated 2026-12-11. The permanent V8 owner amendment of 16 December 2026 supersedes mixed-environment licensing.

Coverage: **307 literal template fields**, **11 chapters**, **63 requirements** and **925 behavioral test selectors**. Repeated server/licence fields are assigned exactly once; runtime host counts are not limited by template slots.

## Recovered approval boundaries

- REMAINING_SECTIONS.md records source-backed later-section drafts; complete historical owner approval is not recoverable. Specific later owner amendments remain authoritative.
- A synthetic passing gate does not approve real environment completeness, final PDF appearance, or host-image identity; those acceptance records remain private.

## Executable release gate

Run from the project root, using the installed development dependencies:

```sh
ulimit -c 0
python scripts/specification_regression.py --output /absolute/private/path/specification-regression
```

The default runs the complete existing non-browser pytest suite. `--requirements-only` runs the linked behavioral tests for focused iteration. Both produce `regression.xml` and `specification-results.json`, which provide the execution status per requirement. The matrix is a coverage definition; it does not claim that a test was executed or passed.

Every linked selector must execute at least one passing case and no failures. Wholly skipped/missing selectors fail. Every selector attached to an owner-mandated scenario, including offline acceptance, must run all cases without skips; only explicitly non-scenario portability variants may skip while another variant passes. Full suite failures also block. The historical original_lab_templates service check remains in the full suite as optional private validation; CI does not require its private files. Mandatory service behavior is covered by synthetic direct-call, dormant/reference and systemd fixtures. Mandatory service lexical portability includes system AWK, GNU AWK POSIX mode and BusyBox AWK; CI installs these prerequisites, and an unavailable-engine skip in a mandatory selector blocks release validation.

The offline test requires Linux and bubblewrap and runs real CLI and authenticated background web workflows in a separate network namespace with no AI credentials. A missing prerequisite blocks release validation instead of silently counting the skip as acceptance. CI uses only synthetic fixtures and does not upload reports, collection archives or private acceptance artifacts.

The structural matrix tests detect missing/duplicate field assignments, nonexistent source/test links and removed mandatory scenarios. They supplement the listed behavioral tests and are not behavioral proof.

## Requirement index

| Requirement | Report section | Template fields | Source specification | Implementation | Behavioral tests |
|---|---|---:|---|---|---|
| S94-COVER | Cover | 5 | [COVER](COVER.md), [PAGE_09](PAGE_09.md) | [cover](../../app/platforms/sas94/cover.py) | [test_sas94_branding_deployment](../../tests/test_sas94_branding_deployment.py), [test_sas94_cover](../../tests/test_sas94_cover.py), [test_sas94_cover_catalogue](../../tests/test_sas94_cover_catalogue.py), [test_sas94_cover_independent_review](../../tests/test_sas94_cover_independent_review.py), [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_foundation_licence_discovery](../../tests/test_sas94_foundation_licence_discovery.py), [test_sas94_functional_review](../../tests/test_sas94_functional_review.py), [test_sas94_setinit_products](../../tests/test_sas94_setinit_products.py), [test_sas94_supplied_license_adapter](../../tests/test_sas94_supplied_license_adapter.py) (46) |
| S94-01 | 1 Document History | 11 | [PAGE_06](PAGE_06.md) | [report_metadata](../../app/platforms/sas94/report_metadata.py) | [test_sas94_document_history](../../tests/test_sas94_document_history.py) (7) |
| S94-02 | 2 Software Order Information | 11 | [SOFTWARE_ORDER](SOFTWARE_ORDER.md), [PAGE_09](PAGE_09.md) | [software_order](../../app/platforms/sas94/software_order.py) | [test_final_software_order_review](../../tests/test_final_software_order_review.py), [test_sas94_automatic_resources](../../tests/test_sas94_automatic_resources.py), [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_private_order](../../tests/test_sas94_private_order.py), [test_sas94_software_order](../../tests/test_sas94_software_order.py) (25) |
| S94-03-ENGAGEMENT | 3 Engagement Summary | 12 | [PAGE_08](PAGE_08.md) | [engagement](../../app/platforms/sas94/engagement.py) | [test_sas94_engagement](../../tests/test_sas94_engagement.py), [test_sas94_installation](../../tests/test_sas94_installation.py) (19) |
| S94-03-LICENSING | 3.3.1 Licensed Software Components | 15 | [PAGE_09](PAGE_09.md) | [licensing](../../app/platforms/sas94/licensing.py) | [test_sas94_commercial_sources](../../tests/test_sas94_commercial_sources.py), [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_licensing](../../tests/test_sas94_licensing.py), [test_sas94_renewal_letters](../../tests/test_sas94_renewal_letters.py), [test_sas94_setinit_products](../../tests/test_sas94_setinit_products.py) (33) |
| S94-03-ARCHITECTURE | 3.4 Deployed Physical Architecture | 10 | [PAGE_10](PAGE_10.md) | [architecture](../../app/platforms/sas94/architecture.py) | [test_sas94_architecture](../../tests/test_sas94_architecture.py), [test_sas94_functional_review](../../tests/test_sas94_functional_review.py), [test_sas94_multihost_word](../../tests/test_sas94_multihost_word.py) (14) |
| S94-03-INSTALLATION | 3.5 Installation Distribution | 16 | [PAGE_11](PAGE_11.md), [PAGE_09](PAGE_09.md) | [installation_distribution](../../app/platforms/sas94/installation_distribution.py) | [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_highlight_range_review](../../tests/test_sas94_highlight_range_review.py), [test_sas94_installation_distribution](../../tests/test_sas94_installation_distribution.py), [test_sas94_owner_sections](../../tests/test_sas94_owner_sections.py) (17) |
| S94-04-SUMMARY | 4.n.1 General Summary | 71 | [GENERAL_SUMMARY](GENERAL_SUMMARY.md), [PAGE_09](PAGE_09.md) | [general_summary](../../app/platforms/sas94/general_summary.py) | [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_general_summary](../../tests/test_sas94_general_summary.py) (17) |
| S94-04-FOLDERS | 4.n.2 SAS Product Bundle installation folders | 10 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_current_registry_details](../../tests/test_sas94_current_registry_details.py), [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py), [test_sas94_product_folder_review](../../tests/test_sas94_product_folder_review.py) (23) |
| S94-04-HOTFIXES | 4.n.3 SAS Product Hot Fixes installed | 7 | [HOTFIXES](HOTFIXES.md) | [hotfixes](../../app/platforms/sas94/hotfixes.py) | [test_sas94_generated_registry_hotfixes](../../tests/test_sas94_generated_registry_hotfixes.py), [test_sas94_hotfixes](../../tests/test_sas94_hotfixes.py) (10) |
| S94-04-CONFIG | 4.n.4 Key Configuration Files | 42 | [KEY_CONFIGURATION](KEY_CONFIGURATION.md) | [key_configuration](../../app/platforms/sas94/key_configuration.py) | [test_sas94_configuration_evidence_contract](../../tests/test_sas94_configuration_evidence_contract.py), [test_sas94_generation_indexes](../../tests/test_sas94_generation_indexes.py), [test_sas94_key_configuration](../../tests/test_sas94_key_configuration.py) (18) |
| S94-04-REPOSITORIES | 4.n.5 SAS Product Repositories | 6 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_generation_indexes](../../tests/test_sas94_generation_indexes.py), [test_sas94_product_repositories](../../tests/test_sas94_product_repositories.py), [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py), [test_sas94_repository_markdown_provenance](../../tests/test_sas94_repository_markdown_provenance.py) (33) |
| S94-04-LOGS | 4.n.6 Location of SAS log files | 8 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_independent_permanent_review](../../tests/test_independent_permanent_review.py), [test_sas94_data_server_reporting](../../tests/test_sas94_data_server_reporting.py), [test_sas94_generation_indexes](../../tests/test_sas94_generation_indexes.py), [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py), [test_sas94_log_filename_classification](../../tests/test_sas94_log_filename_classification.py), [test_sas94_log_locations](../../tests/test_sas94_log_locations.py) (43) |
| S94-04-PORTS | 4.n.7 SAS Product port assignments | 8 | [PORT_ASSIGNMENTS](PORT_ASSIGNMENTS.md) | [port_rules](../../app/platforms/sas94/port_rules.py) | [test_sas94_port_assignments](../../tests/test_sas94_port_assignments.py) (8) |
| S94-04-WEBAPPS | 4.n.8 SAS Applications by Web Application Server | 6 | [WEB_APPLICATION_ASSIGNMENTS](WEB_APPLICATION_ASSIGNMENTS.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_web_application_names](../../tests/test_sas94_web_application_names.py), [test_sas94_web_product_logs](../../tests/test_sas94_web_product_logs.py) (8) |
| S94-04-CUSTOM | 4.n.9 Custom Configuration | 20 | [CUSTOM_CONFIGURATION](CUSTOM_CONFIGURATION.md) | [custom_configuration](../../app/platforms/sas94/custom_configuration.py) | [test_sas94_custom_configuration](../../tests/test_sas94_custom_configuration.py), [test_sas94_custom_configuration_snapshot_scope](../../tests/test_sas94_custom_configuration_snapshot_scope.py), [test_sas94_functional_review](../../tests/test_sas94_functional_review.py), [test_sas94_highlight_range_review](../../tests/test_sas94_highlight_range_review.py) (29) |
| S94-04-SERVICES | 4.n.10 Services Created | 20 | [SERVICE_CREATED](SERVICE_CREATED.md) | [service_configuration](../../app/platforms/sas94/service_configuration.py) | [test_sas94_service_configuration](../../tests/test_sas94_service_configuration.py), [test_sas94_service_details](../../tests/test_sas94_service_details.py), [test_sas94_service_order](../../tests/test_sas94_service_order.py), [test_sas94_service_source_effects](../../tests/test_sas94_service_source_effects.py), [test_sas94_service_usage_projection](../../tests/test_sas94_service_usage_projection.py), [test_sas94_word_v3](../../tests/test_sas94_word_v3.py) (21) |
| S94-SERVICE-QUALITY | 4.n.10 Services Created / quality correction | 0 | [SERVICE_CREATED](SERVICE_CREATED.md), [PRODUCT_NAMES](PRODUCT_NAMES.md) | [service_configuration](../../app/platforms/sas94/service_configuration.py) | [test_sas94_catalog_coverage](../../tests/test_sas94_catalog_coverage.py), [test_sas94_required_values](../../tests/test_sas94_required_values.py), [test_sas94_service_atypical_effects](../../tests/test_sas94_service_atypical_effects.py), [test_sas94_service_collector_roundtrip](../../tests/test_sas94_service_collector_roundtrip.py), [test_sas94_service_coverage_document](../../tests/test_sas94_service_coverage_document.py), [test_sas94_service_delegate_collection](../../tests/test_sas94_service_delegate_collection.py), [test_sas94_service_delegate_resolution](../../tests/test_sas94_service_delegate_resolution.py), [test_sas94_service_flow](../../tests/test_sas94_service_flow.py), [test_sas94_service_guard_observations](../../tests/test_sas94_service_guard_observations.py), [test_sas94_service_instances](../../tests/test_sas94_service_instances.py), [test_sas94_service_membership_review](../../tests/test_sas94_service_membership_review.py), [test_sas94_service_olap_collection](../../tests/test_sas94_service_olap_collection.py), [test_sas94_service_operand_lexing](../../tests/test_sas94_service_operand_lexing.py), [test_sas94_service_operand_precedence](../../tests/test_sas94_service_operand_precedence.py), [test_sas94_service_pid_filename](../../tests/test_sas94_service_pid_filename.py), [test_sas94_service_pid_shapes](../../tests/test_sas94_service_pid_shapes.py), [test_sas94_service_platform_choice](../../tests/test_sas94_service_platform_choice.py), [test_sas94_service_presentation](../../tests/test_sas94_service_presentation.py), [test_sas94_service_projection_package](../../tests/test_sas94_service_projection_package.py), [test_sas94_service_quality](../../tests/test_sas94_service_quality.py), [test_sas94_service_readonly_effects](../../tests/test_sas94_service_readonly_effects.py), [test_sas94_service_runtime](../../tests/test_sas94_service_runtime.py), [test_sas94_service_source_effects](../../tests/test_sas94_service_source_effects.py), [test_sas94_service_startup_success](../../tests/test_sas94_service_startup_success.py), [test_sas94_service_status_probes](../../tests/test_sas94_service_status_probes.py), [test_sas94_service_usage_projection](../../tests/test_sas94_service_usage_projection.py), [test_sas94_startup_projection](../../tests/test_sas94_startup_projection.py), [test_sas94_startup_reference](../../tests/test_sas94_startup_reference.py) (190) |
| S94-05 | 5.1 SAS Libraries | 3 | [LIBRARIES](LIBRARIES.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_library_evidence_review](../../tests/test_sas94_library_evidence_review.py), [test_sas94_library_locations](../../tests/test_sas94_library_locations.py), [test_sas94_remaining_sections](../../tests/test_sas94_remaining_sections.py) (29) |
| S94-06-USERS | 6.1 User IDs assigned to SAS Products | 2 | [USER_IDS](USER_IDS.md) | [account_rules](../../app/platforms/sas94/account_rules.py) | [test_sas94_account_rules](../../tests/test_sas94_account_rules.py), [test_sas94_functional_review](../../tests/test_sas94_functional_review.py) (7) |
| S94-06-GROUPS | 6.2 Groups Created | 2 | [GROUPS_CREATED](GROUPS_CREATED.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_groups](../../tests/test_sas94_groups.py), [test_sas94_os_groups](../../tests/test_sas94_os_groups.py), [test_sas94_renewal_letters](../../tests/test_sas94_renewal_letters.py) (10) |
| S94-07 | 7.1 SAS Visual Analytics | 9 | [SOLUTION_CONFIGURATION](SOLUTION_CONFIGURATION.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_lasr_capture_scope](../../tests/test_sas94_lasr_capture_scope.py), [test_sas94_remaining_sections](../../tests/test_sas94_remaining_sections.py), [test_sas94_solution_configuration](../../tests/test_sas94_solution_configuration.py) (22) |
| S94-08 | 8 Load Balancing | 5 | [LOAD_BALANCING](LOAD_BALANCING.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_load_balancing](../../tests/test_sas94_load_balancing.py) (6) |
| S94-09 | 9 SAS Product URLs | 2 | [PRODUCT_URLS](PRODUCT_URLS.md) | [product_urls](../../app/platforms/sas94/product_urls.py) | [test_sas94_product_urls](../../tests/test_sas94_product_urls.py), [test_sas94_url_audience](../../tests/test_sas94_url_audience.py), [test_sas94_url_owner_labels](../../tests/test_sas94_url_owner_labels.py), [test_sas94_url_quality](../../tests/test_sas94_url_quality.py), [test_sas94_verified_url_aliases](../../tests/test_sas94_verified_url_aliases.py) (34) |
| S94-10 | 10 Backing up SAS 9.4 content | 3 | [BACKUP](BACKUP.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_backup_root_discovery](../../tests/test_sas94_backup_root_discovery.py), [test_sas94_deployment_backup](../../tests/test_sas94_deployment_backup.py), [test_sas94_remaining_sections](../../tests/test_sas94_remaining_sections.py), [test_sas94_scoped_xml](../../tests/test_sas94_scoped_xml.py) (41) |
| S94-11 | 11 Additional Support and SAS Training | 3 | [ADDITIONAL_SUPPORT](ADDITIONAL_SUPPORT.md), [PAGE_09](PAGE_09.md) | [remaining_data](../../app/platforms/sas94/remaining_data.py) | [test_sas94_environment_licences](../../tests/test_sas94_environment_licences.py), [test_sas94_highlight_range_review](../../tests/test_sas94_highlight_range_review.py), [test_sas94_remaining_sections](../../tests/test_sas94_remaining_sections.py) (14) |
| S94-SCENARIO-FOLDERS-01 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-FOLDERS-02 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-FOLDERS-03 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-FOLDERS-04 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-FOLDERS-05 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-FOLDERS-06 | 4.n.2 | 0 | [PRODUCT_FOLDERS](PRODUCT_FOLDERS.md) | [product_folders](../../app/platforms/sas94/product_folders.py) | [test_sas94_product_folder_contract](../../tests/test_sas94_product_folder_contract.py) (1) |
| S94-SCENARIO-CONFIG-01 | 4.n.4 | 0 | [KEY_CONFIGURATION](KEY_CONFIGURATION.md) | [key_configuration](../../app/platforms/sas94/key_configuration.py) | [test_sas94_configuration_evidence_contract](../../tests/test_sas94_configuration_evidence_contract.py) (1) |
| S94-SCENARIO-CONFIG-02 | 4.n.4 | 0 | [KEY_CONFIGURATION](KEY_CONFIGURATION.md) | [key_configuration](../../app/platforms/sas94/key_configuration.py) | [test_sas94_configuration_evidence_contract](../../tests/test_sas94_configuration_evidence_contract.py) (1) |
| S94-SCENARIO-CONFIG-03 | 4.n.4 | 0 | [KEY_CONFIGURATION](KEY_CONFIGURATION.md) | [key_configuration](../../app/platforms/sas94/key_configuration.py) | [test_sas94_configuration_evidence_contract](../../tests/test_sas94_configuration_evidence_contract.py) (1) |
| S94-SCENARIO-CONFIG-04 | 4.n.4 | 0 | [KEY_CONFIGURATION](KEY_CONFIGURATION.md) | [key_configuration](../../app/platforms/sas94/key_configuration.py) | [test_sas94_configuration_evidence_contract](../../tests/test_sas94_configuration_evidence_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-01 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-02 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-03 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-04 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-05 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-06 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py) (1) |
| S94-SCENARIO-REPOSITORY-07 | 4.n.5 | 0 | [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [product_repositories](../../app/platforms/sas94/product_repositories.py) | [test_sas94_repository_location_contract](../../tests/test_sas94_repository_location_contract.py), [test_sas94_repository_markdown_provenance](../../tests/test_sas94_repository_markdown_provenance.py) (9) |
| S94-SCENARIO-LOG-01 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-02 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-03 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-04 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-05 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-06 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-07 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-08 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_destination_contract](../../tests/test_sas94_log_destination_contract.py) (1) |
| S94-SCENARIO-LOG-09 | 4.n.6 | 0 | [LOG_LOCATIONS](LOG_LOCATIONS.md) | [log_locations](../../app/platforms/sas94/log_locations.py) | [test_sas94_log_filename_classification](../../tests/test_sas94_log_filename_classification.py) (6) |
| S94-SECURITY | Whole DOCX and processing | 0 | [DOCUMENT_VALIDATION](DOCUMENT_VALIDATION.md), [SHELL_FILE_INVENTORY](SHELL_FILE_INVENTORY.md) | [jobs](../../app/jobs.py) | [test_confidentiality_policy](../../tests/test_confidentiality_policy.py), [test_independent_permanent_review](../../tests/test_independent_permanent_review.py), [test_job_failure_codes](../../tests/test_job_failure_codes.py), [test_private_execution_contract](../../tests/test_private_execution_contract.py), [test_sas94_catalog_coverage](../../tests/test_sas94_catalog_coverage.py), [test_sas94_deployment_backup](../../tests/test_sas94_deployment_backup.py), [test_sas94_document_validation](../../tests/test_sas94_document_validation.py), [test_sas94_original_byte_guard](../../tests/test_sas94_original_byte_guard.py), [test_sas94_private_order](../../tests/test_sas94_private_order.py), [test_sas94_service_source_effects](../../tests/test_sas94_service_source_effects.py) (43) |
| S94-DOCX-GATE | Whole DOCX / all 11 chapters | 0 | [DOCUMENT_VALIDATION](DOCUMENT_VALIDATION.md) | [jobs](../../app/jobs.py) | [test_job_failure_codes](../../tests/test_job_failure_codes.py), [test_sas94_cover_catalogue](../../tests/test_sas94_cover_catalogue.py), [test_sas94_cover_independent_review](../../tests/test_sas94_cover_independent_review.py), [test_sas94_document_validation](../../tests/test_sas94_document_validation.py), [test_sas94_highlight_range_review](../../tests/test_sas94_highlight_range_review.py), [test_sas94_service_coverage_document](../../tests/test_sas94_service_coverage_document.py), [test_sas94_toc](../../tests/test_sas94_toc.py), [test_sas94_word_integrity](../../tests/test_sas94_word_integrity.py) (55) |
| S94-IDENTITY | All machine labels / architecture | 0 | [HOST_IDENTITY](HOST_IDENTITY.md) | [host_identity](../../app/platforms/sas94/host_identity.py) | [test_sas94_host_identity](../../tests/test_sas94_host_identity.py) (10) |
| S94-NO-AI | CLI, web, diagrams, report runtime | 0 | [COLLECTION_WORKFLOW](COLLECTION_WORKFLOW.md), [AI_INDEPENDENT_RUNTIME](../../docs/AI_INDEPENDENT_RUNTIME.md) | [processing](../../app/platforms/sas94/processing.py) | [test_ai_runtime_independence](../../tests/test_ai_runtime_independence.py) (5) |
| S94-SHARED | Collector upload / CLI and web | 0 | [COLLECTION_WORKFLOW](COLLECTION_WORKFLOW.md), [deployment-runbook](../../docs/implementation/deployment-runbook.md), [PRODUCT_REPOSITORIES](PRODUCT_REPOSITORIES.md) | [jobs](../../app/jobs.py) | [test_f3_independent](../../tests/test_f3_independent.py), [test_final_cross_platform_review](../../tests/test_final_cross_platform_review.py), [test_independent_permanent_review](../../tests/test_independent_permanent_review.py), [test_job_failure_codes](../../tests/test_job_failure_codes.py), [test_json_storage](../../tests/test_json_storage.py), [test_json_storage_buffering](../../tests/test_json_storage_buffering.py), [test_sas94_capture_scope](../../tests/test_sas94_capture_scope.py), [test_sas94_generation_indexes](../../tests/test_sas94_generation_indexes.py), [test_sas94_normalized_storage](../../tests/test_sas94_normalized_storage.py), [test_sas94_product_folder_review](../../tests/test_sas94_product_folder_review.py), [test_sas94_repository_markdown_provenance](../../tests/test_sas94_repository_markdown_provenance.py), [test_sas94_review_visibility](../../tests/test_sas94_review_visibility.py), [test_shared_processing_contract](../../tests/test_shared_processing_contract.py) (74) |
| S94-ARCHIVES | Normal archive workflow | 0 | [COLLECTION_WORKFLOW](COLLECTION_WORKFLOW.md) | [shell_collection](../../app/platforms/sas94/shell_collection.py) | [test_sas94_original_import](../../tests/test_sas94_original_import.py), [test_sas94_upload_archives](../../tests/test_sas94_upload_archives.py), [test_web_platforms](../../tests/test_web_platforms.py) (8) |
| S94-TOPOLOGIES | Single / Multi-Tier / Grid | 0 | [COLLECTION_WORKFLOW](COLLECTION_WORKFLOW.md) | [architecture](../../app/platforms/sas94/architecture.py) | [test_sas94_multihost_word](../../tests/test_sas94_multihost_word.py), [test_web_platforms](../../tests/test_web_platforms.py) (9) |
| S94-COLLECTOR | Collection completeness/minimization | 0 | [COLLECTION_CONTENT_VALIDATION](COLLECTION_CONTENT_VALIDATION.md) | [shell_collection](../../app/platforms/sas94/shell_collection.py) | [test_sas94_collection_diagnostics](../../tests/test_sas94_collection_diagnostics.py), [test_sas94_data_servers](../../tests/test_sas94_data_servers.py), [test_sas94_default_safe_collection](../../tests/test_sas94_default_safe_collection.py), [test_sas94_discovery_cost](../../tests/test_sas94_discovery_cost.py), [test_sas94_distribution_boundaries](../../tests/test_sas94_distribution_boundaries.py), [test_sas94_native_discovery](../../tests/test_sas94_native_discovery.py), [test_sas94_nonxml_reference_collection](../../tests/test_sas94_nonxml_reference_collection.py), [test_sas94_observed_log_directories](../../tests/test_sas94_observed_log_directories.py), [test_sas94_original_export](../../tests/test_sas94_original_export.py), [test_sas94_original_import](../../tests/test_sas94_original_import.py), [test_sas94_private_execution_audit](../../tests/test_sas94_private_execution_audit.py), [test_sas94_raw_capture](../../tests/test_sas94_raw_capture.py), [test_sas94_report_scope](../../tests/test_sas94_report_scope.py), [test_sas94_shell_entry](../../tests/test_sas94_shell_entry.py), [test_sas94_simplified_invocation](../../tests/test_sas94_simplified_invocation.py), [test_sas94_xml_reference_collection](../../tests/test_sas94_xml_reference_collection.py) (38) |
| S94-RELEASE-GATE | Release regression gate | 0 | [DOCUMENT_VALIDATION](DOCUMENT_VALIDATION.md) | [specification_regression](../../scripts/specification_regression.py) | [test_specification_traceability](../../tests/test_specification_traceability.py) (17) |
| S94-DOCX-INTEGRITY-P0 | Whole DOCX / SAS 9.4 and Viya / publication | 0 | [DOCX_INTEGRITY](DOCX_INTEGRITY.md), [SESSION_RECOVERY_2026-11-13](SESSION_RECOVERY_2026-11-13.md), [SERVICE_CREATED](SERVICE_CREATED.md) | [integrity](../../app/documents/integrity.py) | [test_docx_integrity_gate](../../tests/test_docx_integrity_gate.py), [test_docx_publication_integrity](../../tests/test_docx_publication_integrity.py), [test_docx_row_flag_integrity](../../tests/test_docx_row_flag_integrity.py), [test_docx_table_property_integrity](../../tests/test_docx_table_property_integrity.py), [test_sas94_document_validation](../../tests/test_sas94_document_validation.py), [test_sas94_repository_markdown_provenance](../../tests/test_sas94_repository_markdown_provenance.py), [test_sas94_service_presentation](../../tests/test_sas94_service_presentation.py), [test_sas94_toc](../../tests/test_sas94_toc.py), [test_sas94_word_integrity](../../tests/test_sas94_word_integrity.py), [test_sas94_word_review](../../tests/test_sas94_word_review.py), [test_web_platforms](../../tests/test_web_platforms.py) (50) |
| S94-PRODUCT-NAMES | Shared product labels / installation, configuration, repositories, logs, Metadata and URLs | 0 | [PRODUCT_NAMES](PRODUCT_NAMES.md), [LOG_LOCATIONS](LOG_LOCATIONS.md), [SERVICE_CREATED](SERVICE_CREATED.md) | [product_names](../../app/platforms/sas94/product_names.py) | [test_sas94_product_names](../../tests/test_sas94_product_names.py), [test_sas94_service_presentation](../../tests/test_sas94_service_presentation.py), [test_sas94_verified_url_aliases](../../tests/test_sas94_verified_url_aliases.py) (22) |

## Mandatory scenario index

| Scenario | Requirement |
|---|---|
| cover.automatic_pagination | S94-COVER |
| cover.complete_catalogue | S94-COVER |
| cover.installed_sid_discovery | S94-COVER |
| cover.original_boundary | S94-COVER |
| cover.source_separation | S94-COVER |
| cover.supplied_licence_precedence | S94-COVER |
| cover.targeted_revision | S94-COVER |
| docx.review_highlight_preservation | S94-04-CUSTOM |
| manual.pending_service_row | S94-SERVICE-QUALITY |
| services.account_conflict | S94-SERVICE-QUALITY |
| services.actual_controller_precedence | S94-SERVICE-QUALITY |
| services.clean_fields | S94-SERVICE-QUALITY |
| services.controller_variable_mutation | S94-SERVICE-QUALITY |
| services.current_controller_scope | S94-SERVICE-QUALITY |
| services.delegate_capture_isolation | S94-SERVICE-QUALITY |
| services.delegate_path_observation | S94-SERVICE-QUALITY |
| services.direct_projection_effects | S94-SERVICE-QUALITY |
| services.disabled_branch | S94-SERVICE-QUALITY |
| services.docx_formatting | S94-SERVICE-QUALITY |
| services.effective_account | S94-SERVICE-QUALITY |
| services.else_branch | S94-SERVICE-QUALITY |
| services.executable_evidence | S94-SERVICE-QUALITY |
| services.field_evidence | S94-SERVICE-QUALITY |
| services.instance_enumeration | S94-SERVICE-QUALITY |
| services.instance_family_preservation | S94-SERVICE-QUALITY |
| services.instance_source_scope | S94-SERVICE-QUALITY |
| services.lexical_opaque_boundaries | S94-SERVICE-QUALITY |
| services.literal_command_help | S94-SERVICE-QUALITY |
| services.literal_dash_aliases | S94-SERVICE-QUALITY |
| services.literal_guard_observation | S94-SERVICE-QUALITY |
| services.negated_guard | S94-SERVICE-QUALITY |
| services.no_empty_docx_row | S94-SERVICE-QUALITY |
| services.no_execution | S94-SERVICE-QUALITY |
| services.opaque_nonselection_boundary | S94-SERVICE-QUALITY |
| services.optional_source_presence | S94-SERVICE-QUALITY |
| services.partial_dispatch_documentation | S94-SERVICE-QUALITY |
| services.pid_hostname_provenance | S94-SERVICE-QUALITY |
| services.pid_probe_scope | S94-SERVICE-QUALITY |
| services.pid_race | S94-SERVICE-QUALITY |
| services.public_operands | S94-SERVICE-QUALITY |
| services.readiness_docx | S94-SERVICE-QUALITY |
| services.readiness_inherited_mutation | S94-SERVICE-QUALITY |
| services.readiness_rejection | S94-SERVICE-QUALITY |
| services.readiness_success_path | S94-SERVICE-QUALITY |
| services.readiness_temporal_scope | S94-SERVICE-QUALITY |
| services.repeated_header_and_row_integrity | S94-SERVICE-QUALITY |
| services.runtime_capture_isolation | S94-SERVICE-QUALITY |
| services.runtime_docx | S94-SERVICE-QUALITY |
| services.runtime_projection_sources | S94-SERVICE-QUALITY |
| services.selected_delegate_branch | S94-SERVICE-QUALITY |
| services.service_context_names | S94-SERVICE-QUALITY |
| services.source_assessment_provenance | S94-SERVICE-QUALITY |
| services.source_capture_isolation | S94-SERVICE-QUALITY |
| services.source_complete_chain | S94-SERVICE-QUALITY |
| services.source_minimization | S94-SERVICE-QUALITY |
| services.source_mutation_rejection | S94-SERVICE-QUALITY |
| services.successful_start_path | S94-SERVICE-QUALITY |
| services.terminated_flow | S94-SERVICE-QUALITY |
| services.unknown_controller_effect | S94-SERVICE-QUALITY |
| services.unresolved_assignment_projection | S94-SERVICE-QUALITY |
| services.unsupported_usage | S94-SERVICE-QUALITY |
| services.vendor_control_collection | S94-SERVICE-QUALITY |
| services.visible_incomplete_inventory | S94-SERVICE-QUALITY |
| libraries.conflicting_member_evidence | S94-05 |
| libraries.partial_member_evidence | S94-05 |
| library.capture_isolation | S94-05 |
| library.collector_sources | S94-05 |
| library.configured_relative | S94-05 |
| library.connection | S94-05 |
| library.context_base | S94-05 |
| library.docx_formatting | S94-05 |
| library.multiple_locations | S94-05 |
| library.partial_base | S94-05 |
| library.shell_semantics | S94-05 |
| urls.component_aliases | S94-09 |
| urls.configured_validity | S94-09 |
| urls.docx_formatting | S94-09 |
| urls.explicit_root_endpoint | S94-09 |
| urls.independent_evidence | S94-09 |
| urls.origin_exclusion | S94-09 |
| urls.scoped_ownership | S94-09 |
| backup.common_local_separation | S94-10 |
| backup.confirmed_common_absence | S94-10 |
| backup.conflict | S94-10 |
| backup.docx_formatting | S94-10 |
| backup.explicit_retention | S94-10 |
| backup.failed_query_gap | S94-10 |
| backup.local_capture_isolation | S94-10 |
| backup.minimal_collection | S94-10 |
| backup.no_defaults | S94-10 |
| backup.original_mode_minimization | S94-10 |
| backup.owner_scope | S94-10 |
| backup.parent_root_discovery | S94-10 |
| inventory.verified | S94-SCENARIO-FOLDERS-01 |
| inventory.no_independent_directory | S94-SCENARIO-FOLDERS-02 |
| inventory.optional_missing | S94-SCENARIO-FOLDERS-02 |
| inventory.mandatory_missing | S94-SCENARIO-FOLDERS-03 |
| inventory.duplicate | S94-SCENARIO-FOLDERS-04 |
| inventory.different_paths | S94-SCENARIO-FOLDERS-05 |
| inventory.different_hosts | S94-SCENARIO-FOLDERS-06 |
| configuration.contents_excluded | S94-SCENARIO-CONFIG-01 |
| configuration.empty | S94-SCENARIO-CONFIG-01 |
| configuration.exists | S94-SCENARIO-CONFIG-01 |
| configuration.missing | S94-SCENARIO-CONFIG-02 |
| configuration.configured_unverified | S94-SCENARIO-CONFIG-03 |
| configuration.highlight | S94-SCENARIO-CONFIG-04 |
| configuration.multiple_contexts | S94-SCENARIO-CONFIG-04 |
| repository.absolute | S94-SCENARIO-REPOSITORY-01 |
| repository.relative_known_base | S94-SCENARIO-REPOSITORY-02 |
| repository.relative_unknown_base | S94-SCENARIO-REPOSITORY-03 |
| repository.optional_missing | S94-SCENARIO-REPOSITORY-04 |
| repository.mandatory_missing | S94-SCENARIO-REPOSITORY-05 |
| repository.duplicate | S94-SCENARIO-REPOSITORY-06 |
| repository.aggregate_source_provenance | S94-SCENARIO-REPOSITORY-07 |
| repository.diagnostics | S94-SCENARIO-REPOSITORY-07 |
| logging.absolute_directory | S94-SCENARIO-LOG-01 |
| logging.absolute_file | S94-SCENARIO-LOG-01 |
| logging.dynamic_filename | S94-SCENARIO-LOG-01 |
| logging.relative | S94-SCENARIO-LOG-02 |
| logging.variables | S94-SCENARIO-LOG-03 |
| logging.configuration_as_destination | S94-SCENARIO-LOG-04 |
| logging.diagnostics | S94-SCENARIO-LOG-04 |
| logging.filename_only | S94-SCENARIO-LOG-04 |
| logging.unresolved_directory | S94-SCENARIO-LOG-04 |
| logging.duplicate | S94-SCENARIO-LOG-05 |
| logging.same_destination_appenders | S94-SCENARIO-LOG-05 |
| logging.alternative_configuration | S94-SCENARIO-LOG-06 |
| logging.non_file_appender | S94-SCENARIO-LOG-07 |
| logging.component_attribution | S94-SCENARIO-LOG-08 |
| logging.filename_projection_docx | S94-SCENARIO-LOG-09 |
| logging.genuine_bin_destination | S94-SCENARIO-LOG-09 |
| logging.utility_filename_exclusion | S94-SCENARIO-LOG-09 |
| confidentiality.configuration | S94-SECURITY |
| confidentiality.diagnostics | S94-SECURITY |
| confidentiality.embedded_artifact | S94-SECURITY |
| confidentiality.password | S94-SECURITY |
| confidentiality.private_key | S94-SECURITY |
| confidentiality.token | S94-SECURITY |
| source_bytes.busybox_execution | S94-SECURITY |
| source_bytes.configuration_preservation | S94-SECURITY |
| source_bytes.configuration_rejection | S94-SECURITY |
| source_bytes.guard_failure_closed | S94-SECURITY |
| source_bytes.literal_filename | S94-SECURITY |
| source_bytes.results_preservation | S94-SECURITY |
| source_bytes.results_rejection | S94-SECURITY |
| source_bytes.xml_reference_rejection | S94-SECURITY |
| docx.automatic_gate | S94-DOCX-GATE |
| docx.exact_field_occurrence | S94-DOCX-GATE |
| docx.order | S94-DOCX-GATE |
| docx.provenance | S94-DOCX-GATE |
| docx.remaining_table_contracts | S94-DOCX-GATE |
| docx.review_highlight_preservation | S94-DOCX-GATE |
| docx.structure | S94-DOCX-GATE |
| identity.original_sources | S94-IDENTITY |
| runtime.cli_no_agents | S94-NO-AI |
| runtime.diagram_offline | S94-NO-AI |
| runtime.no_ai_credentials | S94-NO-AI |
| runtime.no_ai_services | S94-NO-AI |
| runtime.viya_preserved | S94-NO-AI |
| runtime.web_no_agents | S94-NO-AI |
| runtime.word_offline | S94-NO-AI |
| manual.optional_review | S94-SHARED |
| manual.pending_service_row | S94-SHARED |
| manual.readonly_identity_notes | S94-SHARED |
| runtime.cli_publication_provenance | S94-SHARED |
| runtime.cli_web_equivalence | S94-SHARED |
| runtime.repeatability | S94-SHARED |
| runtime.multiple_uploads | S94-ARCHIVES |
| runtime.native_archives | S94-ARCHIVES |
| topology.grid | S94-TOPOLOGIES |
| topology.multitier | S94-TOPOLOGIES |
| topology.single | S94-TOPOLOGIES |
| docx.atomic_publication | S94-DOCX-INTEGRITY-P0 |
| docx.concurrent_generation | S94-DOCX-INTEGRITY-P0 |
| docx.core_utc_seconds | S94-DOCX-INTEGRITY-P0 |
| docx.final_package_identity | S94-DOCX-INTEGRITY-P0 |
| docx.interrupted_generation | S94-DOCX-INTEGRITY-P0 |
| docx.package_integrity | S94-DOCX-INTEGRITY-P0 |
| docx.populated_viya_catalogue | S94-DOCX-INTEGRITY-P0 |
| docx.row_flag_enum | S94-DOCX-INTEGRITY-P0 |
| docx.settings_sequence | S94-DOCX-INTEGRITY-P0 |
| docx.shared_platform_gate | S94-DOCX-INTEGRITY-P0 |
| docx.table_border_margin_order | S94-DOCX-INTEGRITY-P0 |
| docx.targeted_revision_gate | S94-DOCX-INTEGRITY-P0 |
| product_names.canonical_aliases | S94-PRODUCT-NAMES |
| product_names.docx_labels | S94-PRODUCT-NAMES |
| product_names.licence_preserved | S94-PRODUCT-NAMES |
| product_names.unknown_preserved | S94-PRODUCT-NAMES |
| product_names.url_alias_dedup | S94-PRODUCT-NAMES |
| services.service_context_names | S94-PRODUCT-NAMES |

## Complete template field assignment

| Template field | Requirement |
|---|---|
| `backup.common_vault_location` | S94-10 |
| `backup.retention_days` | S94-10 |
| `backup.tool_version` | S94-10 |
| `cover.products[].name` | S94-COVER |
| `customer.logo` | S94-COVER |
| `customer.name` | S94-COVER |
| `deployment.architecture_diagram` | S94-03-ARCHITECTURE |
| `deployment.distribution_summary` | S94-03-ENGAGEMENT |
| `deployment.environment` | S94-COVER |
| `deployment.operating_systems` | S94-COVER |
| `deployment.topology` | S94-03-ARCHITECTURE |
| `document.author` | S94-01 |
| `document.date` | S94-01 |
| `document.distribution[].date` | S94-01 |
| `document.distribution[].recipient` | S94-01 |
| `document.distribution[].version` | S94-01 |
| `document.project_name` | S94-01 |
| `document.reviewers[].date` | S94-01 |
| `document.reviewers[].name` | S94-01 |
| `document.reviewers[].version` | S94-01 |
| `document.status` | S94-01 |
| `document.version` | S94-01 |
| `engagement.collaboration_and_migration` | S94-03-ENGAGEMENT |
| `engagement.customer_contacts[].name` | S94-03-ENGAGEMENT |
| `engagement.customer_contacts[].role` | S94-03-ENGAGEMENT |
| `engagement.dates` | S94-03-ENGAGEMENT |
| `engagement.deployment_summary` | S94-03-ENGAGEMENT |
| `engagement.installation_execution_summary` | S94-03-ENGAGEMENT |
| `engagement.knowledge_transfer` | S94-03-ENGAGEMENT |
| `engagement.preparation_summary` | S94-03-ENGAGEMENT |
| `engagement.sas_contacts[].name` | S94-03-ENGAGEMENT |
| `engagement.sas_contacts[].role` | S94-03-ENGAGEMENT |
| `engagement.scope` | S94-03-ENGAGEMENT |
| `groups[].name` | S94-06-GROUPS |
| `groups[].purpose` | S94-06-GROUPS |
| `identities[].sas_usage` | S94-06-USERS |
| `identities[].user_id` | S94-06-USERS |
| `libraries[].engine` | S94-05 |
| `libraries[].location_or_connection` | S94-05 |
| `libraries[].name` | S94-05 |
| `license_site_01.contracts_site_number` | S94-03-LICENSING |
| `license_site_01.expiration_date` | S94-03-LICENSING |
| `license_site_01.internal_reference` | S94-03-LICENSING |
| `license_site_01.operating_system` | S94-03-LICENSING |
| `license_site_01.products[].name` | S94-03-LICENSING |
| `license_site_01.site_name` | S94-03-LICENSING |
| `license_site_01.technical_support_site_number` | S94-03-LICENSING |
| `license_site_02.contracts_site_number` | S94-03-LICENSING |
| `license_site_02.expiration_date` | S94-03-LICENSING |
| `license_site_02.internal_reference` | S94-03-LICENSING |
| `license_site_02.operating_system` | S94-03-LICENSING |
| `license_site_02.products[].name` | S94-03-LICENSING |
| `license_site_02.site_name` | S94-03-LICENSING |
| `license_site_02.technical_support_site_number` | S94-03-LICENSING |
| `licensing.summary` | S94-03-LICENSING |
| `load_balancing[].host` | S94-08 |
| `load_balancing[].machine` | S94-08 |
| `load_balancing[].server_name` | S94-08 |
| `load_balancing[].server_type` | S94-08 |
| `load_balancing[].spawner` | S94-08 |
| `product_urls[].product` | S94-09 |
| `product_urls[].url` | S94-09 |
| `server_01.configuration_groups.group_01.files.item.path` | S94-04-CONFIG |
| `server_01.configuration_groups.group_01.files.item.product` | S94-04-CONFIG |
| `server_01.configuration_groups.group_01.name` | S94-04-CONFIG |
| `server_01.custom_configuration.item.change_text` | S94-04-CUSTOM |
| `server_01.custom_configuration.item.directory` | S94-04-CUSTOM |
| `server_01.custom_configuration.item.filename` | S94-04-CUSTOM |
| `server_01.custom_configuration.item.reason` | S94-04-CUSTOM |
| `server_01.custom_configuration.item.type` | S94-04-CUSTOM |
| `server_01.fqdn` | S94-03-ARCHITECTURE |
| `server_01.hotfixes.item.hotfix_numbers` | S94-04-HOTFIXES |
| `server_01.hotfixes.item.product` | S94-04-HOTFIXES |
| `server_01.installation.media_location` | S94-03-INSTALLATION |
| `server_01.installation.plan_file` | S94-03-INSTALLATION |
| `server_01.installation.sid_file` | S94-03-INSTALLATION |
| `server_01.installation_folders.item.installation_folder` | S94-04-FOLDERS |
| `server_01.installation_folders.item.product_bundle` | S94-04-FOLDERS |
| `server_01.installed_products.item.name` | S94-03-INSTALLATION |
| `server_01.logs.item.location` | S94-04-LOGS |
| `server_01.logs.item.product` | S94-04-LOGS |
| `server_01.ports.item.port_number` | S94-04-PORTS |
| `server_01.ports.item.product` | S94-04-PORTS |
| `server_01.repositories.item.location` | S94-04-REPOSITORIES |
| `server_01.repositories.item.product` | S94-04-REPOSITORIES |
| `server_01.role` | S94-03-ARCHITECTURE |
| `server_01.services.item.depends_on` | S94-04-SERVICES |
| `server_01.services.item.operands` | S94-04-SERVICES |
| `server_01.services.item.run_as` | S94-04-SERVICES |
| `server_01.services.item.script_location` | S94-04-SERVICES |
| `server_01.services.item.service_type` | S94-04-SERVICES |
| `server_01.summary.cpu_count` | S94-04-SUMMARY |
| `server_01.summary.disk_storage` | S94-04-SUMMARY |
| `server_01.summary.ip_addresses` | S94-04-SUMMARY |
| `server_01.summary.machine_name` | S94-04-SUMMARY |
| `server_01.summary.manufacturer_model` | S94-04-SUMMARY |
| `server_01.summary.memory_ram` | S94-04-SUMMARY |
| `server_01.summary.network_domain` | S94-04-SUMMARY |
| `server_01.summary.operating_system` | S94-04-SUMMARY |
| `server_01.summary.processor_speed` | S94-04-SUMMARY |
| `server_01.summary.sas_hotfix_directory` | S94-04-SUMMARY |
| `server_01.summary.sas_operating_system` | S94-04-SUMMARY |
| `server_01.summary.sas_order_description` | S94-04-SUMMARY |
| `server_01.summary.sas_order_numbers` | S94-04-SUMMARY |
| `server_01.summary.sas_release` | S94-04-SUMMARY |
| `server_01.summary.technical_support_site_numbers` | S94-04-SUMMARY |
| `server_01.summary.web_authentication_provider` | S94-04-SUMMARY |
| `server_01.web_applications.item.product` | S94-04-WEBAPPS |
| `server_01.web_applications.item.web_application_server` | S94-04-WEBAPPS |
| `server_02.configuration_groups.group_01.files.item.path` | S94-04-CONFIG |
| `server_02.configuration_groups.group_01.files.item.product` | S94-04-CONFIG |
| `server_02.configuration_groups.group_01.name` | S94-04-CONFIG |
| `server_02.configuration_groups.group_02.files.item.path` | S94-04-CONFIG |
| `server_02.configuration_groups.group_02.files.item.product` | S94-04-CONFIG |
| `server_02.configuration_groups.group_02.name` | S94-04-CONFIG |
| `server_02.custom_configuration.item.change_text` | S94-04-CUSTOM |
| `server_02.custom_configuration.item.directory` | S94-04-CUSTOM |
| `server_02.custom_configuration.item.filename` | S94-04-CUSTOM |
| `server_02.custom_configuration.item.reason` | S94-04-CUSTOM |
| `server_02.custom_configuration.item.type` | S94-04-CUSTOM |
| `server_02.fqdn` | S94-03-ARCHITECTURE |
| `server_02.hotfixes.status` | S94-04-HOTFIXES |
| `server_02.installation.media_location` | S94-03-INSTALLATION |
| `server_02.installation.plan_file` | S94-03-INSTALLATION |
| `server_02.installation.sid_file` | S94-03-INSTALLATION |
| `server_02.installation_folders.status` | S94-04-FOLDERS |
| `server_02.installed_products.item.name` | S94-03-INSTALLATION |
| `server_02.logs.item.location` | S94-04-LOGS |
| `server_02.logs.item.product` | S94-04-LOGS |
| `server_02.paths.configuration_root` | S94-04-FOLDERS |
| `server_02.paths.installation_root` | S94-04-FOLDERS |
| `server_02.paths.product_root` | S94-04-FOLDERS |
| `server_02.ports.item.port_number` | S94-04-PORTS |
| `server_02.ports.item.product` | S94-04-PORTS |
| `server_02.repositories.status` | S94-04-REPOSITORIES |
| `server_02.role` | S94-03-ARCHITECTURE |
| `server_02.services.item.depends_on` | S94-04-SERVICES |
| `server_02.services.item.operands` | S94-04-SERVICES |
| `server_02.services.item.run_as` | S94-04-SERVICES |
| `server_02.services.item.script_location` | S94-04-SERVICES |
| `server_02.services.item.service_type` | S94-04-SERVICES |
| `server_02.summary.cpu_count` | S94-04-SUMMARY |
| `server_02.summary.disk_storage` | S94-04-SUMMARY |
| `server_02.summary.ip_addresses` | S94-04-SUMMARY |
| `server_02.summary.machine_name` | S94-04-SUMMARY |
| `server_02.summary.manufacturer_model` | S94-04-SUMMARY |
| `server_02.summary.memory_ram` | S94-04-SUMMARY |
| `server_02.summary.network_domain` | S94-04-SUMMARY |
| `server_02.summary.operating_system` | S94-04-SUMMARY |
| `server_02.summary.processor_speed` | S94-04-SUMMARY |
| `server_02.summary.sas_configuration_file` | S94-04-SUMMARY |
| `server_02.summary.sas_executable` | S94-04-SUMMARY |
| `server_02.summary.sas_hotfix_directory` | S94-04-SUMMARY |
| `server_02.summary.sas_operating_system` | S94-04-SUMMARY |
| `server_02.summary.sas_order_description` | S94-04-SUMMARY |
| `server_02.summary.sas_order_numbers` | S94-04-SUMMARY |
| `server_02.summary.sas_release` | S94-04-SUMMARY |
| `server_02.summary.sas_root_directory` | S94-04-SUMMARY |
| `server_02.summary.technical_support_site_numbers` | S94-04-SUMMARY |
| `server_02.web_applications.status` | S94-04-WEBAPPS |
| `server_03.configuration_groups.group_01.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_01.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_01.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_02.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_02.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_02.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_03.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_03.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_03.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_04.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_04.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_04.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_05.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_05.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_05.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_06.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_06.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_06.name` | S94-04-CONFIG |
| `server_03.configuration_groups.group_07.files.item.path` | S94-04-CONFIG |
| `server_03.configuration_groups.group_07.files.item.product` | S94-04-CONFIG |
| `server_03.configuration_groups.group_07.name` | S94-04-CONFIG |
| `server_03.custom_configuration.item.change_text` | S94-04-CUSTOM |
| `server_03.custom_configuration.item.directory` | S94-04-CUSTOM |
| `server_03.custom_configuration.item.filename` | S94-04-CUSTOM |
| `server_03.custom_configuration.item.reason` | S94-04-CUSTOM |
| `server_03.custom_configuration.item.type` | S94-04-CUSTOM |
| `server_03.fqdn` | S94-03-ARCHITECTURE |
| `server_03.hotfixes.item.hotfix_numbers` | S94-04-HOTFIXES |
| `server_03.hotfixes.item.product` | S94-04-HOTFIXES |
| `server_03.installation.media_location` | S94-03-INSTALLATION |
| `server_03.installation.plan_file` | S94-03-INSTALLATION |
| `server_03.installation.sid_file` | S94-03-INSTALLATION |
| `server_03.installation_folders.item.installation_folder` | S94-04-FOLDERS |
| `server_03.installation_folders.item.product_bundle` | S94-04-FOLDERS |
| `server_03.installed_products.item.name` | S94-03-INSTALLATION |
| `server_03.logs.item.location` | S94-04-LOGS |
| `server_03.logs.item.product` | S94-04-LOGS |
| `server_03.ports.item.port_number` | S94-04-PORTS |
| `server_03.ports.item.product` | S94-04-PORTS |
| `server_03.repositories.status` | S94-04-REPOSITORIES |
| `server_03.role` | S94-03-ARCHITECTURE |
| `server_03.services.item.depends_on` | S94-04-SERVICES |
| `server_03.services.item.operands` | S94-04-SERVICES |
| `server_03.services.item.run_as` | S94-04-SERVICES |
| `server_03.services.item.script_location` | S94-04-SERVICES |
| `server_03.services.item.service_type` | S94-04-SERVICES |
| `server_03.summary.cpu_count` | S94-04-SUMMARY |
| `server_03.summary.disk_storage` | S94-04-SUMMARY |
| `server_03.summary.ip_addresses` | S94-04-SUMMARY |
| `server_03.summary.machine_name` | S94-04-SUMMARY |
| `server_03.summary.manufacturer_model` | S94-04-SUMMARY |
| `server_03.summary.memory_ram` | S94-04-SUMMARY |
| `server_03.summary.network_domain` | S94-04-SUMMARY |
| `server_03.summary.operating_system` | S94-04-SUMMARY |
| `server_03.summary.processor_speed` | S94-04-SUMMARY |
| `server_03.summary.sas_configuration_file` | S94-04-SUMMARY |
| `server_03.summary.sas_executable` | S94-04-SUMMARY |
| `server_03.summary.sas_hotfix_directory` | S94-04-SUMMARY |
| `server_03.summary.sas_operating_system` | S94-04-SUMMARY |
| `server_03.summary.sas_order_description` | S94-04-SUMMARY |
| `server_03.summary.sas_order_numbers` | S94-04-SUMMARY |
| `server_03.summary.sas_release` | S94-04-SUMMARY |
| `server_03.summary.sas_root_directory` | S94-04-SUMMARY |
| `server_03.summary.technical_support_site_numbers` | S94-04-SUMMARY |
| `server_03.summary.web_authentication_provider` | S94-04-SUMMARY |
| `server_03.web_applications.status` | S94-04-WEBAPPS |
| `server_04.configuration_groups.group_01.files.item.path` | S94-04-CONFIG |
| `server_04.configuration_groups.group_01.files.item.product` | S94-04-CONFIG |
| `server_04.configuration_groups.group_01.name` | S94-04-CONFIG |
| `server_04.configuration_groups.group_02.files.item.path` | S94-04-CONFIG |
| `server_04.configuration_groups.group_02.files.item.product` | S94-04-CONFIG |
| `server_04.configuration_groups.group_02.name` | S94-04-CONFIG |
| `server_04.configuration_groups.group_03.files.item.path` | S94-04-CONFIG |
| `server_04.configuration_groups.group_03.files.item.product` | S94-04-CONFIG |
| `server_04.configuration_groups.group_03.name` | S94-04-CONFIG |
| `server_04.configuration_groups.group_04.files.item.path` | S94-04-CONFIG |
| `server_04.configuration_groups.group_04.files.item.product` | S94-04-CONFIG |
| `server_04.configuration_groups.group_04.name` | S94-04-CONFIG |
| `server_04.custom_configuration.item.change_text` | S94-04-CUSTOM |
| `server_04.custom_configuration.item.directory` | S94-04-CUSTOM |
| `server_04.custom_configuration.item.filename` | S94-04-CUSTOM |
| `server_04.custom_configuration.item.reason` | S94-04-CUSTOM |
| `server_04.custom_configuration.item.type` | S94-04-CUSTOM |
| `server_04.fqdn` | S94-03-ARCHITECTURE |
| `server_04.hotfixes.item.hotfix_numbers` | S94-04-HOTFIXES |
| `server_04.hotfixes.item.product` | S94-04-HOTFIXES |
| `server_04.installation.media_location` | S94-03-INSTALLATION |
| `server_04.installation.plan_file` | S94-03-INSTALLATION |
| `server_04.installation.sid_file` | S94-03-INSTALLATION |
| `server_04.installation_folders.item.installation_folder` | S94-04-FOLDERS |
| `server_04.installation_folders.item.product_bundle` | S94-04-FOLDERS |
| `server_04.installed_products.item.name` | S94-03-INSTALLATION |
| `server_04.logs.item.location` | S94-04-LOGS |
| `server_04.logs.item.product` | S94-04-LOGS |
| `server_04.ports.item.port_number` | S94-04-PORTS |
| `server_04.ports.item.product` | S94-04-PORTS |
| `server_04.repositories.item.location` | S94-04-REPOSITORIES |
| `server_04.repositories.item.product` | S94-04-REPOSITORIES |
| `server_04.role` | S94-03-ARCHITECTURE |
| `server_04.services.item.depends_on` | S94-04-SERVICES |
| `server_04.services.item.operands` | S94-04-SERVICES |
| `server_04.services.item.run_as` | S94-04-SERVICES |
| `server_04.services.item.script_location` | S94-04-SERVICES |
| `server_04.services.item.service_type` | S94-04-SERVICES |
| `server_04.summary.cpu_count` | S94-04-SUMMARY |
| `server_04.summary.disk_storage` | S94-04-SUMMARY |
| `server_04.summary.ip_addresses` | S94-04-SUMMARY |
| `server_04.summary.machine_name` | S94-04-SUMMARY |
| `server_04.summary.manufacturer_model` | S94-04-SUMMARY |
| `server_04.summary.memory_ram` | S94-04-SUMMARY |
| `server_04.summary.network_domain` | S94-04-SUMMARY |
| `server_04.summary.operating_system` | S94-04-SUMMARY |
| `server_04.summary.processor_speed` | S94-04-SUMMARY |
| `server_04.summary.sas_configuration_file` | S94-04-SUMMARY |
| `server_04.summary.sas_executable` | S94-04-SUMMARY |
| `server_04.summary.sas_hotfix_directory` | S94-04-SUMMARY |
| `server_04.summary.sas_operating_system` | S94-04-SUMMARY |
| `server_04.summary.sas_order_description` | S94-04-SUMMARY |
| `server_04.summary.sas_order_numbers` | S94-04-SUMMARY |
| `server_04.summary.sas_release` | S94-04-SUMMARY |
| `server_04.summary.sas_root_directory` | S94-04-SUMMARY |
| `server_04.summary.technical_support_site_numbers` | S94-04-SUMMARY |
| `server_04.web_applications.item.product` | S94-04-WEBAPPS |
| `server_04.web_applications.item.web_application_server` | S94-04-WEBAPPS |
| `software_order.contracts_site_number` | S94-02 |
| `software_order.customer_representative` | S94-02 |
| `software_order.depot_space_required` | S94-02 |
| `software_order.expiration_date` | S94-02 |
| `software_order.installation_key` | S94-02 |
| `software_order.operating_systems` | S94-02 |
| `software_order.order_date` | S94-02 |
| `software_order.order_number` | S94-02 |
| `software_order.site_name` | S94-02 |
| `software_order.site_number` | S94-02 |
| `software_order.technical_support_sites[].display` | S94-02 |
| `support.entitlement_statement` | S94-11 |
| `support.sites[].number` | S94-11 |
| `support.sites[].platform` | S94-11 |
| `visual_analytics.data_builder_version` | S94-07 |
| `visual_analytics.data_server_type` | S94-07 |
| `visual_analytics.monitor_host` | S94-07 |
| `visual_analytics.path` | S94-07 |
| `visual_analytics.product_repository` | S94-07 |
| `visual_analytics.protocol` | S94-07 |
| `visual_analytics.root_host` | S94-07 |
| `visual_analytics.services_version` | S94-07 |
| `visual_analytics.worker_hosts[].name` | S94-07 |
