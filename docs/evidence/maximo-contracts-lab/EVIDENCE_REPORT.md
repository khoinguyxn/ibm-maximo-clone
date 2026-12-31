# Maximo 7.6.1.2 Purchase Contracts and Procurement Controls - Evidence Report

**Date range:** 28-30 December 2026 (Asia/Saigon)  
**Environment:** Self-learning Maximo 7.6.1.2 sandbox VM, organization EAGLENA, vendor IR, existing item 145-5481 and existing sites/addresses such as BEDFORD, NASHUA, DENVER, HARTFORD.  
**Method:** Maximo UI tests using dummy records, plus read-only REST verification and a controlled MXAPIPO API test block. No application configuration, workflow, or automation script was changed. API writes stopped after the user's instruction.  
**Classification:** Findings are marked **Tested**, **Inferred**, or **Untested**. The companion `features/purchase_contracts_guardrails.feature` contains atomic Gherkin scenarios for the tested behaviors. A citation-backed official documentation check is in `OFFICIAL_DOC_VERIFICATION.md`.

## 1. Executive Conclusion

Native Maximo enforces several important procurement controls, but not as one complete hard-control framework.

### Strong Native Controls

- Contract approval requires at least one authorized site.
- Contract line/type integrity is protected.
- Expired contracts cannot be used to create new releases or to seed PR lines from contract items.
- Release POs respect inclusive contract dates when created.
- Maximum Release Amount is a hard per-release approval limit compared on pretax cost.
- Maximum Amount is a hard aggregate approval limit when `Can Exceed Amount?` is unchecked; when checked it is a warning with an explicit override. The boundary is inclusive: committed $500 plus a candidate $500 passed against a $1,000 maximum.
- Only approved/committed release cost consumes contract ceiling for subsequent approvals; WAPPR releases are shown as uncommitted but do not reserve the ceiling.
- Cancelling an approved release before receipt or invoice removes it from committed cost and restores the contract's Amount Remaining.
- Quantity-based invoice checks against received quantity and the receipt-required gate are enforced.
- Contract lines are copied from the selected revision; copies are not live-linked.

### Confirmed Gaps or Policy Risks

1. **Expiry is not rechecked at approval on release-PO and PR-conversion paths.** An existing release PO, and an existing PR with its later PO, could be approved after the contract End Date passed while the unrevised contract remained APPR. This is path-dependent: the user separately tested manual PO references and observed expiry enforcement at approval.
2. **Receipt tolerance can breach a hard Maximum Amount after approval.** A $200 order against a hard $300 ceiling was received at $400 within 100% tolerance, and the resulting $424 invoice was approved and paid.
3. **A 10% price-over invoice was approved under the tested configuration.** It had a negative Uninvoiced Total. Official documentation places invoice price, tax, and service tolerances in **Security Groups > Limits and Tolerances** and defines IVTOL/IVMATCH switches; those settings were not inspected. Organization Purchasing Options > Invoice Options contains only the three documented options. The approval therefore demonstrates configured behavior, not the absence of a native tolerance control.
4. **Contract-price lock is removable on a PR line.** Clearing Contract Reference unlocked quantity/cost fields; an arbitrary $80 price persisted and reached an approved PO with no contract reference.
5. **Mixed linked/unlinked PR conversion stranded a line.** Whole-PR Create PO copied only the unlinked line into PO 1149 and closed the PR while leaving its contract-linked $100 line without a PO.
6. **Privileged REST writes bypass UI integrity.** Internal `contractrefid`, `potype`, `status`, and copied line price/quantity were writable through MXAPIPO. Approved forged POs with only the raw internal link did not appear in contract Release Costs and consumed no budget.
7. **Multiple active PRICE contracts can overlap on the same vendor/item/site with different prices.** Native Maximo treats the selected contract as authoritative, creating a master-data/governance ambiguity rather than an editable-price defect.

## 2. Contract Types, Routing, Status, and Integrity

### 2.1 Create Release Routing - Tested

In this sandbox, the observed routing control was the contract's **Create Release?** flag, not BLANKET type alone.

| Contract type | Create Release? | Result |
|---|---|---|
| BLANKET | Locked true | Native Create Release PO available; excluded from manual PO contract lookup |
| PRICE | Locked false | No release PO; supplies agreed prices to PR/manual reference |
| PURCHASE | Editable optional | True enables release POs; false uses manual PO reference |

Evidence: PURCHASE contract 1092 with optional flag enabled produced release POs 1134-1136. PRICE contract 1098 showed Create Release false and no usable monetary limit fields. BLANKET contracts 1074/1076/1100 produced release POs.

Official documentation describes release POs for approved blanket contracts whose dates include the current date and whose Create Release property is selected. It does not document the per-type lock table above or a PURCHASE contract producing release POs; those are sandbox observations.

Manual PO references to PRICE/PURCHASE copied lines and prices read-only in the UI. The user separately tested manual PO approval and observed checks for contract status, authorized site, and expiry. This differs from the release-PO approval path (contract 1086 / PO 1121) and the existing PR-to-PO conversion path (contract 1096 / PR 1052 / PO 1157), neither of which rechecked expiry. Observed expiry enforcement is therefore **path-dependent**; see sections 3.2 and 3.4. No atomic scenario currently covers manual PO expiry at approval. Explicit REST `contractrefnum` attachment to a release-enabled contract was rejected with BMXAA3326E.

### 2.2 Approval and Authorized Sites - Tested

- PURCHASE 1073: DRAFT -> APPR after site authorization.
- BLANKET 1074: DRAFT -> APPR; later revisions PNDREV -> APPR.
- PRICE: DRAFT -> APPR after site authorization, with no success banner.
- Zero authorized sites rejects approval with BMXAA0776E and BMXAA0780E. Exact message: "The contract must be authorized to be used in at least one site. Use the Authorize Sites action to authorize the contract for a site."
- PURCHASE/BLANKET success displayed BMXAA0777E: "Contract [ID] status changed to APPR."

### 2.3 Downstream Site Behavior - Tested

Release Charge Values Site defaults to the user's Default Insert Site, not to an authorized site on the contract.

- Contract 1088 rev 0 authorized DENVER only; MAXADMIN default BEDFORD. Release dialog showed BEDFORD, Vendor blank, Vendor lookup zero rows, and BMXAA6229E "Please specify a vendor." blocked progress.
- Adding BEDFORD to 1088 rev 1 restored Vendor IR and Ingersoll-Rand Company in the dialog.
- Contract 1089 authorized DENVER/HARTFORD/NASHUA. With default BEDFORD, vendor was blank. Changing MAXADMIN default to NASHUA populated Vendor IR and allowed PO 1125 at NASHUA.
- MAXADMIN default insert site was later restored to BEDFORD.

**Inferred:** The zero-vendor result is an indirect downstream site-authorization enforcement; no explicit "contract not authorized for this site" message was reached through normal release creation.

### 2.4 Integrity Guards - Tested

- Add line after approval: BMXAA0739E "Contract lines can only be added to contracts that are in a status of Draft, Pending Revision, or Waiting on Approval." (1074)
- Change type with lines: BMXAA0766E "Cannot change the contract type if contract lines are present." (1083)
- Vendor/contract items without vendor: BMXAA3386E "To select vendor or contract items, you must first specify a vendor."
- Release creation without vendor: BMXAA6229E "Please specify a vendor."

### 2.5 Dates and Escalations - Tested / Inferred

- Start Date today and End Date today are usable; day boundaries are inclusive. Exact 00:00:00/23:59:59 clock times are **inferred** from date-only input.
- Expired contract 1077 new release rejected BMXAA0775E "The contract is not currently active. Please select a valid contract."
- Future-start 1079 status WSTART; release rejected BMXAA0767E "The contract must be approved before a release purchase order can be created."
- Expired PRICE selection rejected "Please enter an approved contract. (BMXAA3324)"; no PR created.
- Sandbox escalation records named `*CTREFF` (start promotion) and `*CTREXD` (expiry) were inactive. Therefore status APPR can remain after End Date, and WSTART is not auto-promoted. Official 7.6.1.2 Administering documentation says predefined escalations must be activated and lists the start escalation `PURCTREFF`; it does not list an expiry-status escalation. Treat the exact sandbox names separately from documented predefined escalations.

## 3. Release PO Approval Rules

### 3.1 Financial Limits - Tested

**Maximum Release Amount (hard per release, pretax):** Contract 1074 rev 2 cap 500. PO 1114 qty 6 x $100 = $600 pretax, tax $36, total $636. Approval was rejected with BMXAA3279E and BMXAA3231E. The message reads: "The cost of the release PO exceeds the maximum amount of 500.00 for a single release by 100.00." The $100 excess proves pretax comparison. Under-limit PO 1112 ($100 pretax/$106 total) approved.

**Maximum Amount, Can Exceed checked (advisory):** Contract 1076 max $350. POs 1115 and 1116 each $200 pretax/$212 total. Approving second displayed BMXAA0724W: "Approving this release PO will exceed the maximum value of 350.00 USD of contract 1076 by 50.00 USD. Do you want to proceed?" Confirming with OK allowed APPR. Both later CLOSE with Receipts COMPLETE; Committed Cost $400, Amount Received $400, Amount Remaining -$50.

**Maximum Amount, Can Exceed unchecked (hard aggregate):** Contract 1092 max $150, cap $100, rev 1. PO 1135 approved/closed/received, committed $100. A second release, PO 1136, for another $100 pretax remained WAPPR. Maximo returned BMXAA3229E: "The cost of the release PO exceeds the maximum value of 150.00 USD on the contract by 50.00 USD." $100 committed + $100 candidate = $200 > $150.

