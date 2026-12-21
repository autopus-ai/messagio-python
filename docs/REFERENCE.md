# Messagio Python SDK (`msgmcp`)

[설치 안내 · Installation](../README.md)

Server-side SDK for Python 3.9+, standard library only (`http.client`, `hmac`, `json`, `zipfile`).
This SDK covers API-key operations, server-side CRM event ingestion, identity tokens and webhook verification.

```python
from msgmcp import Composition, MsgmcpClient, PostApprovalPendingError, SendAuthRequiredError

client = MsgmcpClient(public_origin, p5_origin, api_key)  # timeout=30.0 seconds overall
message = Composition(sender_id, "+821012341234", "Hello", requested_type="SMS")
try:
    sent = client.send(message, persisted_idempotency_key)
    # Persist sent.message_id; delivery_unknown is a state, not a retry signal.
except PostApprovalPendingError as held:
    ...  # nothing was sent; an OWNER or ADMIN approves held.approval_id in the console
except SendAuthRequiredError as required:
    ...  # 추가인증 needed: required.reason, required.sender_id
```

The hand-written `MsgmcpClient` conveniences (above) cover the original API-key routes and send
through the generated operations:

| Python method | Authority | Method/path |
|---|---|---|
| send | P5 | POST /v1/messages |
| preview | P5 | POST /v1/messages/preview |
| get_message | P5 | GET /v1/messages/{id} |
| list_messages | P5 | GET /v1/messages |
| search_messages | P5 | GET /v1/messages/search |
| summarize_messages | P5 | GET /v1/messages/summary |
| message_metrics | P5 | GET /v1/messages/metrics |
| aggregate_messages | P5 | GET /v1/messages/aggregate |
| export_messages | P5 | GET /v1/messages/export |
| create_media | P5 | POST /v1/media |
| get_media | P5 | GET /v1/media/{id} |
| list_senders | public | GET /v1/senders |
| create_sender | public | POST /v1/senders |
| get_sender | public | GET /v1/senders/{id} |
| list_sender_history | public | GET /v1/senders/{id}/history |
| list_suppressions | public | GET /v1/suppressions |
| create_suppression | public | POST /v1/suppressions |
| release_suppression | public | POST /v1/suppressions/{id}/release |
| get_wallet_balance | public | GET /v1/wallet/balance |
| get_current_pricing | public | GET /v1/pricing/rates |
| create_quote | public | POST /v1/pricing/quotes |
| list_wallet_entries | public | GET /v1/wallet/entries |
| export_wallet_entries | public | GET /v1/wallet/entries/export |

Every contract operation is a method of the generated client. `workspace_id` is bound once;
bodies are the generated models (or plain JSON dicts with the wire names):

```python
from msgmcp import MsgmcpApiClient
from msgmcp.generated import WebhookEndpointsEndpointCreate

api = MsgmcpApiClient(public_origin=public_origin, p5_origin=p5_origin, api_key=api_key,
                      workspace_id=workspace_id)          # timeout=30.0 seconds overall
endpoint = api.create_endpoint(WebhookEndpointsEndpointCreate(
    url="https://example.com/hooks", event_types=["message.delivered"]))
contacts = api.list_contacts(limit=50)                    # typed result model
```

Generated method table:

| Python method (MsgmcpApiClient) | Authority | Method/path |
|---|---|---|
| archive_workflow | public | POST /v1/workspaces/{workspace_id}/automation/workflows/{workflow_id}/archive |
| cancel_run | public | POST /v1/workspaces/{workspace_id}/automation/runs/{run_id}/cancel |
| create_exclusion | public | POST /v1/workspaces/{workspace_id}/automation-exclusions |
| create_exclusion_link | public | POST /v1/workspaces/{workspace_id}/automation-exclusions/links |
| create_routine_event | public | POST /v1/workspaces/{workspace_id}/automation-routines/{feature_key}/events |
| get_commerce_connection | public | GET /v1/workspaces/{workspace_id}/automation/commerce/connections/{connection_id} |
| get_run | public | GET /v1/workspaces/{workspace_id}/automation/runs/{run_id} |
| get_workflow | public | GET /v1/workspaces/{workspace_id}/automation/workflows/{workflow_id} |
| get_workflow_version | public | GET /v1/workspaces/{workspace_id}/automation/workflows/{workflow_id}/versions/{version} |
| list_activation_requests | public | GET /v1/workspaces/{workspace_id}/automation/activation-requests |
| list_commerce_connections | public | GET /v1/workspaces/{workspace_id}/automation/commerce/connections |
| list_exclusions | public | GET /v1/workspaces/{workspace_id}/automation-exclusions |
| list_routine_pending_preview | public | GET /v1/workspaces/{workspace_id}/automation-routines/{feature_key}/pending-preview |
| list_routines | public | GET /v1/workspaces/{workspace_id}/automation-routines |
| list_runs | public | GET /v1/workspaces/{workspace_id}/automation/runs |
| list_workflows | public | GET /v1/workspaces/{workspace_id}/automation/workflows |
| pause_workflow | public | POST /v1/workspaces/{workspace_id}/automation/workflows/{workflow_id}/pause |
| preview_workflow | public | POST /v1/workspaces/{workspace_id}/automation/workflows/{workflow_id}/preview |
| release_exclusion | public | POST /v1/workspaces/{workspace_id}/automation-exclusions/{exclusion_id}/release |
| create_quote | public | POST /v1/pricing/quotes |
| export_wallet_entries | public | GET /v1/wallet/entries/export |
| get_current_pricing | public | GET /v1/pricing/rates |
| get_proof_document | public | GET /v1/workspaces/{workspace_id}/proof-documents/{document_id} |
| get_wallet_balance | public | GET /v1/wallet/balance |
| list_auto_recharge_attempts | public | GET /v1/workspaces/{workspace_id}/auto-recharge-attempts |
| list_auto_recharge_settings | public | GET /v1/workspaces/{workspace_id}/auto-recharge-settings |
| list_granted_credit | public | GET /v1/workspaces/{workspace_id}/granted-credit |
| list_proof_document_view | public | GET /v1/workspaces/{workspace_id}/proof-documents/{document_id}/view |
| list_proof_documents | public | GET /v1/workspaces/{workspace_id}/proof-documents |
| list_purchased_balance_expiry | public | GET /v1/workspaces/{workspace_id}/purchased-balance-expiry |
| list_settlement_periods | public | GET /v1/workspaces/{workspace_id}/settlement-periods |
| list_virtual_account | public | GET /v1/workspaces/{workspace_id}/virtual-account |
| list_wallet_alert_settings | public | GET /v1/workspaces/{workspace_id}/wallet-alert-settings |
| list_wallet_entries | public | GET /v1/wallet/entries |
| broadcasts_cancel | public | POST /v1/broadcasts/{id}/cancel |
| broadcasts_create | public | POST /v1/broadcasts |
| broadcasts_get | public | GET /v1/broadcasts/{id} |
| broadcasts_list | public | GET /v1/broadcasts |
| broadcasts_recipients | public | GET /v1/broadcasts/{id}/recipients |
| broadcasts_send | public | POST /v1/broadcasts/{id}/send |
| broadcasts_update | public | PATCH /v1/broadcasts/{id} |
| get_kakao_profile | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id} |
| get_navertalk_partner_account | public | GET /v1/workspaces/{workspace_id}/navertalk/partner-accounts/{partner_account_id} |
| get_rcs_connection_brand_rcs_statistics | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/rcs-statistics/{kind} |
| get_rcs_connection_brand_template_fallback | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-fallbacks/{messagebase_id} |
| list_kakao_profile_ad_channel | public | GET /v1/workspaces/{workspace_id}/kakao-profiles/{profile_id}/ad-channel |
| list_kakao_profile_ad_channel_eligibility | public | GET /v1/workspaces/{workspace_id}/kakao-profiles/{profile_id}/ad-channel/eligibility |
| list_kakao_profile_group_assignments | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/group-assignments |
| list_kakao_profiles | public | GET /v1/workspaces/{workspace_id}/kakao/profiles |
| list_navertalk_partner_accounts | public | GET /v1/workspaces/{workspace_id}/navertalk/partner-accounts |
| list_rcs_connection_brand_brand_layouts | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/brand-layouts |
| list_rcs_connection_brand_chatbot_admin_availability | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/chatbot-admin/{chatbot_id}/availability |
| list_rcs_connection_brand_template_fallbacks | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-fallbacks |
| apply_import | public | POST /v1/workspaces/{workspace_id}/contact-imports/{import_id}/apply |
| cancel_import | public | POST /v1/workspaces/{workspace_id}/contact-imports/{resource_id}/cancel |
| cancel_transfer_job | public | POST /v1/workspaces/{workspace_id}/contact-transfer-jobs/{resource_id}/cancel |
| clean_group_membership | public | POST /v1/workspaces/{workspace_id}/group-memberships:clean |
| clean_preview_group_membership | public | POST /v1/workspaces/{workspace_id}/group-memberships:clean-preview |
| compare_group | public | GET /v1/workspaces/{workspace_id}/groups:compare |
| copy_group_membership | public | POST /v1/workspaces/{workspace_id}/group-memberships:copy |
| contacts_create | public | POST /v1/contacts |
| create_block | public | POST /v1/workspaces/{workspace_id}/contact-blocks |
| create_contact | public | POST /v1/workspaces/{workspace_id}/contacts |
| create_group | public | POST /v1/workspaces/{workspace_id}/groups |
| create_import | public | POST /v1/workspaces/{workspace_id}/contact-imports |
| create_import_upload | public | POST /v1/workspaces/{workspace_id}/contact-import-uploads |
| create_import_upload_content | public | POST /v1/workspaces/{workspace_id}/contact-import-uploads/{resource_id}/content |
| create_recipient_file | public | POST /v1/workspaces/{workspace_id}/recipient-files |
| create_recipient_file_input | public | POST /v1/workspaces/{workspace_id}/recipient-file-inputs |
| create_unsubscribe080_import | public | POST /v1/workspaces/{workspace_id}/unsubscribe-080-imports |
| delete_block | public | DELETE /v1/workspaces/{workspace_id}/contact-blocks/{resource_id} |
| delete_contact | public | DELETE /v1/workspaces/{workspace_id}/contacts/{contact_id} |
| delete_group | public | DELETE /v1/workspaces/{workspace_id}/groups/{group_id} |
| delete_group_member | public | DELETE /v1/workspaces/{workspace_id}/groups/{group_id}/members/{contact_id} |
| contacts_get | public | GET /v1/contacts/{id} |
| get_block | public | GET /v1/workspaces/{workspace_id}/contact-blocks/{resource_id} |
| get_contact | public | GET /v1/workspaces/{workspace_id}/contacts/{contact_id} |
| get_group | public | GET /v1/workspaces/{workspace_id}/groups/{group_id} |
| get_import | public | GET /v1/workspaces/{workspace_id}/contact-imports/{import_id} |
| get_recipient_file | public | GET /v1/workspaces/{workspace_id}/recipient-files/{file_id} |
| get_recipient_file_restore | public | GET /v1/workspaces/{workspace_id}/recipient-file-restores/{restore_id} |
| get_transfer_job | public | GET /v1/workspaces/{workspace_id}/contact-transfer-jobs/{resource_id} |
| import_import_upload | public | POST /v1/workspaces/{workspace_id}/contact-import-uploads/{resource_id}/import |
| contacts_list | public | GET /v1/contacts |
| list_blocklist_unification | public | GET /v1/workspaces/{workspace_id}/blocklist-unification |
| list_blocks | public | GET /v1/workspaces/{workspace_id}/contact-blocks |
| list_contacts | public | GET /v1/workspaces/{workspace_id}/contacts |
| list_groups | public | GET /v1/workspaces/{workspace_id}/groups |
| list_import_report | public | GET /v1/workspaces/{workspace_id}/contact-imports/{resource_id}/report |
| list_import_rows | public | GET /v1/workspaces/{workspace_id}/contact-imports/{import_id}/rows |
| list_imports | public | GET /v1/workspaces/{workspace_id}/contact-imports |
| list_transfer_jobs | public | GET /v1/workspaces/{workspace_id}/contact-transfer-jobs |
| move_group_membership | public | POST /v1/workspaces/{workspace_id}/group-memberships:move |
| peek_import_upload | public | GET /v1/workspaces/{workspace_id}/contact-import-uploads/{resource_id}/peek |
| contacts_remove | public | DELETE /v1/contacts/{id} |
| remove_group_membership | public | POST /v1/workspaces/{workspace_id}/group-memberships:remove |
| restore_block | public | POST /v1/workspaces/{workspace_id}/contact-blocks/{resource_id}/restore |
| restore_contact | public | POST /v1/workspaces/{workspace_id}/contacts/{contact_id}/restore |
| restore_group | public | POST /v1/workspaces/{workspace_id}/groups/{group_id}/restore |
| restore_recipient_file_input | public | POST /v1/workspaces/{workspace_id}/recipient-file-inputs/{input_id}/restore |
| search_address_book | public | GET /v1/workspaces/{workspace_id}/address-book/search |
| set_group_member | public | PUT /v1/workspaces/{workspace_id}/groups/{group_id}/members/{contact_id} |
| contacts_update | public | PATCH /v1/contacts/{id} |
| update_contact | public | PATCH /v1/workspaces/{workspace_id}/contacts/{contact_id} |
| update_group | public | PATCH /v1/workspaces/{workspace_id}/groups/{group_id} |
| archive_onsite_message | public | DELETE /v1/workspaces/{workspace_id}/crm/onsite-messages/{message_id} |
| count_segment | public | POST /v1/workspaces/{workspace_id}/crm/segments:count |
| create_attribute | public | POST /v1/workspaces/{workspace_id}/crm/attributes |
| create_conversion_goal | public | POST /v1/workspaces/{workspace_id}/crm/conversion-goals |
| create_event_name | public | POST /v1/workspaces/{workspace_id}/crm/event-names |
| create_form | public | POST /v1/workspaces/{workspace_id}/crm/forms |
| create_form_submission_review | public | POST /v1/workspaces/{workspace_id}/crm/forms/{form_id}/submissions/{submission_id}/review |
| create_onsite_message | public | POST /v1/workspaces/{workspace_id}/crm/onsite-messages |
| create_score_rule | public | POST /v1/workspaces/{workspace_id}/crm/score-rules |
| create_segment | public | POST /v1/workspaces/{workspace_id}/crm/segments |
| create_tag | public | POST /v1/workspaces/{workspace_id}/crm/tags |
| create_topic | public | POST /v1/workspaces/{workspace_id}/crm/topics |
| delete_contact_tag | public | DELETE /v1/workspaces/{workspace_id}/crm/contacts/{contact_id}/tags/{tag_id} |
| delete_form | public | DELETE /v1/workspaces/{workspace_id}/crm/forms/{form_id} |
| delete_profile | public | DELETE /v1/workspaces/{workspace_id}/crm/profiles/{profile_id} |
| delete_score_rule | public | DELETE /v1/workspaces/{workspace_id}/crm/score-rules/{rule_id} |
| delete_segment | public | DELETE /v1/workspaces/{workspace_id}/crm/segments/{segment_id} |
| delete_tag | public | DELETE /v1/workspaces/{workspace_id}/crm/tags/{tag_id} |
| delete_topic | public | DELETE /v1/workspaces/{workspace_id}/crm/topics/{topic_id} |
| export_profile | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/export |
| get_agent_settings | public | GET /v1/workspaces/{workspace_id}/crm/agent-settings |
| get_conversion_goal | public | GET /v1/workspaces/{workspace_id}/crm/conversion-goals/{goal_id} |
| get_form | public | GET /v1/workspaces/{workspace_id}/crm/forms/{form_id} |
| get_frequency_policy | public | GET /v1/workspaces/{workspace_id}/crm/frequency-policy |
| get_onsite_message | public | GET /v1/workspaces/{workspace_id}/crm/onsite-messages/{message_id} |
| get_onsite_message_results | public | GET /v1/workspaces/{workspace_id}/crm/onsite-messages/{message_id}/results |
| get_profile | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id} |
| get_profile_import | public | GET /v1/workspaces/{workspace_id}/crm/imports/{import_id} |
| get_profile_import_report | public | GET /v1/workspaces/{workspace_id}/crm/imports/{import_id}/report |
| get_segment | public | GET /v1/workspaces/{workspace_id}/crm/segments/{segment_id} |
| list_attributes | public | GET /v1/workspaces/{workspace_id}/crm/attributes |
| list_campaigns | public | GET /v1/workspaces/{workspace_id}/crm/campaigns |
| list_contact_sends | public | GET /v1/workspaces/{workspace_id}/crm/contacts/{contact_id}/sends |
| list_contact_tags | public | GET /v1/workspaces/{workspace_id}/crm/contacts/{contact_id}/tags |
| list_conversion_goals | public | GET /v1/workspaces/{workspace_id}/crm/conversion-goals |
| list_event_names | public | GET /v1/workspaces/{workspace_id}/crm/event-names |
| list_events | public | GET /v1/workspaces/{workspace_id}/crm/events |
| list_form_submissions | public | GET /v1/workspaces/{workspace_id}/crm/forms/{form_id}/submissions |
| list_forms | public | GET /v1/workspaces/{workspace_id}/crm/forms |
| list_onsite_messages | public | GET /v1/workspaces/{workspace_id}/crm/onsite-messages |
| list_profile | public | POST /v1/workspaces/{workspace_id}/crm/profiles:list |
| list_profile_import_rows | public | GET /v1/workspaces/{workspace_id}/crm/imports/{import_id}/rows |
| list_profile_imports | public | GET /v1/workspaces/{workspace_id}/crm/imports |
| list_profile_score | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/score |
| list_profile_tags | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/tags |
| list_profile_topics | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/topics |
| list_profile_touches | public | GET /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/touches |
| list_score_rules | public | GET /v1/workspaces/{workspace_id}/crm/score-rules |
| list_score_settings | public | GET /v1/workspaces/{workspace_id}/crm/score-settings |
| list_segments | public | GET /v1/workspaces/{workspace_id}/crm/segments |
| list_settings | public | GET /v1/workspaces/{workspace_id}/crm/settings |
| list_tags | public | GET /v1/workspaces/{workspace_id}/crm/tags |
| list_topics | public | GET /v1/workspaces/{workspace_id}/crm/topics |
| list_usage | public | GET /v1/workspaces/{workspace_id}/crm/usage |
| set_contact_tag | public | PUT /v1/workspaces/{workspace_id}/crm/contacts/{contact_id}/tags/{tag_id} |
| tag_profile | public | PUT /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/tags/{tag_id} |
| tag_profiles | public | POST /v1/workspaces/{workspace_id}/crm/tags/{tag_id}/profiles |
| untag_profile | public | DELETE /v1/workspaces/{workspace_id}/crm/profiles/{profile_id}/tags/{tag_id} |
| update_attribute | public | PATCH /v1/workspaces/{workspace_id}/crm/attributes/{key} |
| update_conversion_goal | public | PATCH /v1/workspaces/{workspace_id}/crm/conversion-goals/{goal_id} |
| update_event_name | public | PATCH /v1/workspaces/{workspace_id}/crm/event-names/{name_id} |
| update_form | public | PATCH /v1/workspaces/{workspace_id}/crm/forms/{form_id} |
| update_onsite_message | public | PATCH /v1/workspaces/{workspace_id}/crm/onsite-messages/{message_id} |
| update_score_rule | public | PATCH /v1/workspaces/{workspace_id}/crm/score-rules/{rule_id} |
| update_score_settings | public | PATCH /v1/workspaces/{workspace_id}/crm/score-settings |
| update_segment | public | PATCH /v1/workspaces/{workspace_id}/crm/segments/{segment_id} |
| update_tag | public | PATCH /v1/workspaces/{workspace_id}/crm/tags/{tag_id} |
| update_topic | public | PATCH /v1/workspaces/{workspace_id}/crm/topics/{topic_id} |
| batch | crm_ingest | POST /v1/batch |
| create_client_batch | crm_ingest | POST /v1/client/batch |
| identify | crm_ingest | POST /v1/identify |
| track | crm_ingest | POST /v1/track |
| domains_auto_configure | public | POST /v1/domains/{id}/auto-configure |
| domains_bimi | public | GET /v1/domains/{id}/bimi |
| domains_create | public | POST /v1/domains |
| domains_dmarc | public | GET /v1/domains/{id}/dmarc |
| domains_get | public | GET /v1/domains/{id} |
| domains_list | public | GET /v1/domains |
| domains_remove | public | DELETE /v1/domains/{id} |
| domains_update | public | PATCH /v1/domains/{id} |
| domains_verify | public | POST /v1/domains/{id}/verify |
| email_images_list | public | GET /v1/email-images |
| email_images_upload | public | POST /v1/email-images |
| emails_batch | public | POST /v1/emails/batch |
| emails_cancel | public | POST /v1/emails/{id}/cancel |
| emails_batches_cancel | public | POST /v1/emails/batches/{batch_id}/cancel |
| emails_get | public | GET /v1/emails/{id} |
| emails_batches_get | public | GET /v1/emails/batches/{batch_id} |
| emails_list | public | GET /v1/emails |
| emails_send | public | POST /v1/emails |
| emails_update | public | PATCH /v1/emails/{id} |
| emails_batches_update | public | PATCH /v1/emails/batches/{batch_id} |
| inbound_routes_changes | public | GET /v1/inbound-routes/changes |
| inbound_routes_create | public | POST /v1/inbound-routes |
| inbound_routes_get | public | GET /v1/inbound-routes/{id} |
| inbound_routes_list | public | GET /v1/inbound-routes |
| inbound_routes_remove | public | DELETE /v1/inbound-routes/{id} |
| inbound_routes_simulate | public | POST /v1/inbound-routes/simulate |
| inbound_routes_update | public | PATCH /v1/inbound-routes/{id} |
| aggregate_messages | P5 | GET /v1/messages/aggregate |
| cancel_kakao_alimtalk_message | public | POST /v1/workspaces/{workspace_id}/kakao/alimtalk/messages/{message_id}/cancel |
| cancel_kakao_alimtalk_message_group | public | POST /v1/workspaces/{workspace_id}/kakao/alimtalk/message-groups/{group_id}/cancel |
| cancel_kakao_brand_message | public | POST /v1/workspaces/{workspace_id}/kakao/brand-messages/{message_id}/cancel |
| cancel_kakao_brand_message_group | public | POST /v1/workspaces/{workspace_id}/kakao/brand-message-groups/{group_id}/cancel |
| cancel_navertalk_message | public | POST /v1/workspaces/{workspace_id}/navertalk/messages/{message_id}/cancel |
| cancel_navertalk_message_group | public | POST /v1/workspaces/{workspace_id}/navertalk/message-groups/{group_id}/cancel |
| cancel_rcs_message | public | POST /v1/workspaces/{workspace_id}/rcs/messages/{message_id}/cancel |
| cancel_rcs_message_group | public | POST /v1/workspaces/{workspace_id}/rcs/message-groups/{group_id}/cancel |
| create_audience_snapshot | public | POST /v1/workspaces/{workspace_id}/audience-snapshots |
| create_batch | public | POST /v1/workspaces/{workspace_id}/message-batches |
| create_kakao_alimtalk_message | public | POST /v1/workspaces/{workspace_id}/kakao/alimtalk/messages |
| create_kakao_alimtalk_message_group | public | POST /v1/workspaces/{workspace_id}/kakao/alimtalk/message-groups |
| create_kakao_brand_message | public | POST /v1/workspaces/{workspace_id}/kakao/brand-messages |
| create_kakao_brand_message_group | public | POST /v1/workspaces/{workspace_id}/kakao/brand-message-groups |
| create_kakao_broadcast | public | POST /v1/workspaces/{workspace_id}/kakao/broadcasts |
| create_kakao_broadcast_estimate | public | POST /v1/workspaces/{workspace_id}/kakao/broadcast-estimates |
| create_kakao_broadcast_termination | public | POST /v1/workspaces/{workspace_id}/kakao/broadcasts/{broadcast_id}/termination |
| create_kakao_send_group_cancellation | public | POST /v1/workspaces/{workspace_id}/kakao/send-groups/{group_id}/cancellation |
| create_media | P5 | POST /v1/media |
| create_navertalk_message | public | POST /v1/workspaces/{workspace_id}/navertalk/messages |
| create_navertalk_message_group | public | POST /v1/workspaces/{workspace_id}/navertalk/message-groups |
| create_rcs_message | public | POST /v1/workspaces/{workspace_id}/rcs/messages |
| create_rcs_message_group | public | POST /v1/workspaces/{workspace_id}/rcs/message-groups |
| create_workspace_message_group | public | POST /v1/workspaces/{workspace_id}/message-groups |
| dispatch_now_kakao_send_group | public | POST /v1/workspaces/{workspace_id}/kakao/send-groups/{group_id}/dispatch-now |
| estimate_message_group | public | POST /v1/workspaces/{workspace_id}/message-estimates |
| export_messages | P5 | GET /v1/messages/export |
| get_batch | public | GET /v1/workspaces/{workspace_id}/message-batches/{batch_id} |
| get_kakao_alimtalk_message | public | GET /v1/workspaces/{workspace_id}/kakao/alimtalk/messages/{message_id} |
| get_kakao_alimtalk_message_group | public | GET /v1/workspaces/{workspace_id}/kakao/alimtalk/message-groups/{group_id} |
| get_kakao_brand_message | public | GET /v1/workspaces/{workspace_id}/kakao/brand-messages/{message_id} |
| get_kakao_brand_message_group | public | GET /v1/workspaces/{workspace_id}/kakao/brand-message-groups/{group_id} |
| get_kakao_broadcast | public | GET /v1/workspaces/{workspace_id}/kakao/broadcasts/{broadcast_id} |
| get_media | P5 | GET /v1/media/{media_id} |
| get_message | P5 | GET /v1/messages/{message_id} |
| get_messaging_experiment | public | GET /v1/workspaces/{workspace_id}/messaging-experiments/{experiment_id} |
| get_navertalk_message | public | GET /v1/workspaces/{workspace_id}/navertalk/messages/{message_id} |
| get_navertalk_message_group | public | GET /v1/workspaces/{workspace_id}/navertalk/message-groups/{group_id} |
| get_workspace_message_group | public | GET /v1/workspaces/{workspace_id}/message-groups/{reservation_id} |
| list_group_failed_recipients | public | GET /v1/workspaces/{workspace_id}/message-groups/{reservation_id}/failed-recipients |
| list_group_failure_summary | public | GET /v1/workspaces/{workspace_id}/message-groups/{reservation_id}/failure-summary |
| list_group_message_group_context | public | GET /v1/workspaces/{workspace_id}/message-groups/messages/{message_id}/group-context |
| list_group_rates | public | GET /v1/workspaces/{workspace_id}/message-groups/rates |
| list_kakao_alimtalk_message_groups | public | GET /v1/workspaces/{workspace_id}/kakao/alimtalk/message-groups |
| list_kakao_alimtalk_messages | public | GET /v1/workspaces/{workspace_id}/kakao/alimtalk/messages |
| list_kakao_brand_message_groups | public | GET /v1/workspaces/{workspace_id}/kakao/brand-message-groups |
| list_kakao_brand_message_schedules | public | GET /v1/workspaces/{workspace_id}/kakao/brand-message-schedules |
| list_kakao_brand_messages | public | GET /v1/workspaces/{workspace_id}/kakao/brand-messages |
| list_kakao_brand_template_fallback | public | GET /v1/workspaces/{workspace_id}/kakao/brand-templates/{template_id}/fallback |
| list_messages | P5 | GET /v1/messages |
| list_messaging_experiments | public | GET /v1/workspaces/{workspace_id}/messaging-experiments |
| list_navertalk_message_groups | public | GET /v1/workspaces/{workspace_id}/navertalk/message-groups |
| list_navertalk_messages | public | GET /v1/workspaces/{workspace_id}/navertalk/messages |
| list_rcs_schedule_groups | public | GET /v1/workspaces/{workspace_id}/rcs/schedule-groups |
| list_rcs_schedules | public | GET /v1/workspaces/{workspace_id}/rcs/schedules |
| list_short_link_metrics | public | GET /v1/messages/short-link-metrics |
| list_workspace_message_groups | public | GET /v1/workspaces/{workspace_id}/message-groups |
| message_metrics | P5 | GET /v1/messages/metrics |
| pause_kakao_broadcast | public | POST /v1/workspaces/{workspace_id}/kakao/broadcasts/{broadcast_id}/pause |
| preview | P5 | POST /v1/messages/preview |
| reschedule_kakao_brand_message | public | POST /v1/workspaces/{workspace_id}/kakao/brand-messages/{message_id}/reschedule |
| reschedule_kakao_brand_message_group | public | POST /v1/workspaces/{workspace_id}/kakao/brand-message-groups/{group_id}/reschedule |
| reschedule_rcs_message | public | POST /v1/workspaces/{workspace_id}/rcs/messages/{message_id}/reschedule |
| reschedule_rcs_message_group | public | POST /v1/workspaces/{workspace_id}/rcs/message-groups/{group_id}/reschedule |
| resend_group | public | POST /v1/workspaces/{workspace_id}/message-groups/{source_group_id}/resend |
| resend_source_group | public | GET /v1/workspaces/{workspace_id}/message-groups/{source_group_id}/resend-source |
| resume_kakao_broadcast | public | POST /v1/workspaces/{workspace_id}/kakao/broadcasts/{broadcast_id}/resume |
| search_messages | P5 | GET /v1/messages/search |
| send | P5 | POST /v1/messages |
| summarize_messages | P5 | GET /v1/messages/summary |
| push_batch | public | POST /v1/push/batch |
| push_cancel | public | POST /v1/push/{id}/cancel |
| push_get | public | GET /v1/push/{id} |
| push_list | public | GET /v1/push |
| push_send | public | POST /v1/push |
| push_update | public | PATCH /v1/push/{id} |
| push_apps_create | public | POST /v1/push/apps |
| push_apps_get | public | GET /v1/push/apps/{id} |
| push_apps_health | public | GET /v1/push/apps/{id}/health |
| push_apps_list | public | GET /v1/push/apps |
| push_apps_credentials_list | public | GET /v1/push/apps/{id}/credentials |
| push_apps_remove | public | DELETE /v1/push/apps/{id} |
| push_apps_credentials_remove | public | DELETE /v1/push/apps/{id}/credentials/{kind} |
| push_apps_credentials_set | public | POST /v1/push/apps/{id}/credentials |
| push_apps_test | public | POST /v1/push/apps/{id}/test |
| push_apps_update | public | PATCH /v1/push/apps/{id} |
| push_broadcasts_cancel | public | POST /v1/push/broadcasts/{id}/cancel |
| push_broadcasts_create | public | POST /v1/push/broadcasts |
| push_broadcasts_estimate | public | GET /v1/push/broadcasts/{id}/estimate |
| push_broadcasts_get | public | GET /v1/push/broadcasts/{id} |
| push_broadcasts_list | public | GET /v1/push/broadcasts |
| push_broadcasts_recipients | public | GET /v1/push/broadcasts/{id}/recipients |
| push_broadcasts_send | public | POST /v1/push/broadcasts/{id}/send |
| push_broadcasts_update | public | PATCH /v1/push/broadcasts/{id} |
| push_devices_list | public | GET /v1/push/devices |
| push_devices_remove | public | DELETE /v1/push/devices/{id} |
| received_emails_get | public | GET /v1/received-emails/{id} |
| received_emails_attachments_get | public | GET /v1/received-emails/{id}/attachments/{attachment_id} |
| received_emails_list | public | GET /v1/received-emails |
| received_emails_raw | public | GET /v1/received-emails/{id}/raw |
| received_emails_remove | public | DELETE /v1/received-emails/{id} |
| cancel_repeat_plan | public | POST /v1/workspaces/{workspace_id}/reservation-repeat-plans/{plan_id}/cancel |
| cancel_repeat_plan_round | public | POST /v1/workspaces/{workspace_id}/reservation-repeat-plans/{plan_id}/rounds/{ordinal}/cancel |
| cancel_reservation | public | POST /v1/workspaces/{workspace_id}/reservations/{reservation_id}/cancel |
| cancel_split_group | public | POST /v1/workspaces/{workspace_id}/reservation-split-groups/{group_id}/cancel |
| cancel_split_group_batch | public | POST /v1/workspaces/{workspace_id}/reservation-split-groups/{group_id}/batches/{ordinal}/cancel |
| create_repeat_plan | public | POST /v1/workspaces/{workspace_id}/reservation-repeat-plans |
| create_reservation | public | POST /v1/workspaces/{workspace_id}/reservations |
| create_split_group | public | POST /v1/workspaces/{workspace_id}/reservation-split-groups |
| dispatch_now_reservation | public | POST /v1/workspaces/{workspace_id}/reservations/{reservation_id}/dispatch-now |
| get_repeat_plan | public | GET /v1/workspaces/{workspace_id}/reservation-repeat-plans/{plan_id} |
| get_reservation | public | GET /v1/workspaces/{workspace_id}/reservations/{reservation_id} |
| get_split_group | public | GET /v1/workspaces/{workspace_id}/reservation-split-groups/{group_id} |
| list_dashboard | public | GET /v1/workspaces/{workspace_id}/reservation-dashboard |
| list_repeat_plans | public | GET /v1/workspaces/{workspace_id}/reservation-repeat-plans |
| list_reservations | public | GET /v1/workspaces/{workspace_id}/reservations |
| list_split_groups | public | GET /v1/workspaces/{workspace_id}/reservation-split-groups |
| reschedule_reservation | public | POST /v1/workspaces/{workspace_id}/reservations/{reservation_id}/reschedule |
| create_sender | public | POST /v1/senders |
| get_ad_identity | public | GET /v1/workspaces/{workspace_id}/ad-identity |
| get_block_call_opt_out | public | GET /v1/workspaces/{workspace_id}/block-call/opt-out |
| get_company_registration | public | GET /v1/workspaces/{workspace_id}/company-registrations/{company_id} |
| get_sender | public | GET /v1/senders/{sender_id} |
| get_workspace_sender | public | GET /v1/workspaces/{workspace_id}/senders/{sender_id} |
| list_block_call_assignment | public | GET /v1/workspaces/{workspace_id}/block-call-assignment |
| list_composer_senders | public | GET /v1/composer-senders |
| list_history | public | GET /v1/workspaces/{workspace_id}/senders/{sender_id}/history |
| list_number_limits | public | GET /v1/workspaces/{workspace_id}/sender-number-limits |
| list_registration | public | GET /v1/workspaces/{workspace_id}/senders/{sender_id}/registration |
| list_send_restriction | public | GET /v1/workspaces/{workspace_id}/send-restriction |
| list_sender_history | public | GET /v1/senders/{sender_id}/history |
| list_senders | public | GET /v1/senders |
| list_workspace_senders | public | GET /v1/workspaces/{workspace_id}/senders |
| suppressions_create | public | POST /v1/email-suppressions |
| create_suppression | public | POST /v1/suppressions |
| suppressions_list | public | GET /v1/email-suppressions |
| list_suppressions | public | GET /v1/suppressions |
| release_suppression | public | POST /v1/suppressions/{suppression_id}/release |
| suppressions_remove | public | DELETE /v1/email-suppressions/{id} |
| templates_create | public | POST /v1/email-templates |
| create_kakao_brand_asset | public | POST /v1/workspaces/{workspace_id}/kakao/brand-assets |
| create_kakao_brand_template_deletion | public | POST /v1/workspaces/{workspace_id}/kakao/brand-template-deletions |
| create_kakao_profile_brand_template | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates |
| create_kakao_profile_brand_template_submission | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates/{template_id}/submission |
| create_kakao_profile_template | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates |
| create_kakao_profile_template_review | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id}/review |
| create_navertalk_template | public | POST /v1/workspaces/{workspace_id}/navertalk/templates |
| create_rcs_connection_brand_template_file | public | POST /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-files |
| create_rcs_connection_brand_template_operation | public | POST /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-operations |
| create_saved_text | P5 | POST /v1/workspaces/{workspace_id}/saved-texts |
| templates_versions_create | public | POST /v1/email-templates/{id}/versions |
| delete_kakao_profile_brand_template | public | DELETE /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates/{template_id} |
| delete_kakao_profile_template | public | DELETE /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id} |
| delete_kakao_profile_template_review | public | DELETE /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id}/review |
| delete_navertalk_template | public | DELETE /v1/workspaces/{workspace_id}/navertalk/templates/{template_id} |
| delete_rcs_connection_brand_template_file | public | DELETE /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-files/{file_id} |
| delete_saved_text | P5 | DELETE /v1/workspaces/{workspace_id}/saved-texts/{saved_text_id} |
| templates_get | public | GET /v1/email-templates/{id} |
| get_kakao_profile_brand_template | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates/{template_id} |
| get_kakao_profile_template | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id} |
| get_navertalk_template | public | GET /v1/workspaces/{workspace_id}/navertalk/templates/{template_id} |
| get_rcs_connection_brand_template | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/templates/{messagebase_id} |
| get_rcs_connection_brand_template_common_format | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-common-formats/{messagebase_id} |
| get_rcs_connection_brand_template_file | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-files/{file_id} |
| get_rcs_connection_brand_template_form | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-forms/{form_id} |
| get_rcs_connection_brand_template_operation | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-operations/{attempt_id} |
| get_saved_text | P5 | GET /v1/workspaces/{workspace_id}/saved-texts/{saved_text_id} |
| templates_list | public | GET /v1/email-templates |
| list_kakao_brand_assets | public | GET /v1/workspaces/{workspace_id}/kakao/brand-assets |
| list_kakao_profile_brand_templates | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates |
| list_kakao_profile_template_trash | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/trash |
| list_kakao_profile_templates | public | GET /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates |
| list_kakao_quick_use_templates | public | GET /v1/workspaces/{workspace_id}/kakao/quick-use-templates |
| list_kakao_template_categories | public | GET /v1/workspaces/{workspace_id}/kakao/template-categories |
| list_navertalk_templates | public | GET /v1/workspaces/{workspace_id}/navertalk/templates |
| list_rcs_connection_brand_template_common_formats | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-common-formats |
| list_rcs_connection_brand_template_form_logo | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-forms/{form_id}/logo |
| list_rcs_connection_brand_template_forms | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-forms |
| list_rcs_connection_brand_template_operation_lookups | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/template-operation-lookups |
| list_rcs_connection_brand_templates | public | GET /v1/workspaces/{workspace_id}/rcs/connections/{connection_id}/brands/{brand_id}/templates |
| list_saved_texts | P5 | GET /v1/workspaces/{workspace_id}/saved-texts |
| templates_versions_list | public | GET /v1/email-templates/{id}/versions |
| templates_remove | public | DELETE /v1/email-templates/{id} |
| templates_render | public | POST /v1/email-templates/{id}/render |
| restore_kakao_profile_template | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id}/restore |
| set_kakao_profile_brand_template | public | PUT /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/brand-templates/{template_id} |
| set_kakao_profile_template | public | PUT /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id} |
| submit_navertalk_template | public | POST /v1/workspaces/{workspace_id}/navertalk/templates/{template_id}/submit |
| sync_kakao_profile_template | public | POST /v1/workspaces/{workspace_id}/kakao/profiles/{profile_id}/templates/{template_id}/sync |
| sync_navertalk_template | public | POST /v1/workspaces/{workspace_id}/navertalk/templates/{template_id}/sync |
| templates_test | public | POST /v1/email-templates/{id}/test |
| templates_update | public | PATCH /v1/email-templates/{id} |
| update_navertalk_template | public | PATCH /v1/workspaces/{workspace_id}/navertalk/templates/{template_id} |
| update_saved_text | P5 | PATCH /v1/workspaces/{workspace_id}/saved-texts/{saved_text_id} |
| create_endpoint | public | POST /v1/workspaces/{workspace_id}/webhook-endpoints |
| create_replay | public | POST /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/replays |
| delete_endpoint | public | DELETE /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id} |
| get_event_delivery | public | GET /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/deliveries/{event_id} |
| list_email_deliveries | public | GET /v1/workspaces/{workspace_id}/webhook-deliveries |
| list_endpoint_deliveries | public | GET /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/deliveries |
| list_endpoints | public | GET /v1/workspaces/{workspace_id}/webhook-endpoints |
| list_replays | public | GET /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/replays |
| preview_replay | public | POST /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/replays/preview |
| rotate_secret_endpoint | public | POST /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/rotate-secret |
| test_endpoint | public | POST /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id}/test |
| update_endpoint | public | PATCH /v1/workspaces/{workspace_id}/webhook-endpoints/{endpoint_id} |

