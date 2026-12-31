# Official Maximo Documentation Verification

**Audited record:** `EVIDENCE_REPORT.md`, especially sections 1-8 and the message catalogue in section 14.  
**Audit date:** 30 December 2026.  
**Primary sources:** official IBM Documentation for IBM Maximo Asset Management 7.6.1. The public MAM 7.6.1 topic pages link to the `SSLKT6_7.6.1.2` documentation tree, matching the sandbox version. Newer Maximo Manage Continuous Delivery pages were not used to settle 7.6.1.2 behavior.  
**Method:** map each documented rule or limitation in the report to the official page that states it. Exact sandbox values, record IDs, message wording, and UI edge cases are kept as lab observations.

## 1. Overall Result

The official documentation supports the report's core control model:

- At least one authorized site is required before a purchase contract can be approved.
- Blanket release purchase orders require an approved blanket contract whose Start and End dates include the current date and whose `Create Release` property is selected.
- Maximo distinguishes the contract's overall spending limit from the Maximum Release Amount tracked for each release PO and checks that sufficient funds remain when approving a release PO.
- Price contracts supply agreed prices to requisition and purchase order lines.
- Contract quantity and price editability is governed by `Change Quantity on Use` and `Change Price on Use`.
- Contract revisions duplicate the contract into a new revision; approving the revision makes the predecessor unavailable for use.
- Receipt tolerances permit receipts above the ordered quantity or amount within the configured limit.
- Invoice matching checks receipts and receipt-required lines, and invoice price/tax/service tolerances are configurable.
- REST integration uses object structures with user/group/object-structure authorization and inbound field restrictions.

No recorded lab value or observed UI/API behavior is disproved by the documentation. The observations remain evidence for this sandbox. However, the documentation exposed **one direct behavioral contradiction in the report's wording and one major configuration-inspection gap**:

1. **PR editability flags were described too narrowly.** The report said the contract-line flags apply to PO-line use and that copied linked-PR fields stayed read-only regardless. Documented behavior applies `Change Quantity on Use` and `Change Price on Use` to **purchase requisition lines as well as purchase order lines** [D10][D11]. The linked PRICE-contract results remain test-local observations, but the general rule in the report was wrong and has been corrected.
2. **Invoice price variance was assessed in the wrong configuration area.** The report inspected Organization Purchasing Options > Invoice Options and found no tolerance settings. Official documentation confirms that options page contains only three settings [D24]. It places invoice price, tax, and service tolerances in **Security Groups > Limits and Tolerances** [D21][D22]. Invoice tolerance and matching controls are defined through `IVTOL` and `IVMATCH` [D23]. Neither was inspected. The observed 10% price-over approval therefore does not establish that native Maximo lacks a price-variance control. It also does not establish that none exists "by default". This approval demonstrates behavior under the tested Security Group and switch configuration. The report's executive conclusion and section 6.2 have been corrected.

## 2. Corrections Applied to the Evidence Report

| Report location | Original issue | Official evidence | Change made |
|---|---|---|---|
| Executive item 3; sections 6.1-6.2 | Treated approval of a 10% price-over invoice as evidence that price variance is not hard-blocked by default and that no knob was found | Price must fall within an administrator-defined range in the Security Groups Limits and Tolerances tab [D21][D22]; `IVTOL` controls invoice tolerance checking and `IVMATCH` controls match validation [D23] | Narrowed the finding to the tested configuration and recorded the uninspected controls |
| Section 4.2 | "The flags apply to PO-line use"; linked PR rows stayed read-only regardless | Both flags govern quantity/price editing on **PR lines** [D10] and **PO lines** [D11] | Corrected the general rule; retained the linked-PR observation as test-local and requiring retest with recorded flag values |
| Section 4.5 | Presented partial mixed-PR conversion without noting its conflict with documented conversion behavior | All unassigned lines not flagged Copy to RFQ/Contract are copied; PR becomes closed when all lines are assigned [D13] | Reframed as a defect candidate in tension with documented behavior pending reproduction |
| Section 2.5 | Implied `*CTREFF`/`*CTREXD` are predefined escalations | 7.6.1.2 Administering says predefined escalations require activation and lists `PURCTREFF`; it lists no expiry-status escalation [D32] | Distinguished sandbox escalation records from documented predefined escalations |
| Section 3.3 | Did not state revision 1's approval state when PO 1120 failed | Rev 0 remains APPR and valid while rev 1 is PNDREV; after rev 1 is approved, rev 0 becomes REVISD and unavailable [D7][D8] | Made explicit that rev 1 was APPR before PO 1120 approval was rejected |
| Section 8.3 | "UI read-only" could be confused with a security Data Restriction | Integration treats objects/attributes marked read-only or hidden as query-only [D29]; inbound fields can also be restricted per object structure [D31] | Clarified that PO 1125 was read-only through UI/application editability, not a security Data Restriction |
| Section 2.1 | Presented the type-by-type lock table and PURCHASE release path as documented baseline | Docs describe release POs from approved, current blanket contracts with Create Release selected [D3][D4] | Labeled per-type lock states and PURCHASE-with-flag releases as sandbox findings |