**Unapproved releases do not reserve Maximum Amount:** Contract 1100 BLANKET APPR, max $1000, cap $1000, Can Exceed unchecked. PO 1154 $600 pretax/$636 total left WAPPR. Release PO 1155 for $500 pretax/$530 total approved successfully. Before approval ledger showed 2 uncommitted releases costing $1100, committed $0, remaining $1000. After approval: 1 uncommitted $600, 1 committed $500, Amount on Order $500, Amount Received $0, Amount Remaining $500. Therefore the approval sum/lock should count committed/approved costs, not WAPPR.

**Exact contract maximum (inclusive boundary):** Tested on 30 Dec against the same contract 1100. Before editing, PO 1155 was APPR at $500 pretax and PO 1154 was WAPPR at $600. PO 1154 was edited in the UI to quantity 5 at $100. The result was pretax $500, tax $30, total $530. Its first approval retry was rejected only because line 1 lacked a required storeroom (`BMXAA3279E` and `BMXAA3282E`); that was not a financial rejection. After the actual line-level Storeroom was populated (persisted as `CENTRAL`) and saved, approval succeeded at 2026-12-30T11:09:05+07:00. PO 1154 became APPR. View Release Costs after approval showed Total Cost $1,000.00, Number of Uncommitted Releases 0, and Number of Committed Releases 2. It also showed Uncommitted Cost $0.00, Committed Cost $1,000.00, Amount on Order $1,000.00, and Amount Received $0.00. The final fields were Amount Remaining $0.00 and Invoice Variance $0.00. Thus committed $500 plus candidate $500 equals the $1,000 maximum, and Maximo approves without a financial warning or `BMXAA3229E`. PO 1154 retains its original description `TEST-UNAPPR-600-LEFT-WAPPR`; the saved quantity and amount are authoritative.

**Cancelling an approved release:** Tested on 30 Dec. Before cancellation, PO 1154 and PO 1155 were both APPR. Contract 1100 had committed $1,000 and remaining $0. PO 1155 had pretax $500 and total $530, with no receipts or invoices. It was changed through Purchase Orders > Change Status to `Canceled`, with memo `TEST-CANCEL-APPROVED-RELEASE-1155`. Maximo returned `BMXAA3280E - PO 1155 status changed to CAN.` Read-back showed PO 1155 status CAN, description Canceled, history flag true, changed at 2026-12-30T11:28:21+07:00; PO 1154 remained APPR. View Release Costs then showed Total Cost $1,000.00, Uncommitted Releases 0, and Committed Releases 1. It also showed Uncommitted Cost $0.00, Committed Cost $500.00, Amount on Order $500.00, Amount Received $0.00, Amount Remaining $500.00, and Invoice Variance $0.00. The dialog listed PO 1155 with status CAN and total $530 alongside PO 1154 APPR, so the canceled row stays visible but is excluded from committed cost. Cancellation therefore frees the approved release's committed amount. Scope: cancellation of an approved release before receipt or invoice was tested; cancelling after receipt/invoice was not tested.

### 3.2 Expiry at Release Approval - Tested Gap

Contract 1086 BLANKET rev 0 APPR, Start/End 2026-12-28, vendor IR, no revision. PO 1121 was created while active with price $100 pretax/$106 total, status WAPPR. On 2026-12-29:
1. Initial approval failed only because line 1 lacked storeroom location: BMXAA3279E and BMXAA3282E.
2. Setting actual line-level Storeroom to existing PKG and saving resolved the prerequisite.
3. Retry approved PO 1121 to APPR at 2026-12-29T09:17:29+07:00.
4. Read-only API confirmed contract 1086 stayed APPR rev 0 with End Date 2026-12-28.

**Conclusion:** On the release-PO path, the native expiry gate applies at creation and is not rechecked when an already-created release is approved. This does not contradict the user-tested manual PO path, where expiry was checked at approval. Custom Jython/workflow is needed to enforce a consistent expiry rule at approval across both paths.

### 3.3 Revision Status Check - Tested

Contract 1085 rev 0 with future End Date created PO 1120. Rev 1 was approved (APPR) with past End Date; new release creation rejected BMXAA0775E. Approval of existing PO 1120 returned BMXAA5630E. The message reads: "Contract 1085 revision 0 referenced on line 1 is not approved." Official documentation says approving a revision makes the predecessor REVISD and unavailable for use. Pending releases do not automatically migrate when the contract is revised.

### 3.4 Existing PR After Natural Expiry - Tested Gap

Contract 1096 PRICE rev 0 APPR, Start/End 2026-12-29, description "TEST-Existing PR after expiry". PR 1052 was created/requested 2026-12-29 09:23 while valid: WAPPR, site BEDFORD, Contract Reference 1096 rev 0, pretax $100, tax $6, total $106, Required Date blank. On 2026-12-30 at 09:58:
1. Approval succeeded; status APPR, status date 2026-12-30 09:58.
2. Conversion to PO succeeded; created PO 1157 TEST-Existing PR after expiry, site BEDFORD, status APPR, revision 0, total $106, line item 145-5481 qty 1 EACH @ $100, tax $6. Receipt Required checked.
3. PR 1052 subsequently CLOSE.

**Conclusion:** On the existing PR-to-PO conversion path, an already-created PR can be approved and converted after natural expiry. PO 1157 was produced by this conversion, not by a manual PO contract reference. This is the same lifecycle gap as release PO approval. Guardrail must validate at PR approval and PR conversion, and at release-PO approval; any manual-PO check must also be covered consistently.

## 4. Copies, Revisions, and Editability

### 4.1 Snapshot Copying - Tested

- Release PO lines are hard-copied from the contract revision at creation.
- PO 1113 retained qty 1 from rev 1; PO 1114 copied qty 6 from rev 2. Later revision did not rewrite existing copy.
- Pending copied document tied to superseded rev can fail approval (BMXAA5630E).
- PR 1049 copied the line from contract 1075 at $250.00 qty 1 EACH through Choose Contract Items; PR line retained same price/qty and was read-only UI. Contract 1075 is an approved **PURCHASE** contract at revision 0. Its description, `TEST-PRICE-01 agreed price contract`, is only a label and does not determine the contract type.
- Linked-only PR (shown as PR 1056) with contract 1096 at $100 generated PO 1151 (STD ref 1096 rev 0), which reached APPR with qty/price read-only.

### 4.2 Contract-Line Adjustment Flags - Tested

The flags act independently on copied PO lines:

| Change Quantity on Use? | Change Price on Use? | PO quantity | PO unit cost |
|---|---|---|---|
| false | false | read-only | read-only |
| true | false | editable | read-only |
| false | true | read-only | editable |
| true | true | editable | editable |

Evidence: contract 1092 / PO 1134 and user UI checks. PRICE contract 1098: Change Price on Use? forced false/read-only; Change Quantity on Use? editable. On the linked PRICE-contract samples, the copied PR quantity/cost stayed read-only even though Change Quantity on Use appeared editable on the contract. Official documentation applies both flags to **PR lines and PO lines**. This linked-PR observation is test-local. It needs retesting with recorded flag values on PURCHASE or BLANKET contracts. Do not treat it as a contract-type rule until then.

### 4.3 Multi-Contract PR Lines - Tested

With Vendor IR and no header Contract Reference, manually entering item 145-5481 produced BMXAA3376E "More than one contract exists for item 145-5481. Click View Contracts to select a contract." The View Contracts dialog listed 1074, 1076, 1088, 1090, 1096, 1097, 1098; all at $100 except PRICE 1098 at $120.

Per-line selection on one PR worked: line 1 selected PRICE 1098 at $120 tax $7.20; line 2 selected PRICE 1096 at $100 tax $6. Both saved/reloaded with quantity and cost read-only.

**Governance finding:** Two active PRICE contracts 1096 and 1098 cover the same vendor/item/site at different prices. Native controls enforce whichever contract is selected; preventing overlapping conflicting prices is a master-data policy requirement.

### 4.4 Price-Lock Bypass on PR - Tested Gap

On the no-header-contract PR with Vendor IR, line 1 originally linked to PRICE 1098 at $120 and line 2 linked to 1096 at $100:
1. Clearing Contract Reference on line 1 cleared Contract Type/Revision and made quantity/cost fields editable.
2. Unit Cost changed to $80.00, below both active contract prices.
3. Save/reload retained: qty 1 EACH, Unit Cost $80, Line Cost $80, Tax $4.80, Loaded Cost $80, Contract Reference blank. Line 2 remained linked to 1096 at $100. PR pretax total $180, tax $10.80, total $190.80.
4. Whole-PR Create PO generated PO 1149 TEST-PR-NO-CONTRACT, total $84.80, qty 1 @ $80, tax $4.80, no contract reference.
5. PO 1149 reached APPR.

**Conclusion:** Contract-price lock is conditional on presence of Contract Reference. PR save/approval and PO approval do not re-resolve active covering contracts after it is removed. Custom Jython must enforce applicable contract pricing independent of the optional reference field.

### 4.5 Mixed Linked/Unlinked PR Partial Conversion - Tested Gap