## Retries

Retries are on by default and apply only to calls that are safe to repeat. The contract's
`x-msgmcp-retry` on each operation decides, so the SDK never works it out from the method or the
key:

| Call | Class | On a 429, a 5xx or a network failure |
|---|---|---|
| `GET` | `safe` | retried |
| `POST` whose `Idempotency-Key` the server deduplicates | `keyed` | retried with the same key and body bytes |
| any other `POST`, `PUT`, `PATCH`, `DELETE` | `never` | one attempt, whatever the settings say |

- Two retries by default (three attempts), 0-5 allowed. The wait before retry n is uniformly random
  in `[base/2, base]` with `base = min(8 s, 500 ms x 2^(n-1))`.
- `Retry-After` in delta-seconds raises the wait. A wait above 30 s, or past the deadline, is not
  taken: the failure returns at once with its Retry-After. An HTTP-date is ignored.
- A retried call has a total deadline from its first attempt: 60 s by default, 90 s at most. Each
  attempt gets at most what remains. With zero retries the deadline does not apply, so a single
  attempt longer than 90 s needs zero retries.
- A P1 guidance of `retryable: false` stops the retries; `retryable: true` widens nothing, so a
  409 `idempotency_in_progress` returns at once for you to read the state.
- The key is made once per call, the body is encoded once, and every failure reports the key and
  how many attempts the call started.