## 3. Claim Verification

Verdicts: **Supported** means the official docs explicitly state the rule. **Supported in substance** means they state the governing rule but not the exact message or numeric example. **Test-only / not specified** means the docs neither confirm nor contradict the observation. **Corrected** means the report wording conflicted with or omitted documented behavior.

| Report area | Claim checked | Official documentation | Verdict |
|---|---|---|---|
| 2.2 Contract approval | Approval requires at least one authorized site | "Before you can approve a purchase contract, you must have at least one authorized site." [D1] | Supported |
| 2.1 Contract types | Blanket, price, and purchase contracts have distinct purposes; type is explicitly selected | Contract types and descriptions [D2]; type set by explicit selection, not description | Supported |
| 2.1 Release routing | Current, approved blanket with `Create Release` can create release POs | Conditions: approved blanket; Start/End include current date; Create Release selected [D3][D4] | Supported |
| 2.1 Type locking | BLANKET locked true, PRICE locked false, PURCHASE editable; PURCHASE can create release POs | Not stated on the reviewed pages; release POs are documented under blanket contracts [D3][D4] | Test-only; report labeled as sandbox finding |
| 2.1 Price contracts | PRICE supplies pricing to PR/RFQ/PO lines | Application refers to price contract when entering items on RFQ, PR, or PO line [D5] | Supported |
| 2.3 Release site/vendor | Release Charge Values defaults to user's insert site; blank vendor on unauthorized site | Not addressed by reviewed pages | Test/inferred; report already marks downstream behavior Inferred |
| 2.4 Status guards | Lines editable only in Draft, Waiting on Approval, Pending Revision | Status descriptions give DRAFT editable, WAPPR modifiable, PNDREV limited editing [D6] | Supported in substance; exact BMXAA0739E text not in product docs |
| 2.4 Type change | Cannot change type when lines exist | Not addressed | Test-only; exact message not in product docs |
| 2.5 Dates | Release creation requires Start/End include current date; WSTART for future Start | [D3][D4]; WSTART and EXPIRED definitions [D6] | Supported |
| 2.5 Expired PRICE selection | Expired PRICE cannot populate PR lines | PR contract reference/price lookup is documented [D5][D12], but the expiry rejection is not | Test-only; consistent with status model |
| 2.5 Escalations | `*CTREFF`/`*CTREXD` inactive; no automatic promotion/expiry | Predefined escalations need activation; documented purchase-contract escalation is `PURCTREFF`; no expiry escalation listed [D32] | Corrected wording; exact sandbox escalation names are observational |
| 3.1 Limits | Maximum Release Amount is separate from overall Maximum Amount | Both limits described [D2]; each release cost tracked against Maximum Release Amount [D3]; approval checks sufficient funds remain [D4] | Supported at rule level |
| 3.1 Pretax/hard behavior | Limits compare pretax cost; over-limit is a hard error | Docs do not specify tax treatment or exact hard-error rules | Test-only; consistent with observed numeric excess and approval check |
| 3.1 Can Exceed | Checked produces warning/override; unchecked hard-blocks | Reviewed docs do not mention Can Exceed Amount or an override warning | Test-only / not specified |
| 3.1 Exact maximum | $500 committed + $500 candidate passes $1,000 maximum | "sufficient funds remain to cover the total cost" [D4] is consistent with equality | Test-only; not contradicted |
| 3.1 Cancellation | Canceling approved, unreceived release removes committed cost and restores remaining | Not addressed by reviewed release-cost pages | Test-only |
| 3.2 Release expiry | Creation checks expiry; approval of existing release does not | Creation conditions explicitly include current date [D3]; approval docs mention funds/revision checks, not another date check [D4][D9] | Creation supported; no approval recheck is test-only and not contradicted |
| 3.3 Revision check | Approval fails after rev 0 became unavailable | Approving rev 1 makes rev 0 REVISD and no longer usable [D7]; PO approval validates contract revisions and has a bypass option [D9] | Supported in substance |
| 3.4 PR-to-PO conversion | Existing PR approved and converted after contract expiry | Not addressed by reviewed pages | Test-only |
| 4.1 Copying | Contract items copied with contract references/prices into PR lines | [D10]; contract items also copied to PO lines [D11] | Supported |
| 4.1 Snapshot retention | Existing PO retains copied qty after later revision; copies not live-linked | Revisions duplicate contract data into a new revision [D7]; no explicit immutability guarantee for existing PO copies found | Observed retention; consistent but not explicitly documented |
| 4.2 Adjustment flags | Four independent PO qty/price permission combinations | Flags govern changeability of quantity and price on PO lines [D11] | Supported |
| 4.2 Flags on PR | Report previously said flags apply only to PO-line use | Same docs explicitly apply flags to PR lines [D10] | **Corrected** |
| 4.3 Multiple contracts | View Contracts lets user select among matching contracts; prices then populate | Auto-population for vendor/item; when multiple contracts exist, select from View Contracts [D12] | Supported mechanism; overlap governance is policy inference |
| 4.4 Price-lock bypass | Clearing reference unlocks qty/cost and allows below-contract price | Docs tie contract pricing and flag-based editing to a referenced contract [D10][D12]; no documented promise to re-resolve after clearing reference | Observed control gap; not contradicted |
| 4.5 Mixed PR conversion | Only unlinked line copied; PR closes with linked line unassigned | All unassigned lines not flagged Copy to RFQ/Contract are copied; PR becomes closed when all lines are assigned [D13] | **In tension with docs; defect candidate pending reproduction** |
| 5.1 Receipt tolerance | Within tolerance, over-receipt allowed; beyond tolerance user may receive allowed tolerance quantity | Receiving materials/services allow accepting up to tolerance or part of order [D15][D16] | Supported in substance |
| 5.1 Percent/flat behavior | Percent derives tolerance qty; flat qty applies when percent null; saving percent overwrites qty | Docs describe tolerance as percentage/quantity/amount [D15][D16][D18], but not the exact derivation/overwrite rule | Test-only |
| 5.2 Amount tolerance | Service line supports amount tolerance; over-tolerance cost reduced to allowed amount; return restores net cost | Receipt tolerance can limit quantity or amount for service/standard-service lines [D17]; services can be lump sum or qty/unit cost [D18]; service returns supported [D19] | Supported in substance for tolerance/return mechanics; UI editability rules test-only |
| 6.1 Invoice matching | Invoice qty equal to or below receipt qty matches; over qty/order/PO total produces warning/no match; Receipt Required checked before approval | [D20][D21][D25] | Supported |
| 6.1 Price-over invoice | Invoice price may differ from PO price and still be approved inside configured range; difference is calculated/applied | [D21] | **Consistent, but report previously omitted the documented tolerance controls; corrected** |
| 6.2 Invoice Options | Organization Invoice Options has only G/L date, financial period, max consignment lines | Official page lists exactly those three settings [D24] | Supported |
| 6.2 Tolerance control location | Report implied no native tolerance knob was found | Security Groups > Limits and Tolerances defines upper/lower invoice, tax, and service tolerances by amount or percent [D21][D22]; IVTOL/IVMATCH switches control invoice approval validation [D23] | **Inspection gap; corrected** |
| 6.3 Contract-ceiling breach | $300 contract maximum did not prevent $400 receipt/invoice inside receipt tolerance | Receipt tolerance allows receipt/invoicing within tolerance [D15][D16][D17]; reviewed docs do not state that contract Maximum Amount is rechecked at receipt or invoice approval | Observed gap; not contradicted; revalidation not documented |
| 7 Required Date | Required Date outside contract window not rejected on PR/PO approval | No validation of Required Date against contract Start/End or Ordered Date found in reviewed docs | Negative test finding not contradicted; product docs do not state such a rule |
| 8.1 REST authorization | Generic MXPO denied; MXAPIPO and MXAPICONTRACT accessible under authenticated user | Object-structure authorization is configurable; API key permissions follow the associated user [D28][D29][D30] | Specific result test-only; consistent with object-structure authorization |
| 8.2 Raw REST writes | Raw internal IDs/type/status/nested lines accepted; UI-level release rules not enforced on direct writes | Object structures support Create/Update/Delete/Sync/Query [D30]; persistent fields included by default and inbound processing writes included fields unless restricted [D31] | Observed behavior; docs do not promise all UI invariants on direct writes, nor explicitly allow bypass |
| 8.3 Read-only line patch | Copied line read-only in UI was modified through API | Inbound integration respects read-only/hidden **security** restrictions as query-only [D29]; field restrictions per object structure [D31]. UI-only editability flags are not the same security restriction | Observed; classify as UI/API enforcement gap, not contradiction with security model |
| 8.4 Off-ledger records | Raw API-created REL/raw-reference POs absent from release-cost ledger and budget | Docs define release POs through the contract release flow and track committed costs [D3][D4]; behavior for raw API-created records is not specified | Observed; consistent with missing release linkage but not explicitly documented |