The mixed PR was run through whole-PR Create PO. Only the unlinked $80 line was copied into PO 1149. Maximo closed the PR while its contract-linked $100 line remained on the PR with Contract Reference 1096 and no PO. No second PO could be created while closed. A pure linked-only PR converted normally to PO 1151. Official documentation says all unassigned, non-excluded lines are copied and the PR is closed when all lines are assigned. Closing with the linked line unassigned is therefore in tension with documented behavior. Treat this as a defect candidate pending reproduction, not as a normal mixed-state rule. Precise internal cause is not determined.

Read-back also shows PO 1150 STD WAPPR total $106 with description TEST-PR-NO-CONTRACT; its origin was not documented in the test notes and is retained in inventory only.

## 5. Receipt Tolerances

### 5.1 Quantity Tolerance - Tested

- TESTR001: ordered 1 @ $100, tolerance zero. An attempted receipt of 2 prompted BMXAA7883W with this message:
  > A quantity of 2.0 is received against purchase order line 1, exceeding the ordered quantity and receipt tolerance of 1.0 by 1.0.
  > Click OK to receive 1.0.
  Max accepted 1.
- TESTR002: ordered 1, Receipt Tolerance 100% produced quantity tolerance 1; allowed max 2. Request 3 prompted BMXAA7883W to receive 2. A posted total of 2 within tolerance produced advisory BMXAA5827W: exceeds ordered quantity 1 by 1; allowed.
- TESTR003: ordered 1, flat Receipt Tolerance Quantity 5 with percent null; receipt 6 allowed at boundary with BMXAA5827W. Returned +6/-6 to net zero then retried 7; BMXAA7883W capped to 6.0 (excess 1).
- PO 1140: ordered 1, tolerance quantity 5 with percent null. Setting percent 100 and saving overwrote tolerance quantity to 1. Percent is not derived from tolerance quantity. Tolerance Quantity is overwritten from Percent x Ordered Quantity; flat quantity applies only when percent is null.

### 5.2 Amount Tolerance on Service Lines - Tested

On TESTR004 Standard Service line SHRED:
- Quantity 1 made Receipt Tolerance Amount read-only.
- Clearing Quantity enabled Receipt Tolerance Amount; manual qty 1 disables it again without saving (change-event behavior).
- Entering 0 coerces to 1 but leaves Amount editable in that path (edge case).
- Clean saved WAPPR line with qty blank/unit cost blank/line cost 0 reopened with Amount editable; line cost > 0 is not required for UI editability on this VM.
- Persisted direct amount tolerance $100 with qty blank, line cost $500 survived save/reopen.
- Returning to qty 1, unit cost $500, line cost $500 and save/reopen cleared Amount tolerance.
- Receipt Tolerance 10% on line cost $500 produced amount tolerance $50 (qty tolerance blank).
- Service Receipts entered line cost $600 prompted BMXAA7884 to receive adjusted $550 (ordered $500 + tolerance $50; excess $50). Posted $550, Over Received Amount $50, Tax $33. Returning $50 restored Received Cost $500 and COMPLETE receipts.

**Conclusion:** Quantity and amount tolerance are separate line modes. Native messages are adjusting prompts for beyond-tolerance values and advisory warnings for within-tolerance overage.

## 6. Invoice Matching and Contract-Ceiling Breach

### 6.1 Invoice Baseline - Tested

- Exact invoice TESTINV01 on TESTI001: 10 x $50 = $500 + $30 tax = $530; approved APPR; Uninvoiced Total $0.
- Price-over TESTINV02 on TESTI002: 10 x $55 = $550 + $33 tax = $583 against $530 PO; approved APPR with no reported warning; Uninvoiced Total -$53. This is consistent with approval inside an administrator-defined invoice price tolerance; the applicable Security Group tolerance was not inspected.
- Underbilling TESTINV04 on TESTI004: 9 x $50 = $450 + $27 tax = $477; approved APPR; Uninvoiced Total +$53.
- Quantity-over TESTINV03 on TESTI003: 11 invoiced vs 10 received; rejected BMXAA2013E plus BMXAA1981E "sum of all invoice quantities ... exceeds quantity received."
- No-receipt TESTINV05 on TESTI005: rejected BMXAA2013E plus BMXAA1993E "Cannot approve ... because there are no matching receipts."

### 6.2 Organization/Vendor Settings - Inspected

EAGLENA Organizations > More Actions > Purchasing Options contains PO, Contract, Tax, PO Labor, Invoice Options. Invoice Options only has G/L post date update, financial period validation, max consignment lines 40. No price variance or invoice tolerance fields. Vendor IR autoapproveinv=false, vendorsendsinv=false, payonreceipt=false.

Official documentation confirms that Organization Invoice Options contains only those three settings. It places invoice, tax, and service tolerances by amount or percent in **Security Groups > Limits and Tolerances**, and defines the `IVTOL` and `IVMATCH` invoice approval switches. This lab did not inspect the MAXADMIN Security Group tolerance row or those switch values. The observed price-over approval therefore does not establish that Maximo lacks a native price-variance control; inspect those settings before classifying it as a configuration or policy risk.

### 6.3 Contract-Linked Tolerance Breach - Tested Gap

Contract 1097 release-enabled PURCHASE: Can Exceed unchecked, max $300, release cap $300.
- PO 1148 ordered 2 x $100 = $200 pretax, $12 tax, $212 total; approved.
- Line receipt tolerance 100% allowed max 4.
- Receipt 4 posted with BMXAA5827W; PO COMPLETE, Received Cost $400.
- Contract View Release Costs: Total Cost $300, Committed Releases 1, Committed Cost $400, Amount Received $400, Amount Remaining -$100, Invoice Variance $0.
- Invoice 1090 for 4 x $100 = $400 + $24 tax = $424: status PAID, approval #1132, Uninvoiced Total -$212 versus PO total $212.
- Invoice Variance zero because pretax invoice/received both $400.

**Conclusion:** Hard aggregate ceiling at approval does not protect receiving/invoicing. Within receipt tolerance, committed/received cost exceeded the ceiling and the resulting invoice was paid. Custom guardrail needed at receipt/invoice or restrictive tolerance policy.

## 7. Delivery-Date Guardrail - Tested Gap

Contract 1099 PRICE APPR rev 0: Start 2026-12-29, End 2027-01-02. Required Date tests:
- Boundary 2027-01-02: PR 1057 approved APPR, total $106.
- Late 2027-01-05: PR 1058 approved APPR; generated PO 1152 approved APPR total $106.
- Early 2026-12-28: PR 1059 approved APPR; generated PO 1153 approved APPR total $106. PO 1153 Required Date 2026-12-28 is earlier than its Ordered Date 2026-12-29.

No warning or error occurred. Native Maximo does not validate Required Date against contract Start/End on PR/PO approval. Custom guardrail needed. Scope tested Required Date only; other dates such as Vendor Date not tested.

## 8. REST API Integrity Findings

### 8.1 Access and Correctly Blocked Writes - Tested

- Authenticated REST via maxauth; generic /maximo/oslc/os/MXPO returned BMXAA9301E unauthorized for MAXADMIN. MXAPIPO and MXAPICONTRACT accessible.
- Explicit contractrefnum write on ordinary PO create/PATCH for release-enabled BLANKET returned HTTP 400 BMXAA3326E "Contract Create Release flag should be false." No record from failed request.
- MIF/SOAP/CSV import test deferred at user request; SOAP WSDL endpoint tried returned 404. Not tested.

### 8.2 Accepted Privileged Writes - Tested

Using MXAPIPO, accepted raw contractrefid without contractrefnum/rev/release seq; writable potype, status, nested poline creation and updates. API-created:
- TESTAPI1: STD APPR total $0, raw contractrefid 236, no line, no contractrefnum.
- TESTAPI2: REL APPR total $265, qty2 @ $125 line $250 tax $15, raw contractrefid236 only, no contractrefnum/rev/release#.
- TESTAPI3: REL WAPPR total $636, qty6 @ $100 line $600 tax $36, raw contractrefid209 only. Direct status PATCH approved it briefly as STD; after potype changed to REL it reset WAPPR; direct status APPR as REL rejected BMXAA3279E/BMXAA3231E over $500 cap.

### 8.3 UI Read-Only Copied Line Modified - Tested

API PATCH changed UI-created release PO 1125 copied line from qty1/$100/line$100/tax$6/total$106 to qty2/$125/line$250/tax$15/total$265. Restored to original values and WAPPR. Residual rowstamp changes and changedate 2026-12-28T16:01:02+07:00; audit/history may record. The read-only state here was an application/UI editability condition from contract-line use flags, not a security Data Restriction. Official docs say security-level read-only or hidden object fields make inbound integration access query-only; no such security restriction was tested or shown here.

### 8.4 Forged Records Off-Ledger - Tested Read-Only UI

- Contract 1089 View Release Costs listed only native PO1125 (uncommitted1 cost100, committed0). Both TESTAPI1 and TESTAPI2 were absent.
- Contract 1074 View Release Costs listed only native POs1112/1113/1114 (committed100, uncommitted700). No TESTAPI3 row appeared.
- Forged approved REL TESTAPI2 and raw-ref records consume no contract budget and are invisible in release-cost reporting.

## 9. Record Inventory

Read-back was performed read-only on 30 Dec 2026 from MXAPICONTRACT/MXAPIPO. Timestamps were converted to ISO dates in the test notes; statuses below are final observed states. Some contract Description fields are blank in Maximo.

### 9.1 Contract Records (Created/Changed During Lab)