The idempotency key deduplicates acceptance of a request. It does not make delivery exactly-once.

Set it with `MsgmcpClient(..., max_retries=, total_timeout=)` or `MsgmcpApiClient(..., max_retries=,
total_timeout=)`, in seconds, and per call with the `max_retries=` keyword of every generated
method, which wins. `max_retries=0` restores one attempt per call. Python has no call-cancel API, so
a wait is bounded by the total deadline only.

The paths outside the generated operations (`download` of the exports through the legacy transport)
send one attempt. A custom `exchange` that ignores its deadline may run an attempt longer than its
share; a new attempt still starts only inside the total deadline.

## Semantics (identical to the TypeScript and Java SDKs)

- **Idempotency.** `send`, `create_media` and `create_quote` require a caller-supplied
  `Idempotency-Key` (1-128 visible ASCII), as does every generated operation that declares one
  (`idempotency_key=`; a call without it raises `ValidationError` before anything is sent).
  After any ambiguous failure, reconcile with the same persisted key; minting a new key can
  duplicate an effect. Message sends (SMS, 알림톡, RCS) always need the caller's key.
- **Optional email key.** The email writes (`emails_send`, `emails_batch`, `emails_update`,
  `emails_cancel`, `domains_create`, `suppressions_create`, `templates_create`,
  `templates_versions_create`, `templates_test`) take an optional `idempotency_key=` (1-256
  visible ASCII, as Resend does). A supplied key is sent verbatim. When it is omitted the SDK
  generates a lowercase UUID v4 for that call and repeats it on every attempt. Every
  failure after the request is built reports the key on the error as `error.idempotency_key`
  (the caller's or the generated one, `None` when no key was sent): to retry an ambiguous
  failure (`NetworkError`, a 5xx) safely, call again with that key, or supply your own key up
  front.
- **Safe retries, no redirects.** See Retries above. A 3xx is a
  `RedirectError` (a `ProtocolError` with the status); `http.client` is used directly so no redirect, repeat, proxy or decompression
  happens implicitly.
- **Explicit origins.** Public and P5 origins are separate; each must be `https://host[:port]`
  (plain HTTP only for `localhost`, `127.0.0.1`, `[::1]`) with no credentials, path, query or
  fragment. Every path value (including the bound workspace) is percent-encoded byte by byte
  outside `A-Z a-z 0-9 - . _ ~`, and empty or dot segments are refused, so an input can never
  change the authority or route. The hand-written methods additionally refuse `/ \ ? # %`.
- **Bounded, strict answers.** Each answer is limited to the operation's
  `x-msgmcp-max-response-bytes` (4 MiB when it declares none, `ResponseTooLargeError`) and its
  JSON depth/token caps, and parsed strictly (duplicate members, NaN, invalid UTF-8 and lone
  surrogates are refused: `DecodeError` with `code`); declared shapes are checked and a body that
  echoes a credential is refused. Request bodies are canonical JSON (no case-colliding keys)
  within the operation's `x-msgmcp-max-body-bytes`. Exports are limited to 8 MiB compressed
  and 32 MiB expanded; the six canonical XLSX parts, their CRCs, the four fixed manifest
  documents and the worksheet frame are checked (row-level reconciliation stays in the Java SDK).
- **Timeouts.** 10-second connect timeout and a configurable overall deadline (default 30 s).
- **Errors.** `MsgmcpError` (kind `validation`/`http`/`network`/`protocol`, `status`, `code`,
  `request_id`) with subclasses `ValidationError`, `HttpError`, `NetworkError`, `ProtocolError`,
  `SendAuthRequiredError` (`reason`, `sender_id`, `bulk`), `PostApprovalPendingError`
  (`approval_id`, `expires_at`, `replayed`), `ForeignAccessDeniedError` (`reason`) and
  `BodySearchNotEnabledError`. Codes such as `content_held`, `content_blocked`,
  `content_hold_failed`, `post_approval_rate_limited` and `send_body_noncanonical` arrive as
  `HttpError.code` with `envelope` (`p1`, `p2`, `error_string`), `request_id` (body or
  `X-Request-Id`) and `retry_after` (seconds); a code the operation does not declare is
  `http_error`. Errors never carry the key, a URL,
  request data, upstream prose or the original exception.

## CRM ingest, identity tokens and webhooks

```python
from msgmcp import CrmIngestClient, sign_identity_token, verify_webhook_signature

crm = CrmIngestClient(public_origin, "msk_ev_<id>.<secret>")      # max_retries=0 by default
sent = crm.track({"event": "order.completed", "user_id": "user-42", "properties": {"total": 39000}})
result = crm.batch([{"type": "identify", "user_id": "user-42", "traits": {"plan": "pro"}}])

token = sign_identity_token("user-42", workspace_id, 3600, identity_secret, "ik_0123456789abcdef")

authentic = verify_webhook_signature(raw_body, endpoint_secret, headers=request_headers)
```

Ingest items are checked locally in the contract's precedence order (a refused single call
raises `ValidationError` with the contract code); event ids and timestamps are minted when
absent and returned. `batch` cuts requests at 500 items / 512 KB, maps refusals to caller
indexes, and on a request-level failure stops and returns the remaining indexes as `unsent`
with the error. Retries are opt-in (`max_retries` 0-10, 429/5xx/network only, contract backoff),
which is safe because ingest deduplicates on event id. Identity tokens are byte-identical to the
other SDKs. Both pass the shared CRM test vectors.

Webhook verification signs `<Msgmcp-Timestamp>.<raw body>` with HMAC-SHA256 keyed by the whole
`whsec_` secret; any matching `v1=` entry is accepted within 300 seconds by default. Anything that
arrived with the request answers `False`; only caller misuse (malformed secret, non-bytes
payload, negative tolerance, both header forms) raises `ValidationError`.

## License

Apache License 2.0; see `LICENSE`. Copyright 2026 주식회사 메시지오 (Messagio Inc.).