## 4. Message Catalogue Verification

The exact BMXAA long messages in section 14 were **not found in the reviewed IBM Maximo 7.6.1 product documentation**. They remain valid as observed sandbox/API outputs, not as quotations copied from IBM Documentation. Product docs support the underlying rule for many codes, but do not publish the catalogue text or wrapper/detail pairing used by the report.

Supplementary official IBM Support material corroborates these message strings or behaviors:

| Code | Official IBM Support evidence | What it corroborates |
|---|---|---|
| `BMXAA7883W` | "From the Maximo Support Desk - The Functionality of the Question Mark Icon When It Appears With a Value in a Field" [S1] quotes the message, including the offered corrected quantity, and explains that OK populates the allowed tolerance value | Corrective prompt and cap-to-allowed-maximum behavior; exact quantities in the report are lab-specific |
| `BMXAA5827W` | "Warning If Received Quantities Exceed the Ordered Quantity" [S2] quotes the message and says a warning appears when receipt exceeds ordered quantity | Advisory/warning classification; actual allowed overage is governed by receipt tolerance [D15][D16] |
| `BMXAA1981E` | IBM Support Q&A "BMXAA1981E Validation Error..." [S3] states invoice quantity may not exceed received quantity and the validation is system-enforced | Hard receipt-quantity guard |
| `BMXAA1993E` | IBM APAR `IJ11244` [S4] quotes `BMXAA2013E` wrapper and `BMXAA1993E` no-matching-receipts detail | Receipt-required guard and wrapper/detail pairing |