| Contract | Rev | Type | Final status | Description/use |
|---:|---:|---|---|---|
| 1073 | 0 | PURCHASE | APPR | TEST-PURCHASE-01 standard purchase contract |
| 1074 | 0 | BLANKET | REVISD | TEST-BLANKET-01 release limit contract |
| 1074 | 1 | BLANKET | REVISD | Rev with qty1 releases; PO1113 remained on this snapshot |
| 1074 | 2 | BLANKET | APPR | qty6 @100=$600; used for over-cap PO1114 |
| 1075 | 0 | PURCHASE | APPR | TEST-PRICE-01 agreed price contract, total $250; description says PRICE but type is PURCHASE |
| 1076 | 0 | BLANKET | APPR | TEST-BLANKET-02 maximum amount rule, Can Exceed behavior, POs1115/1116 |
| 1077 | 0 | BLANKET | APPR | TEST-BLANKET-EXPIRY; Start Dec20 End Dec27, expired release rejection |
| 1078 | 0 | PURCHASE | WSTART | TEST-BLANKET-EXPIRY fixture; Start Dec29 End Dec31 |
| 1079 | 0 | BLANKET | WSTART | future-start release rejection BMXAA0767E |
| 1081 | 0 | BLANKET | APPR | TEST-BLANKET-EXPIRY; Start Dec27 End Dec28 |
| 1083 | 0 | PURCHASE | DRAFT | description blank; type-change-with-lines evidence |
| 1084 | 0 | BLANKET | APPR | Existing draft release after expiry fixture |
| 1085 | 0 | BLANKET | REVISD | Start Dec28 End Dec29 |
| 1085 | 1 | BLANKET | APPR | Start Dec24 End Dec27; superseded rev0 caused BMXAA5630E on PO1120 |
| 1086 | 0 | BLANKET | APPR | Start/End Dec28; natural expiry approval fixture PO1121 |
| 1087 | 0 | PURCHASE | APPR | description blank; Start Dec28 End Dec30 |
| 1088 | 0 | BLANKET | REVISD | DENVER-only fixture |
| 1088 | 1 | BLANKET | APPR | BEDFORD added; vendor auto-populated |
| 1089 | 0 | BLANKET | APPR | non-BEDFORD sites fixture; PO1125 and API-ledger test |
| 1090 | 0 | PURCHASE | APPR | TEST- CAN EXCEED AMOUNT; inventory also shows POs1131/1133 |
| 1092 | 0 | PURCHASE | REVISD | TEST- CAN EXCEED AMOUNT |
| 1092 | 1 | PURCHASE | APPR | Max150/cap100, optional release flag, Can Exceed unchecked, POs1134-1136 |
| 1096 | 0 | PRICE | APPR | TEST-Existing PR after expiry; Start/End Dec29; PR1052 -> PO1157 |
| 1097 | 0 | PURCHASE | APPR | TEST-Contract-receipt-ceiling; max/cap300; PO1148, Invoice1090 |
| 1098 | 0 | PRICE | APPR | TEST-PRICE-MANUAL-DRIFT; line $120 |
| 1099 | 0 | PRICE | APPR | TEST-DELIVERY-WINDOW-PRICE; Start Dec29 End Jan2 2027 |
| 1100 | 0 | BLANKET | APPR | TEST-UNAPPR-RELEASE-SUM-1000; max/cap1000; POs1154 APPR/1155 CAN; exact-maximum and cancellation tests |

Existing demo contract 1042 changed on 28 Dec according to read-back but was not created by the assistant; not listed as a test fixture.

### 9.2 Purchase Orders

| PO | Type | Final status | Site | Total | Contract/link | Evidence/use |
|---:|---|---|---|---:|---|---|
| 1112 | REL | APPR | BEDFORD | $106 | 1074 rev1 rel1 | Under-limit approved |
| 1113 | REL | WAPPR | BEDFORD | $106 | 1074 rev1 rel2 | Snapshot qty1; uncommitted in ledger |
| 1114 | REL | WAPPR | BEDFORD | $636 | 1074 rev2 rel1 | Over single-release cap rejected |
| 1115 | REL | CLOSE | BEDFORD | $212 | 1076 rev0 rel1 | Completed first exceedable release |
| 1116 | REL | CLOSE | BEDFORD | $212 | 1076 rev0 rel2 | Completed second after BMXAA0724W warning |
| 1120 | REL | WAPPR | BEDFORD | $106 | 1085 rev0 rel1 | Old-revision approval rejected BMXAA5630E |
| 1121 | REL | APPR | BEDFORD | $106 | 1086 rev0 rel1 | Approved after natural expiry |
| 1125 | REL | WAPPR | NASHUA | $106 | 1089 rev0 rel1 | Native release; API-modified and restored |
| 1131 | REL | CLOSE | BEDFORD | $212 | 1090 rev0 rel1 | Read-back historical row also shows REVISD; final CLOSE |
| 1133 | REL | APPR | BEDFORD | $212 | 1090 rev0 rel2 | Read-back inventory |
| 1134 | REL | CAN | BEDFORD | $106 | 1092 rev0 rel1 | Canceled tolerance/adjustment evidence |
| 1135 | REL | CLOSE | BEDFORD | $106 | 1092 rev1 rel1 | Committed $100; invoice/tax total $106 |
| 1136 | REL | WAPPR | BEDFORD | $106 | 1092 rev1 rel2 | Aggregate max rejection |
| 1140 | STD | WAPPR | BEDFORD | $106 | none | Tolerance quantity/percentage derivation evidence |
| 1148 | REL | CLOSE | BEDFORD | $212 | 1097 rev0 rel1 | Received cost $400; contract remaining -$100 |
| 1149 | STD | APPR | BEDFORD | $84.80 | none | Unlinked $80 price-drift PO approved |
| 1150 | STD | WAPPR | BEDFORD | $106 | none | TEST-PR-NO-CONTRACT; origin not documented |
| 1151 | STD | APPR | BEDFORD | $106 | 1096 rev0 | Linked-only PR control converted and approved |
| 1152 | STD | APPR | BEDFORD | $106 | 1099 rev0 | Late required date |
| 1153 | STD | APPR | BEDFORD | $106 | 1099 rev0 | Early required date |
| 1154 | REL | APPR | BEDFORD | $530 | 1100 rev0 rel1 | Edited to qty5@100=$500 pretax; line Storeroom CENTRAL; approved at exact $1000 maximum |
| 1155 | REL | CAN | BEDFORD | $530 | 1100 rev0 rel2 | $500 approved while1154 WAPPR; canceled while approved; removed from committed cost |
| 1157 | STD | APPR | BEDFORD | $106 | 1096 rev0 | Created from expired PR1052; approved |
| TESTR001 | STD | APPR | BEDFORD | $106 | none | Zero tolerance receipt cap |
| TESTR002 | STD | APPR | BEDFORD | $106 | none | 100% tolerance receipt |
| TESTR003 | STD | APPR | BEDFORD | $106 | none | Flat qty tolerance5 |
| TESTR004 | STD | APPR | BEDFORD | $530 | none | Service amount tolerance; received net$500 after return |
| TESTI001-TESTI005 | STD | APPR | BEDFORD | $530 each | none via API fields; invoice screenshots showed contract1096 line ref | Invoice matching fixtures |
| TESTAPI1 | STD | APPR | NASHUA | $0 | raw contractrefid236 only | API-created off-ledger |
| TESTAPI2 | REL | APPR | NASHUA | $265 | raw contractrefid236 only | API-created forged REL off-ledger |
| TESTAPI3 | REL | WAPPR | BEDFORD | $636 | raw contractrefid209 only | API-created over-limit; approval blocked |

### 9.3 PRs and Invoices Known From UI Evidence

- PR 1049: copy test from PURCHASE contract 1075, $250 qty1.
- PR 1052: TEST-Existing PR after expiry; WAPPR -> APPR Dec30 09:58 -> CLOSE; PO1157.
- PR 1055/1056 area: price-drift and linked-only evidence; screenshots show mixed/no-contract PR and a linked-only PR. Exact PR identifiers in notes are ambiguous between 1055 and1056; preserve as observed screenshot evidence.
- PR 1057: valid delivery boundary, APPR, $106.
- PR 1058: late delivery, APPR, $106 -> PO1152.
- PR 1059: early delivery, APPR, $106 -> PO1153.
- TESTINV01 APPR exact; TESTINV02 APPR price over Uninvoiced -$53; TESTINV03 approval blocked quantity over; TESTINV04 APPR underbill Uninvoiced +$53; TESTINV05 approval blocked no receipt.
- Invoice 1090 on PO1148: PAID, total $424, Uninvoiced -$212.

### 9.4 Other Records and Modifications

- Item TEST-PROC-01 created ACTIVE, units EACH, commodity group MECH; not selectable in contract-line lookup so unused.
- No new vendor or site records created.
- Existing MAXADMIN user profile default insert site changed BEDFORD -> NASHUA during testing, later reset to BEDFORD.
- API-created records: TESTAPI1, TESTAPI2, TESTAPI3.
- API-changed existing record: PO1125 copied line modified then restored; residual rowstamp/changedate/audit traces.
- UI-changed test records for boundary/cancellation: PO1154 quantity changed 6 -> 5 (pretax $600 -> $500); its line Storeroom persisted as CENTRAL; changedate advanced to 30 Dec 11:09. PO1155 status changed APPR -> CAN at 30 Dec 11:28 with memo TEST-CANCEL-APPROVED-RELEASE-1155. No new persisted contract or PO was created by these tests; the blank provisional form shown during navigation did not persist.
- Maximo auto-generated normal child/audit rows (default PO terms, history) for created/edited records.

### 9.5 Inventory Limits

- API read-back cannot enumerate PRs or invoices with MAXADMIN in this sandbox (read denied); PR/invoice IDs are from screenshots/test notes, not exhaustive API listing.
- Some intermediary PR IDs and a few blank-description fixtures cannot be uniquely attributed from API data alone. The read-back lists every contract revision and every PO returned with changedate on/after 2026-12-28, including blank-description fixtures and PO1150 whose exact origin remains unconfirmed.

## 10. Inferred, Deferred, and Untested Items

- Exact clock boundaries 00:00:00/23:59:59 are inferred from date-only tested inclusive days.
- Expiry checks at approval are path-dependent in the observed tests. Manual PO approval was user-tested and checked contract status, authorized site, and expiry, but no atomic scenario covers that path. Existing release-PO approval and PR-to-PO conversion did not recheck expiry. Other document types and contract applications were not tested.
- Invoice price variance: native approved +10%; no organization tolerance field found. Exact threshold or configuration outside inspected Purchasing Options/vendor schema not discovered.
- Receipt Tolerance Amount relationship to other fields beyond tested service-line behavior may differ on other Maximo versions.
- MIF/SOAP/CSV import bypasses deferred by user; direct REST only tested.
- FORGED API records' GL/payment downstream impact beyond absent release-cost ledger rows not tested.

## 11. Project 2 Guardrail Recommendations

Reuse native: authorized-site approval gate, create-release routing, date-at-creation checks, hard per-release cap, hard aggregate Maximum Amount when unchecked, line/type integrity, committed-only approval sum, receipt-required/quantity invoice checks.

Build custom controls only where policy requires stricter behavior than native:

1. Recheck contract End Date at release PO approval, PR approval, and PR-to-PO conversion.
2. Enforce remaining hard Maximum Amount at receipt and invoice stages or constrain receipt tolerance on contract-linked POs.
3. Invoice price variance hard ceiling if required.
4. At PR/PO save and approval, do not allow clearing Contract Reference to unlock covered-item price. Re-resolve applicable active contracts. Handle multiple overlapping contracts through master-data uniqueness or explicit policy.
5. Required Date within referenced contract Start/End inclusive at PR/PO save/approval.
6. REST API permissions and server-side integrity: validate consistent contractrefid/contractrefnum/revision/potype/release sequence, protect status/type/copied price fields, prevent/flag off-ledger approved POs.
7. Guard mixed PR-to-PO conversion or prevent closing PR with untransferred eligible lines.

## 12. Companion Gherkin

See `features/purchase_contracts_guardrails.feature` for detailed atomic scenarios for all tested behaviors, tagged with evidence references and `@maximo_gap` / API/governance tags. Existing `approve_release (1).feature` supplied by the user was read but not modified.

## 13. Scenario Flowcharts

All tested scenarios are represented as flowcharts and combined where they share a process, decision point, or data flow. Each `Sxx` identifier appears under exactly one group and inside the relevant node labels. Green denotes successful outcomes or starts, blue actions, yellow decisions, orange warnings/corrective prompts, red rejection or unsafe outcomes, and gray stored data or ledger state.

### F01 - Contract Approval and Authorized-Site Gate (S01-S02)

Scenarios: **S01** Approval is rejected when no site is authorized; **S02** Approval succeeds after one site is authorized.