For `BMXAA7884`, no official IBM Documentation or IBM Support page quoting that code was located in this audit. It remains a lab observation from the sandbox receipt prompt. The other code strings, exact numeric values, `E` suffix behavior, and wrapper relationships in section 14 remain sandbox observations unless an IBM Support page is added later.

## 5. Documentation Coverage Limits

- IBM product documentation describes intended rules and configurable controls; it does not enumerate every runtime edge case or database/API state transition. Absence from the docs does not invalidate a tested observation.
- Exact record IDs, dates, amounts, tax calculations, UI field enable/disable timing, escalation activity, object-structure access outcomes, and API PATCH results are environment-specific. They were not expected to appear verbatim in product docs.
- The external IBM docs reviewed are for MAM 7.6.1 and map to `SSLKT6_7.6.1.2`. Newer Maximo Manage Continuous Delivery pages can differ and were not used to override 7.6.1.2 findings.
- Required Date validation, approval-time expiry recheck, receipt/invoice revalidation of contract ceilings, and REST behavior for malformed raw linkage are areas where the docs are silent. The report should retain those as empirical findings. It should not claim they are documented IBM guarantees or documented defects.

## 6. Official Sources

### IBM Maximo Asset Management 7.6.1 Documentation

- [D1] [Purchase Contracts application](https://www.ibm.com/docs/en/mam/7.6.1?topic=module-purchase-contracts-application)
- [D2] [Creating purchase contracts](https://www.ibm.com/docs/en/mam/7.6.1?topic=application-creating-purchase-contracts)
- [D3] [Release purchase orders](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-release-purchase-orders)
- [D4] [Blanket contracts](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-blanket-contracts)
- [D5] [Price contracts](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-price-contracts)
- [D6] [Contract statuses](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-contract-statuses)
- [D7] [Contract revisions](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-contract-revisions)
- [D8] [Revising contracts](https://www.ibm.com/docs/en/mam/7.6.1?topic=contracts-revising)
- [D9] [Approval of purchase orders](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-approval-purchase-orders)
- [D10] [Viewing contract items](https://www.ibm.com/docs/en/mam/7.6.1?topic=requisitions-viewing-contract-items)
- [D11] [Adding contract items to purchase orders](https://www.ibm.com/docs/en/mam/7.6.1?topic=orders-adding-contract-items-purchase)
- [D12] [Referencing contracts on purchase requisitions](https://www.ibm.com/docs/en/mam/7.6.1?topic=requisitions-referencing-contracts-purchase)
- [D13] [Creating purchase orders from purchase requisitions](https://www.ibm.com/docs/en/mam/7.6.1?topic=requisitions-creating-purchase-orders-from-purchase)
- [D14] [Authorizing sites with contracts](https://www.ibm.com/docs/en/mam/7.6.1?topic=contracts-authorizing-sites)
- [D15] [Receiving materials](https://www.ibm.com/docs/en/mam/7.6.1?topic=items-receiving-materials)
- [D16] [Receiving services](https://www.ibm.com/docs/en/mam/7.6.1?topic=items-receiving-services)
- [D17] [Receipt tolerances and invoice lines](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-receipt-tolerances-invoice-lines)
- [D18] [Service receipts](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-service-receipts)
- [D19] [Returning services](https://www.ibm.com/docs/en/mam/7.6.1?topic=items-returning-services)
- [D20] [Quantity field and automatic matches](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-quantity-field-automatic-matches)
- [D21] [Invoice statuses](https://www.ibm.com/docs/en/mam/7.6.1?topic=overview-invoice-statuses)
- [D22] [Security-group tolerances](https://www.ibm.com/docs/en/mam/7.6.1?topic=SSLKT6_7.6.1.2%2Fcom.ibm.mbs.doc%2Fsecurgroup%2Ft_specify_purch_limits_tolerances_sec_groups.htm)
- [D23] [Invoice collaboration switches](https://www.ibm.com/docs/en/mam/7.6.1?topic=switches-invoice-collaboration)
- [D24] [Specifying options for invoices](https://www.ibm.com/docs/en/mam/7.6.1?topic=options-specifying-invoices)
- [D25] [Copying purchase order line items to invoices](https://www.ibm.com/docs/en/mam/7.6.1?topic=lines-copying-purchase-order-line-items-invoices)
- [D26] [Integration APIs](https://www.ibm.com/docs/en/mam/7.6.1?topic=applications-integration-apis)
- [D27] [Data import and export with REST API](https://www.ibm.com/docs/en/mam/7.6.1?topic=apis-data-import-export-rest-api)
- [D28] [API keys](https://www.ibm.com/docs/en/mam/7.6.1?topic=components-api-keys)
- [D29] [Authorization security](https://www.ibm.com/docs/en/mam/7.6.1?topic=security-authorization)
- [D30] [Object structures](https://www.ibm.com/docs/en/mam/7.6.1?topic=components-object-structures)
- [D31] [Setting restrictions on fields for inbound messages](https://www.ibm.com/docs/en/mam/7.6.1?topic=structure-setting-restrictions-fields-inbound-messages)
- [D32] [7.6.1.2 Administering](https://www.ibm.com/docs/en/SSLKT6_7.6.1.2/com.ibm.mbs.doc/pdf_mbs_sysadmin.pdf) - predefined escalation activation and `PURCTREFF`

### Supplementary IBM Support Sources

These are official IBM Support pages, not the product documentation set. They are used only to corroborate message text or behavior that the product documentation does not quote. Their listed affected versions differ, so they are supplementary only and are not treated as normative 7.6.1.2 statements.

- [S1] [From the Maximo Support Desk - The Functionality of the Question Mark Icon When It Appears With a Value in a Field](https://www.ibm.com/support/pages/maximo-support-desk-functionality-question-mark-icon-when-it-appears-value-field)
- [S2] [Warning If Received Quantities Exceed the Ordered Quantity](https://www.ibm.com/support/pages/warning-if-received-quantities-exceed-ordered-quantity)
- [S3] [BMXAA1981E Validation Error in IBM Maximo When Invoice Quantity Exceeds Received Quantity on a Purchase Order](https://www.ibm.com/support/pages/bmxaa1981e-validation-error-ibm-maximo-when-invoice-quantity-exceeds-received-quantity-purchase-order)
- [S4] [IBM APAR IJ11244: Unable to approve invoice with matching receipts](https://www.ibm.com/support/pages/apar/IJ11244)