```mermaid
flowchart TD
    A(["Start: new contract DRAFT"]):::term --> B["S01/S02: Tester requests status APPR"]:::act
    B --> C{"At least one authorized site?"}:::dec
    C -->|No| D["S01: Reject with BMXAA0776E and BMXAA0780E"]:::bad
    D --> E["Contract remains DRAFT"]:::data
    C -->|Yes| F["S02: Approve contract"]:::ok
    F --> G["Status APPR with BMXAA0777E"]:::ok
    E --> H(["End"]):::term
    G --> H

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F02 - Routing by Create Release Flag and Vendor Prerequisites (S03, S04, S08-S09)

Scenarios:

- **S03** A release-enabled PURCHASE contract can create a release PO.
- **S04** A PRICE contract does not expose native release creation.
- **S08** Vendor item selection requires a contract vendor.
- **S09** Release creation requires a vendor.

```mermaid
flowchart TD
    A(["Contract routing"]):::term --> B{"Create Release flag?"}:::dec
    B -->|"True: BLANKET locked true or PURCHASE optional true"| C["S03: Create Release PO available"]:::ok
    B -->|"False: PRICE locked false"| D["S04: No release action, limit fields unavailable"]:::bad
    E(["Vendor-dependent selection"]):::term --> F{"Vendor populated?"}:::dec
    F -->|No, on contract line| G["S08: Vendor items reject with BMXAA3386E"]:::bad
    F -->|No, on release confirm| H["S09: Confirm rejects with BMXAA6229E"]:::bad
    F -->|Yes| I["Selection or release can proceed"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F03 - Contract Structure, Revision, and Line Guards (S05-S07)

Scenarios: **S05** A contract with lines cannot change type; **S06** A contract line cannot be added after the contract is approved; **S07** A revised contract can add lines while PNDREV.

```mermaid
flowchart TD
    A(["Existing contract"]):::term --> B{"Attempted structural action"}:::dec
    B -->|"Change type while lines exist"| C["S05: Reject with BMXAA0766E, keep type"]:::bad
    B -->|"Add line while approved"| D["S06: Reject with BMXAA0739E"]:::bad
    B -->|"Revise approved contract"| E["S07: Create revision in PNDREV"]:::act
    E --> F["Add line and save on revision"]:::act
    F --> G["Approve revision to APPR"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F04 - Effective-Date Gates at Use Time (S10-S14)

Scenarios:

- **S10** An expired contract cannot create a new release.
- **S11** A future-start contract is WSTART and cannot create a release.
- **S12** An expired PRICE contract cannot populate PR lines.
- **S13** Start Date today is valid.
- **S14** End Date today is inclusive.

```mermaid
flowchart TD
    A(["S10-S14: Evaluate a contract for use"]):::term --> B{"Start Date after today?"}:::dec
    B -->|Yes| C["Status WSTART -> S11 release creation rejects BMXAA0767E"]:::bad
    B -->|No| D{"End Date before today?"}:::dec
    D -->|Yes, release path| E["S10: Create Release PO rejects BMXAA0775E"]:::bad
    D -->|Yes, expired PRICE selection| F["S12: Choose Contract Items rejects BMXAA3324, no PR"]:::bad
    D -->|No| G{"Boundary is today?"}:::dec
    G -->|Start Date today| H["S13: Active and releasable"]:::ok
    G -->|End Date today| I["S14: Inclusive End Date is valid"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F05 - Release Site Resolution and Vendor Data Flow (S15-S18)

Scenarios:

- **S15** Release site defaults to the user default insert site.
- **S16** An unauthorized effective release site causes blank vendor behavior.
- **S17** Authorizing the effective site restores contract vendor auto-population.
- **S18** An authorized non-BEDFORD effective site can create a release.

```mermaid
flowchart TD
    A(["Open Create Release PO"]):::term --> B["S15: Site initialized from user Default Insert Site, not contract list"]:::act
    B --> C{"Effective site authorized on contract?"}:::dec
    C -->|No| D["Contract vendor suppressed, lookup zero rows, Vendor blank"]:::warn
    D --> E["S16: Confirm release -> BMXAA6229E"]:::bad
    C -->|"Yes after BEDFORD added in rev 1"| F["S17: Vendor IR and Ingersoll-Rand Company auto-populate"]:::ok
    C -->|"Yes, default NASHUA on contract 1089"| G["S18: Vendor IR populates, PO 1125 created at NASHUA"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F06 - PR Item Selection and Contracted-Price Enforcement (S19-S21, S23, S41)

Scenarios:

- **S19** Choose Contract Items copies the agreed price and quantity read-only.
- **S20** Multiple active PRICE contracts create a price-choice ambiguity.
- **S21** Different active contracts can be selected per PR line.
- **S23** A copied PR line uses its selected contract's price.
- **S41** Multiple covering contracts require an explicit selection.

```mermaid
flowchart TD
    A(["Add item 145-5481 to PR"]):::term --> B{"Header Contract Reference set?"}:::dec
    B -->|Yes| C["S19: Choose Contract Items copies contract line"]:::act
    C --> D["S23: PR line uses selected contract price, quantity and cost locked"]:::ok
    B -->|No| E["S41: Enter Vendor IR and item manually"]:::act
    E --> F{"Multiple active covering contracts?"}:::dec
    F -->|Yes| G["BMXAA3376E, View Contracts lists covering contracts"]:::warn
    G --> H["S20: PRICE choice ambiguity 1096 at 100 or 1098 at 120"]:::warn
    H --> I["S21: Select different contract per PR line"]:::act
    I --> J["Each line copies and locks its own selected price"]:::ok
    I --> D

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F07 - Contract-Line Adjustment Flags (S22, S39)

Scenarios: **S22** PRICE contract line locks Change Price on Use but permits Change Quantity on Use; **S39** Contract-line use flags independently control copied PO fields.

```mermaid
flowchart TD
    P(["S22: Inspect PRICE contract line"]):::term --> R["Change Price on Use false and read-only"]:::bad
    R --> S["Change Quantity on Use editable"]:::ok
    A(["S39: Copy contract line to release PO"]):::term --> B["Evaluate each flag independently"]:::act
    B --> C{"Change Quantity on Use?"}:::dec
    C -->|Yes| D{"Change Price on Use?"}:::dec
    D -->|Yes| E["Quantity editable, price editable"]:::ok
    D -->|No| F["Quantity editable, price read-only"]:::ok
    C -->|No| G{"Change Price on Use?"}:::dec
    G -->|Yes| H["Quantity read-only, price editable"]:::ok
    G -->|No| I["Quantity read-only, price read-only"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F08 - Linked-Only PR to Approved PO Data Flow (S24, S40)

Scenarios: **S24** A contract-linked PR converts to an approved PO retaining its price; **S40** A linked-only PR retains contract price through PO approval.

```mermaid
flowchart TD
    A(["PR contains only contract-linked line S24/S40"]):::term --> B["Line references contract 1096, qty 1, unit cost 100.00, tax 6.00"]:::data
    B --> C["Tester approves PR"]:::act
    C --> D["PR becomes APPR"]:::ok
    D --> E["Create PO 1151 from PR"]:::act
    E --> F["PO 1151 copies ref 1096 rev 0, qty 1, price 100.00, read-only"]:::data
    F --> G["Tester approves PO 1151"]:::act
    G --> H(["PO APPR, contract price and reference retained"]):::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F09 - Price Drift and Mixed-PR Data Loss (S26-S27)

Scenarios: **S26** Whole-PR conversion of a mixed linked and unlinked PR strands the linked line; **S27** Clearing Contract Reference lets a contracted PR item be repriced.

```mermaid
flowchart TD
    A(["PR with line 1 ref 1098 at 120.00 and line 2 ref 1096 at 100.00"]):::term --> B["S27: Tester clears Contract Reference on line 1"]:::act
    B --> C["Type and revision cleared, quantity and cost fields unlock"]:::act
    C --> D["Enter unit cost 80.00 and save/reload"]:::act
    D --> E["Line 1 persists at 80.00 blank ref; line 2 remains locked at 100.00"]:::bad
    E --> F["S26: Run Create PO for whole PR"]:::act
    F --> G["PO 1149 receives only unlinked line 1 at 80.00"]:::bad
    G --> H["PO 1149 approved APPR, total 84.80, no contract reference"]:::bad
    F --> I["PR becomes CLOSE with linked line 2 stranded and no PO"]:::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
```

### F10 - Contract Maximum Lifecycle: Unapproved Reservation, Exact Boundary, and Cancellation (S28, S78-S79)

Scenarios:

- **S28** An unapproved release does not consume the contract maximum.
- **S78** A release landing exactly on the contract maximum is approved.
- **S79** Cancelling an approved release releases its committed amount.

```mermaid
flowchart TD
    A(["S28: Contract 1100 maximum 1000 and cap 1000; Can Exceed unchecked"]):::term --> B["PO 1154 for 600 pretax and PO 1155 for 500 pretax both WAPPR"]:::act
    B --> C["Ledger before approval: uncommitted 1100, committed 0, remaining 1000"]:::data
    C --> D["S28: Approve PO 1155"]:::act
    D --> E{"Committed 0 plus candidate 500 at most 1000?"}:::dec
    E -->|Yes| F["PO 1155 becomes APPR; PO 1154 remains WAPPR"]:::ok
    F --> G["Ledger: uncommitted 600, committed 500, remaining 500"]:::data
    G --> H["S78: Edit PO 1154 to qty 5 at 100 = 500 pretax; provide line Storeroom CENTRAL"]:::act
    H --> I["Approve PO 1154"]:::act
    I --> J{"Committed 500 plus candidate 500 equals maximum 1000?"}:::dec
    J -->|Yes, boundary is inclusive| K["PO 1154 becomes APPR"]:::ok
    K --> L["Ledger: uncommitted 0, committed 1000, remaining 0"]:::data
    L --> M["S79: Change approved PO 1155 status to Canceled"]:::act
    M --> N["PO 1155 becomes CAN with BMXAA3280E; PO 1154 stays APPR"]:::ok
    N --> O["Ledger: committed 500, remaining 500; CAN row remains visible but excluded"]:::data

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F11 - Release Approval Financial Decision Tree (S29-S33)

Scenarios:

- **S29** An under-cap release is approved.
- **S30** A release over the single-release cap is rejected on pretax cost.
- **S31** A release over a hard contract maximum is rejected.
- **S32** An exceedable contract only warns before allowing the overrun.
- **S33** An overridden maximum amount remains negative after completion.

```mermaid
flowchart TD
    A(["Release PO approval request"]):::term --> B{"Pretax cost over Maximum Release Amount?"}:::dec
    B -->|Yes| C["S30: Reject BMXAA3279E and BMXAA3231E, remains WAPPR"]:::bad
    B -->|No| D{"Can Exceed Amount checked?"}:::dec
    D -->|No, hard aggregate| E{"Committed plus candidate over Maximum Amount?"}:::dec
    E -->|Yes| F["S31: Reject BMXAA3279E and BMXAA3229E, remains WAPPR"]:::bad
    E -->|No| G["S29: Approve release APPR"]:::ok
    D -->|Yes, exceedable| H{"Committed plus candidate over Maximum Amount?"}:::dec
    H -->|Yes| I["S32: Warn BMXAA0724W"]:::warn
    I --> J["Tester confirms OK"]:::act
    J --> K["Release becomes APPR"]:::ok
    K --> L["S33: After completion committed 400, received 400, remaining -50"]:::bad
    H -->|No| G

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F12 - Existing Documents Survive Natural Expiry Into Approval (S34, S37)

Scenarios: **S34** An existing release created before expiry can be approved after expiry; **S37** An existing PR can be approved and converted after its contract expires.

```mermaid
flowchart TD
    A(["S34: Contract 1086 APPR rev 0 ends Dec 28; PO 1121 WAPPR created Dec 28"]):::term --> B["Tester approves PO on Dec 29 after line storeroom valid"]:::act
    B --> C["Maximo checks status, site, release limits; no End Date recheck"]:::dec
    C --> D(["PO 1121 APPR; contract remains APPR rev 0 expired"]):::bad
    E(["S37: PRICE contract 1096 APPR Start and End Dec 29; PR 1052 WAPPR created Dec 29"]):::term --> F["Tester approves PR on Dec 30"]:::act
    F --> G["PR 1052 becomes APPR"]:::ok
    G --> H["Create PO from PR 1052"]:::act
    H --> I(["PO 1157 APPR referencing 1096 rev 0; PR CLOSE"]):::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F13 - Revision Snapshots, Superseded References, and Storeroom Guard (S35-S36, S38)

Scenarios:

- **S35** A release tied to a superseded revision cannot be approved.
- **S36** Release line without storeroom location cannot be approved.
- **S38** Release PO lines are copied from the revision used at creation.

```mermaid
flowchart TD
    A(["S38: Contract 1074 rev 1 has quantity 1"]):::term --> B["PO 1113 created from rev 1 copies quantity 1"]:::data
    A --> C["Revise contract to rev 2 with quantity 6"]:::act
    C --> D["PO 1114 created from rev 2 copies quantity 6"]:::data
    B --> E["PO 1113 remains quantity 1, no live link"]:::ok
    F(["Release approval checks"]):::term --> G{"Guard tested"}:::dec
    G -->|"PO references superseded rev 0"| H["S35: Reject BMXAA5630E"]:::bad
    G -->|"Actual line storeroom blank"| I["S36: Reject BMXAA3279E and BMXAA3282E"]:::bad
    G -->|"Required line data present"| J["Approval may proceed"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F14 - Required Delivery Date Versus Contract Window (S42-S44)

Scenarios:

- **S42** Required Date after contract End Date is still approvable.
- **S43** Required Date before contract Start Date is still approvable.
- **S44** Required Date equal to contract End Date is approvable.

```mermaid
flowchart TD
    A(["PRICE contract 1099 Start Dec 29, End Jan 2"]):::term --> B{"Required Date compared with window"}:::dec
    B -->|"S44: equal End Jan 2"| C["Native allows PR 1057 APPR"]:::ok
    B -->|"S42: after End Jan 5"| D["Native allows PR 1058 APPR, then PO 1152 APPR"]:::bad
    B -->|"S43: before Start Dec 28"| E["Native allows PR 1059 APPR, then PO 1153 APPR Required before Ordered"]:::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F15 - Quantity Receipt Tolerance Decision Tree (S45-S51)

Scenarios:

- **S45** Zero receipt tolerance caps an attempted over-receipt.
- **S46** A percentage receipt tolerance derives quantity tolerance and caps beyond it.
- **S47** Receipt within tolerance but over ordered quantity is advisory.
- **S48** A flat quantity tolerance allows ordered quantity plus flat tolerance.
- **S49** A flat quantity tolerance caps at ordered plus tolerance.
- **S50** Saving a tolerance percentage overwrites a manually entered tolerance quantity.
- **S51** A receipt tolerance percentage is not derived from a flat tolerance quantity.

```mermaid
flowchart TD
    A(["PO ordered 1 at 100.00"]):::term --> B{"Quantity tolerance setup"}:::dec
    B -->|"S45: zero tolerance"| C["Request receipt 2 -> BMXAA7883W, offer capped 1.0"]:::warn
    C --> D["OK posts 1.0"]:::ok
    B -->|"S46: percent 100"| E["Derived tolerance quantity 1, max 2"]:::data
    E --> F["Request 3 -> BMXAA7883W, offer capped 2.0"]:::warn
    E -->|"S47: total receipt 2"| G["Above ordered by 1 but within tolerance -> BMXAA5827W advisory, posts 2"]:::ok
    B -->|"S48/S49: flat quantity 5, percent null"| H["Maximum allowed is ordered 1 plus 5 = 6"]:::data
    H -->|"S48: receive 6"| I["BMXAA5827W advisory, posts 6"]:::ok
    H -->|"S49: request 7"| J["BMXAA7883W excess 1, only 6.0 offered"]:::warn
    H -->|"S50: enter percent 100 and save PO 1140"| K["Overwrites quantity tolerance 5 to derived 1"]:::warn
    B -->|"S51: flat quantity 5 entered alone"| L["Percent stays null, no reverse derivation"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F16 - Service Amount-Tolerance Editability Lifecycle (S52-S59)

Scenarios:

- **S52** Receipt Tolerance Amount is read-only when service Quantity is populated.
- **S53** Clearing service Quantity enables Receipt Tolerance Amount on the change event.
- **S54** Amount tolerance editability does not require positive Line Cost.
- **S55** Manually setting Quantity back to1 immediately disables amount tolerance.
- **S56** Entering zero Quantity coerces to1 while amount field remains editable.
- **S57** Direct amount tolerance persists when Quantity remains blank.
- **S58** Saving a quantity-based service line clears amount tolerance.
- **S59** Percentage receipt tolerance on a lump-sum service line derives amount tolerance.

```mermaid
flowchart TD
    A(["Service line with Quantity 1"]):::term --> B["S52: Receipt Tolerance Amount read-only"]:::bad
    B -->|"Clear Quantity"| C["S53: Change event clears Unit Cost, makes Amount editable"]:::act
    C --> D{"Next state or action"}:::dec
    D -->|"S54: saved WAPPR qty blank, unit cost blank, line cost 0, reopen"| E["Amount remains editable, positive Line Cost not required"]:::ok
    D -->|"S55: manually type Quantity 1 without save"| F["Amount immediately becomes read-only"]:::bad
    D -->|"S56: type Quantity 0"| G["Coerced to 1 but Amount stays editable in this path"]:::warn
    D -->|"S57: line cost 500, amount 100, save and reopen"| H["Amount 100 persists and editable"]:::ok
    H -->|"S58: set qty 1, unit cost 500, line cost 500, save and reopen"| I["Amount tolerance cleared"]:::data
    H -->|"S59: enter Receipt Tolerance percent 10"| J["Derived Amount 50 from Line Cost 500, quantity tolerance blank"]:::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F17 - Lump-Sum Service Amount Enforcement and Return (S60-S61, S77)

Scenarios: **S60** Service receipt above amount tolerance is capped; **S61** Accepted service overage posts then returns to net ordered cost; **S77** Amount-based service receipts use amount-specific warning code.

```mermaid
flowchart TD
    A(["Lump-sum service line: Quantity blank, Line Cost 500, tolerance amount 50"]):::term --> B["S60/S77: Enter Service Receipt Line Cost 600"]:::act
    B --> C{"Receipt mode and allowed max"}:::dec
    C -->|"Amount mode: max ordered 500 plus tolerance 50"| D["S77: BMXAA7884 amount-specific prompt, excess 50, offer 550.0"]:::warn
    D --> E["Tester accepts adjustment"]:::act
    E --> F["Post Line Cost 550, Over Received Amount 50, Tax 33"]:::data
    F --> G["S61: Tester processes return of 50"]:::act
    G --> H(["Final Received Cost 500, Receipts COMPLETE"]):::ok

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F18 - Invoice Matching Decision Tree (S62-S66)

Scenarios:

- **S62** Exact invoice matches an approved fully received PO.
- **S63** A price-over invoice is approved with negative Uninvoiced Total.
- **S64** An underbilling invoice is approved leaving positive uninvoiced balance.
- **S65** Invoice quantity above received quantity is rejected.
- **S66** Invoice requiring receipt is rejected when no receipt exists.

```mermaid
flowchart TD
    A(["Invoice against approved PO total 530 unless noted"]):::term --> B{"Invoice scenario"}:::dec
    B -->|"S62 exact: qty 10 at 50, tax 30, total 530"| C["APPR, Uninvoiced Total 0"]:::ok
    B -->|"S63 price over: qty 10 at 55, tax 33, total 583"| D["APPR with no reported warning, Uninvoiced Total -53"]:::bad
    B -->|"S64 underbill: qty 9 at 50, tax 27, total 477"| E["APPR, Uninvoiced Total +53"]:::ok
    B -->|"S65 quantity over: invoice qty 11 against received 10"| F["Reject BMXAA2013E and BMXAA1981E"]:::bad
    B -->|"S66 no receipt but Receipt Required"| G["Reject BMXAA2013E and BMXAA1993E"]:::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
    classDef ok fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24
```

### F19 - Receipt Tolerance Breaches Hard Contract Ceiling and Paid Invoice (S67-S68)

Scenarios: **S67** Allowed receipt tolerance can breach a hard contract maximum; **S68** Invoice matching an over-received release is paid above contract maximum.

```mermaid
flowchart TD
    A(["Contract 1097: hard Maximum Amount 300, Can Exceed unchecked"]):::term --> B["PO 1148 ordered 200 pretax and approved"]:::act
    B --> C["Line tolerance 100 percent allows total receipt 4"]:::data
    C --> D["S67: Receive 4 units at 100 each"]:::act
    D --> E["BMXAA5827W advisory, receipt posts"]:::warn
    E --> F["Received Cost 400, Committed Cost 400, Amount Remaining -100"]:::bad
    F --> G["S68: Invoice 1090 for 400 pretax plus 24 tax, total 424"]:::act
    G --> H["Pretax matches received 400, invoice approved and PAID"]:::bad
    H --> I(["Uninvoiced Total -212, contract remaining stays -100"]):::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
```

### F20 - Organization Purchasing Options Inspection (S69)

Scenario: **S69** Organization Purchasing Options expose no invoice price variance setting.

```mermaid
flowchart TD
    A(["Tester opens EAGLENA Organizations"]):::term --> B["Purchasing Options has PO, Contract, Tax, PO Labor, Invoice Options"]:::data
    B --> C["S69: Inspect Invoice Options"]:::act
    C --> D["Only GL date update, financial period validation, consignment line max 40"]:::data
    D --> E["No price variance or tolerance field found"]:::bad
    A --> F["Inspect Vendor IR"]:::act
    F --> G["Auto Approve Invoice false, no variance setting in schema"]:::data

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef data fill:#F2F4F7,stroke:#B8C0CC,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
```

### F21 - REST API Access, Explicit Guard, and Accepted Writes (S70-S73)

Scenarios:

- **S70** Generic MXPO API is unavailable to MAXADMIN.
- **S71** Explicit contract number attachment is rejected by API guard.
- **S72** Raw internal contractrefid is accepted without contract number.
- **S73** API can change ordinary PO type to REL.

```mermaid
flowchart TD
    A(["REST client authenticates to Maximo with maxauth"]):::term --> B{"Request"}:::dec
    B -->|"S70: GET generic MXPO"| C["HTTP 400 BMXAA9301E, object structure not authorized"]:::bad
    B -->|"S71: POST MXAPIPO with contractrefnum 1089"| D["Create Release true -> HTTP 400 BMXAA3326E, no PO created"]:::bad
    B -->|"S72: POST or PATCH raw contractrefid 236 only"| E["Accepted, internal ref stored without contract number or revision"]:::warn
    E --> F["S73: PATCH TESTAPI2 potype REL"]:::act
    F --> G["Accepted HTTP 204, TESTAPI2 type REL"]:::warn

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef warn fill:#FFF0E5,stroke:#F0B48A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
```

### F22 - REST API Approval, Copied-Line Tampering, and Off-Ledger Effect (S25, S74-S76)

Scenarios:

- **S25** REST API can modify a UI-read-only copied release line.
- **S74** API direct status update approves forged under-limit REL PO.
- **S75** API direct status approval still enforces over-limit REL cap.
- **S76** API-created forged approved POs remain off-ledger.

```mermaid
flowchart TD
    A(["TESTAPI2 forged REL, raw refid 236, pretax 250"]):::term --> B["S74: PATCH status APPR"]:::act
    B --> C{"Pretax within release cap 500?"}:::dec
    C -->|Yes| D["HTTP 204, TESTAPI2 becomes APPR"]:::bad
    E(["TESTAPI3 forged REL, raw refid 209, pretax 600"]):::term --> F["S75: PATCH status APPR"]:::act
    F --> G["Over cap 500 -> BMXAA3279E and BMXAA3231E, remains WAPPR"]:::bad
    H(["Native PO 1125 copied line UI read-only qty 1 at 100"]):::term --> I["S25: MXAPIPO PATCH poline qty 2, unit cost 125"]:::act
    I --> J["Accepted, stored line 250 and total 265"]:::bad
    D --> K["S76: View Release Costs contract 1089 and contract 1074"]:::act
    G --> K
    J --> K
    K --> L["Only native POs listed; TESTAPI1, TESTAPI2, TESTAPI3 absent; no budget consumed"]:::bad

    classDef term fill:#E7F6EC,stroke:#8BCB9F,color:#1B1F24,stroke-width:2px
    classDef act fill:#EEF4FF,stroke:#9DB8F2,color:#1B1F24
    classDef dec fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    classDef bad fill:#FDECEC,stroke:#EBA3A3,color:#1B1F24
```

## 14. Message Code Catalogue

The long text below is the actual wording observed in the sandbox. Record IDs, quantities, amounts, and line numbers vary with the record; the example values are shown in context. Suffixes `E`, `W`, and `I` do not by themselves describe severity: always read the wording. In particular, `BMXAA0777E` and `BMXAA3280E` are successful status-change confirmations, `BMXAA0724W` is an overrideable warning, `BMXAA5827W` is advisory, and `BMXAA7883W`/`BMXAA7884` present corrective OK offers. Wrapper errors such as `BMXAA3279E` and `BMXAA2013E` must be read together with their detail message (`BMXAA3231E`, `BMXAA3282E`, `BMXAA1981E`, or `BMXAA1993E`).

| Code | Exact observed long message | What it tells us |
|---|---|---|
| `BMXAA0724W` | `Approving this release PO will exceed the maximum value of 350.00 USD of contract 1076 by 50.00 USD. Do you want to proceed?` | The contract's Maximum Amount is exceedable. Approval is paused for an explicit override; OK allows APPR and can leave Amount Remaining negative. It is not a hard block. |
| `BMXAA0739E` | `Contract lines can only be added to contracts that are in a status of Draft, Pending Revision, or Waiting on Approval.` | The contract status does not allow new lines. An approved contract must be revised to PNDREV first. |
| `BMXAA0766E` | `Cannot change the contract type if contract lines are present.` | Contract type is locked once lines exist; type and its release-routing rules must be chosen before adding lines. |
| `BMXAA0767E` | `The contract must be approved before a release purchase order can be created.` | Release creation requires an effective approved state. In the tested future-Start case the contract was WSTART, not yet effective for use. The wording is a generic approval prerequisite; it does not by itself prove the approval workflow was never completed. |
| `BMXAA0775E` | `The contract is not currently active. Please select a valid contract.` | Release creation checks the contract's effective active state. It was returned for expired contract 1077 and for an expired revision after contract1085 was revised. |
| `BMXAA0776E` | `Could not change contract 1073 status to APPR.` | Wrapper meaning the requested contract status change failed. It identifies the contract but not the root reason; read the companion detail. For the site test the companion was BMXAA0780E. |
| `BMXAA0777E` | `Contract 1073 status changed to APPR.` | Confirmation that the contract status transition succeeded. It appeared after authorizing at least one site. It is informational despite ending in E. |
| `BMXAA0780E` | `The contract must be authorized to be used in at least one site. Use the Authorize Sites action to authorize the contract for a site.` | Hard contract-approval gate: at least one site must be authorized. This is the companion detail to BMXAA0776E. |
| `BMXAA1981E` | `The sum of all invoice quantities for invoice TESTIN03 for line 1 of purchase order TESTI003 exceeds the quantity that has been received.` | Hard invoice quantity guard. The total invoiced quantity was 11 while only 10 had been received. The displayed invoice identifier was shortened as TESTIN03 in the error text. |
| `BMXAA1993E` | `Cannot approve invoice TESTIN05 because there are no matching receipts for line 1 of purchase order TESTI005` | Hard receipt-required guard. A PO line requiring receipts cannot be invoiced-approved until a matching receipt exists. |
| `BMXAA2013E` | `Could not change invoice TESTIN03 status to APPR.` | Wrapper meaning invoice approval failed. Read the companion detail: BMXAA1981E for quantity over receipt or BMXAA1993E for no matching receipts. |
| `BMXAA3229E` | `The purchase order cannot be approved. The cost of the release PO exceeds the maximum value of 150.00 USD on the contract by 50.00 USD.` | Hard aggregate contract Maximum Amount check when Can Exceed Amount? is unchecked. Existing committed 100 plus candidate 100 exceeded 150 by 50. It is distinct from the per-release cap. |
| `BMXAA3231E` | `The purchase order cannot be approved. The cost of the release PO exceeds the maximum amount of 500.00 for a single release by 100.00.` | Hard Maximum Release Amount check. A 600 pretax release exceeded the 500 single-release cap by 100. Tax is excluded because 636 would have shown excess 136. Also enforced for over-limit REL TESTAPI3 through direct status PATCH. |
| `BMXAA3279E` | `Could not change PO 1114 status to APPR.` | Wrapper meaning the release PO status transition failed. It identifies the PO; read the companion detail (BMXAA3231E for release cap, BMXAA3282E for missing storeroom) to learn why. Also seen for PO1121, PO1154 on its first boundary-test approval retry, and TESTAPI3. |
| `BMXAA3280E` | `PO 1155 status changed to CAN.` | Confirmation that the status transition to Canceled succeeded. It is informational despite ending in E. Cancelling approved, unreceived PO1155 removed its $500 pretax from contract1100 committed cost and restored $500 remaining. |
| `BMXAA3282E` | `A storeroom location is required for line 1.` | Approval prerequisite on the actual PO line: stock-item delivery needs a valid line-level storeroom. Default Table Data alone did not satisfy it; setting the actual line-level Storeroom did (PKG for PO1121, CENTRAL for PO1154). |
| `BMXAA3324` | `Please enter an approved contract. (BMXAA3324)` | PRICE contract selection rejected because the contract was not approved/effective (expired in the test). No PR was created. Code was displayed inside parentheses without an E suffix. |
| `BMXAA3326E` | `Contract Create Release flag should be false.` | Manual PO contract reference is not allowed for a release-enabled contract. The Create Release flag was true, so the explicit reference was rejected on ordinary PO create/PATCH. It confirms routing protection, not a missing contract. |
| `BMXAA3376E` | `More than one contract exists for item 145-5481. Click View Contracts to select a contract.` | Automatic contract detection found multiple approved covering contracts for the vendor/item. The requester must select the governing contract explicitly. It is an ambiguity prompt, not a malformed-price rejection. |
| `BMXAA3386E` | `To select vendor or contract items, you must first specify a vendor.` | Vendor item / Choose Contract Items requires Vendor populated first. It prevents contract-item search without a vendor context and applies to contracts and PRs. |
| `BMXAA5630E` | `Contract 1085 revision 0 referenced on line 1 is not approved.` | PO approval validates approval status of the specific referenced contract revision. After revision 1 superseded revision 0, pending PO1120 could not approve. This can reflect revision supersession, not necessarily expiry. |
| `BMXAA5827W` | `A quantity of 2.0 is being received against PO Line 1, which exceeds the ordered quantity of 1.0 by 1.0.` | Advisory only: total receipt exceeds ordered quantity but remains inside configured tolerance. The receipt is allowed. With flat tolerance 5 on ordered 1, the same code reported quantity 6 exceeding ordered 1 by 5. |
| `BMXAA6229E` | `Please specify a vendor.` | Release confirmation requires a vendor. It was the final symptom of an unauthorized effective release site: vendor was not inherited, lookup returned zero rows, Vendor remained blank, and confirmation failed. The wording itself does not identify site authorization as the cause. |
| `BMXAA7883W` | `A quantity of 2.0 is received against purchase order line 1, exceeding the ordered quantity and receipt tolerance of 1.0 by 1.0. Click "OK" to receive 1.0.` | Quantity receipt exceeds ordered quantity plus tolerance. This is a corrective prompt: OK posts only the allowed maximum (here 1.0), not the requested excess. Similar text offered 2.0 for request 3 with max 2, and 6.0 for request 7 with max 6. |
| `BMXAA7884` | `A line cost of 600.0 is received against purchase order line 4, exceeding the ordered cost and receipt tolerance of 550.0 by 50.0. Click "OK" if you want to receive 550.0. (BMXAA7884)` | Amount-mode service receipt exceeds ordered Line Cost plus Receipt Tolerance Amount. OK posts the allowed amount 550.0, not the entered 600.0. Observed in parentheses without W suffix. Over Received Amount became 50.0. |
| `BMXAA9301E` | `The user of the transaction is not authorized for Object Structure MXPO. Configure authorization in the object structure application and grant necessary access to the user.` | The authenticated MAXADMIN user could not read generic MXPO through OSLC/REST. This is object-structure authorization, not a malformed PO or contract-limit rule. MXAPIPO and MXAPICONTRACT were accessible. No authorization configuration was changed. |
| `BMXAA4205I` | `Record has been saved.` | Supporting confirmation observed after contract, line, PO, authorization, and receipt saves. Informational only; it does not indicate approval or validation success beyond persistence. |

### Reading the Code Families Together

- **Status wrappers:** `BMXAA0776E` needs BMXAA0780E or another contract detail. For a failed release status, `BMXAA3279E` needs BMXAA3231E or BMXAA3282E. On an invoice, `BMXAA2013E` needs BMXAA1981E or BMXAA1993E.
- **Two different money ceilings:** The single-release Maximum Release Amount cap is `BMXAA3231E`. The hard aggregate Maximum Amount ceiling when Can Exceed Amount? is false is `BMXAA3229E`. When Can Exceed Amount? is true, the advisory form is `BMXAA0724W`.
- **Two different receipt tolerances:** Quantity-mode correction uses `BMXAA7883W`. Amount-mode correction for a lump-sum service line uses `BMXAA7884`. An accepted receipt above ordered quantity but within tolerance gives advisory `BMXAA5827W`.
- **Three different business outcomes hidden behind generic language:** `BMXAA0767E` appears for WSTART even though the issue is effective start date. The message `BMXAA0775E` means the contract is not currently active. By contrast, `BMXAA5630E` means the referenced older revision is not approved.
