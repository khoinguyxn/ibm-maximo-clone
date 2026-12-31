@tested
Feature: Maximo purchase contract guardrails
  Behaviour observed in a Maximo 7.6.1.2 sandbox using TEST- records.
  Monetary limits and tolerances are compared on pretax cost.
  Each scenario states one atomic rule. Evidence record IDs are in comments.

  # ---------------------------------------------------------------------------
  # Contract lifecycle, routing, and validity
  # ---------------------------------------------------------------------------

  # Evidence: contract 1073.
  Scenario: Approval is rejected when no site is authorized
    Given a DRAFT PURCHASE contract with no authorized sites
    When I change its status to APPR
    Then approval is rejected with "BMXAA0776E"
    And the rejection includes "BMXAA0780E"
    And the contract remains "DRAFT"

  # Evidence: contract 1073 with BEDFORD authorized.
  Scenario: Approval succeeds after one site is authorized
    Given a DRAFT PURCHASE contract with BEDFORD authorized
    When I change its status to APPR
    Then the contract status is "APPR"
    And the success message contains "BMXAA0777E"

  # Evidence: contract 1092, a PURCHASE contract with optional Create Release true.
  Scenario: A release-enabled PURCHASE contract can create a release PO
    Given an approved PURCHASE contract whose optional Create Release flag is enabled
    When I create a release PO from the contract
    Then the release PO has type "REL"
    And the release PO references the contract

  # Evidence: PRICE contract 1098 and release-enabled contracts.
  Scenario: A PRICE contract does not expose native release creation
    Given an approved PRICE contract
    Then Create Release is false
    And Maximum Amount is unavailable
    And Maximum Release Amount is unavailable

  # Evidence: contract 1083.
  Scenario: A contract with lines cannot change type
    Given a PURCHASE contract that has at least one contract line
    When I change the contract type to BLANKET
    Then the change is rejected with "BMXAA0766E"

  # Evidence: contract 1074.
  Scenario: A contract line cannot be added after the contract is approved
    Given an approved contract
    When I add a contract line
    Then the action is rejected with "BMXAA0739E"

  # Evidence: contract 1074 revision workflow.
  Scenario: A revised contract can add lines while PNDREV
    Given an approved BLANKET contract
    When I revise the contract and add a line while it is PNDREV
    Then the line can be saved
    And the revision can be approved

  # Evidence: PURCHASE contract vendor-items test.
  Scenario: Vendor item selection requires a contract vendor
    Given a contract with no vendor
    When I attempt to select vendor items
    Then the action is rejected with "BMXAA3386E"

  # Evidence: release creation dialogs.
  Scenario: Release creation requires a vendor
    Given a contract release dialog with a blank vendor
    When I confirm the release creation
    Then the action is rejected with "BMXAA6229E"

  # Evidence: expired BLANKET contract 1077.
  Scenario: An expired contract cannot create a new release
    Given a contract whose End Date has passed
    When I attempt to create a release PO
    Then the action is rejected with "BMXAA0775E"

  # Evidence: future-start contract 1079.
  Scenario: A future-start contract is WSTART and cannot create a release
    Given a contract whose Start Date is after today
    Then its status is "WSTART"
    When I attempt to create a release PO
    Then the action is rejected with "BMXAA0767E"

  # Evidence: expired PRICE contract selection test.
  Scenario: An expired PRICE contract cannot populate PR lines
    Given an expired PRICE contract
    When I attempt to use Choose Contract Items
    Then the action is rejected with "BMXAA3324"
    And no PR is created

  # Evidence: contract 1086 and PO 1121.
  Scenario: Start Date today is valid
    Given a contract whose Start Date is today
    Then the contract is active and releasable

  # Evidence: inclusive End Date boundary tests.
  Scenario: End Date today is inclusive
    Given an approved contract whose End Date is today
    Then the contract is valid on that date

  # Evidence: contracts 1088 and 1089 with MAXADMIN default BEDFORD.
  Scenario: Release site defaults to the user default insert site
    Given an approved contract authorized only for DENVER
    And the user default insert site is BEDFORD
    When I open Create Release PO
    Then the release Site field shows "BEDFORD"
    And the Site field is not derived from the contract authorized list

  # Evidence: contract 1088 rev 0; contract 1089 under default BEDFORD.
  Scenario: An unauthorized effective release site causes blank vendor behavior
    Given an approved contract that does not authorize the effective site
    When I open Create Release PO for that contract
    Then Vendor and Name are blank
    And Vendor lookup returns zero rows
    And confirming gives "BMXAA6229E"

  # Evidence: contract 1088 rev 1 after adding BEDFORD.
  Scenario: Authorizing the effective site restores contract vendor auto-population
    Given contract 1088 was changed from DENVER-only to also authorize BEDFORD
    When I open Create Release PO with default site BEDFORD
    Then Vendor is populated as "IR"
    And Name is "Ingersoll-Rand Company"

  # Evidence: contract 1089, NASHUA required when default changed.
  Scenario: An authorized non-BEDFORD effective site can create a release
    Given MAXADMIN default insert site is NASHUA
    And contract 1089 authorizes NASHUA
    When I create a release PO from contract 1089
    Then Vendor is "IR"
    And the release PO is created at site NASHUA
    # Evidence: PO 1125.

  # Evidence: PURCHASE contract 1075 and PR 1049.
  Scenario: Choose Contract Items copies the agreed price and quantity read-only
    Given approved PURCHASE contract 1075 has item 145-5481 at 250.00 for quantity 1 EACH
    When I populate PR 1049 using Choose Contract Items
    Then the PR line has unit cost 250.00 and quantity 1 EACH
    And the copied PR fields are read-only

  # Evidence: contracts 1096 at 100 and 1098 at 120 with same vendor/item/site.
  Scenario: Multiple active PRICE contracts create a price-choice ambiguity
    Given PRICE contracts 1096 and 1098 are both approved for IR and item 145-5481 at BEDFORD
    And their prices are 100.00 and 120.00 respectively
    When a requester chooses contract 1096 in View Contracts
    Then the PR uses 100.00 under contract 1096
    And native Maximo accepts the selected active contract as the price authority

  # Evidence: no-header-contract two-line PR using 1098 and 1096.
  Scenario: Different active contracts can be selected per PR line
    Given a PR with Vendor IR and no header Contract Reference
    When line 1 selects PRICE contract 1098 at 120.00
    And line 2 selects PRICE contract 1096 at 100.00
    Then line 1 has unit cost 120.00 and tax 7.20
    And line 2 has unit cost 100.00 and tax 6.00
    And quantity and cost fields on both lines are read-only

  # Evidence: PRICE contract 1098 line.
  Scenario: PRICE contract line locks Change Price on Use but permits Change Quantity on Use
    Given a PRICE contract line
    Then Change Price on Use is false and read-only
    And Change Quantity on Use is editable

  # Evidence: PURCHASE contract 1075 / PR 1049 and release contracts.
  Scenario: A copied PR line uses its selected contract's price
    Given an approved PURCHASE contract with an item price
    When I add that contract item to a linked PR
    Then the copied PR line uses the contract price
    And the copied price is read-only

  # Evidence: PR with linked 1096 and generated PO 1151.
  Scenario: A contract-linked PR converts to an approved PO retaining its price
    Given a PR contains only a linked PRICE contract line at 100.00
    When I approve the PR and create its PO
    Then the PO carries contract 1096 revision 0
    And the PO line retains unit cost 100.00
    And the PO can be approved

  # Evidence: PO 1125 copied line and API PATCH.
  @api_integrity
  Scenario: REST API can modify a UI-read-only copied release line
    Given PO 1125 is a native release PO with copied line qty 1, unit cost 100.00
    When I PATCH its poline through MXAPIPO with qty 2 and unit cost 125.00
    Then the PATCH is accepted
    And the line has qty 2, unit cost 125.00 and total 265.00 despite being read-only in UI

  # Evidence: mixed PR Create PO -> only PO 1149 for unlinked line; linked line left on closed PR.
  @maximo_gap
  Scenario: Whole-PR conversion of a mixed linked and unlinked PR strands the linked line
    Given a PR has one unlinked line and one contract-linked line
    When I run Create PO for the whole PR
    Then one PO is created with only the unlinked line
    And the PR becomes CLOSE
    And the contract-linked line remains on the closed PR without a PO

  # Evidence: cleared Contract Reference on line 1 then $80, PO 1149 APPR.
  @maximo_gap
  Scenario: Clearing Contract Reference lets a contracted PR item be repriced
    Given PR line 1 uses item 145-5481 and is locked to PRICE contract 1098 at 120.00
    When I clear the line Contract Reference
    Then the quantity and cost fields become editable
    When I set unit cost to 80.00 and save
    Then the line persists at 80.00 with Contract Reference blank
    And PO 1149 generated from that line carries 80.00
    And PO 1149 can be approved with no contract reference

  # Evidence: PO 1154 and 1155 under contract 1100.
  Scenario: An unapproved release does not consume the contract maximum
    Given approved BLANKET contract 1100 has maximum 1000 and release cap 1000
    And contract 1100 cannot exceed its maximum
    And release PO 1154 for 600 pretax is WAPPR
    When I approve release PO 1155 for 500 pretax
    Then PO 1155 becomes "APPR"
    And committed cost is 500
    And uncommitted cost remains 600
    And amount remaining is 500
    And PO 1154 remains "WAPPR"

  # Evidence: PO 1112.
  Scenario: An under-cap release is approved
    Given an approved BLANKET contract with maximum 1000 and cap 500
    When I approve a release of 100 pretax against it
    Then the release becomes "APPR"

  # Evidence: contract 1074 rev 2 and PO 1114.
  Scenario: A release over the single-release cap is rejected on pretax cost
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I approve a release of 600 pretax with tax 36
    Then the approval is rejected with "BMXAA3231E"
    And the release remains "WAPPR"

  # Evidence: contract 1092 rev 1, POs 1135 and 1136.
  Scenario: A release over a hard contract maximum is rejected
    Given an approved PURCHASE contract with maximum 150 and cap 100
    And the contract cannot exceed its maximum
    And a release of 100 pretax is already approved
    When I approve another release of 100 pretax
    Then the approval is rejected with "BMXAA3229E"
    And the second release remains "WAPPR"

  # Evidence: contract 1076, POs 1115 and 1116.
  Scenario: An exceedable contract only warns before allowing the overrun
    Given an approved BLANKET contract with maximum 350 and cap 250
    And the contract can exceed its maximum
    And one release of 200 pretax is already approved
    When I approve a second release of 200 pretax with tax 12
    Then I am warned with "BMXAA0724W"
    When I confirm the warning
    Then the second release becomes "APPR"

  # Evidence: contract 1076 View Release Costs after both releases completed.
  Scenario: An overridden maximum amount remains negative after completion
    Given an exceedable contract with maximum 350
    And two releases of 200 pretax each were approved and completed
    When I view Release Costs
    Then committed cost is 400
    And amount received is 400
    And amount remaining is -50

  # Evidence: contract 1086 rev 0 and PO 1121 on 29 Dec.
  @maximo_gap
  Scenario: An existing release created before expiry can be approved after expiry
    Given approved BLANKET contract 1086 has revision 0 and End Date 2026-12-28
    And PO 1121 for 100 pretax was created on 2026-12-28 and is WAPPR
    And the PO line has the required storeroom location
    When I approve PO 1121 on 2026-12-29
    Then PO 1121 becomes "APPR"
    And contract 1086 remains APPR revision 0

  # Evidence: PO 1120 under contract 1085.
  Scenario: A release tied to a superseded revision cannot be approved
    Given PO 1120 references contract 1085 revision 0
    And contract 1085 revision 1 has superseded revision 0
    When I approve PO 1120
    Then the approval is rejected with "BMXAA5630E"

  # Evidence: contract 1086 and PO 1121 first attempt before setting line storeroom.
  Scenario: Release line without storeroom location cannot be approved
    Given a WAPPR release PO whose line has no storeroom location
    When I attempt to approve it
    Then approval is rejected with "BMXAA3282E"
    And the release remains "WAPPR"

  # Evidence: contract1096 and PR1052 approved and converted to PO1157 on 30 Dec.
  @maximo_gap
  Scenario: An existing PR can be approved and converted after its contract expires
    Given approved PRICE contract 1096 rev 0 has Start Date and End Date 2026-12-29
    And PR 1052 was created on 2026-12-29 while valid and is WAPPR
    When I approve PR 1052 on 2026-12-30
    Then PR 1052 becomes "APPR"
    When I create a PO from PR 1052
    Then PO 1157 is created with status "APPR"
    And PO 1157 references contract 1096 rev 0
    And PR 1052 becomes "CLOSE"

  # Evidence: PO 1113 created from rev1 qty1; contract revised to rev2 qty6; PO 1114 copies qty6.
  Scenario: Release PO lines are copied from the revision used at creation
    Given contract 1074 rev 1 has quantity 1
    And PO 1113 was created from rev 1
    When contract 1074 is revised to rev 2 with quantity 6
    Then PO 1113 retains quantity 1
    And a new release PO 1114 copies quantity 6 from rev 2

  # Evidence: release POs with allowed adjustments and copied lines.
  Scenario Outline: Contract-line use flags independently control copied PO fields
    Given a contract line has Change Quantity on Use set to <change_quantity>
    And Change Price on Use set to <change_price>
    When its line is copied to a release PO
    Then PO quantity is <quantity_access>
    And PO unit cost is <price_access>

    Examples:
      | change_quantity | change_price | quantity_access | price_access |
      | false           | false        | read-only       | read-only    |
      | true            | false        | editable        | read-only    |
      | false           | true         | read-only       | editable     |
      | true            | true         | editable        | editable     |

  # Evidence: linked PR1056-like state and PO1151.
  Scenario: A linked-only PR retains contract price through PO approval
    Given PR contains one line linked to PRICE contract 1096 at 100.00
    When I approve the PR and create PO 1151
    Then PO 1151 has quantity 1 and unit cost 100.00
    And its quantity and price remain read-only
    When I approve PO 1151
    Then PO 1151 becomes "APPR"

  # Evidence: PR with vendor IR, no header contract ref, item 145-5481.
  Scenario: Multiple covering contracts require an explicit selection
    Given a PR has Vendor IR but no header Contract Reference
    When I enter item 145-5481 without using Choose Contract Items
    Then I am warned with "BMXAA3376E"
    And View Contracts lists the active contracts covering that item

  # Evidence: contract 1099; PR1057-1059; PO1152-1153.
  @maximo_gap
  Scenario: Required Date after contract End Date is still approvable
    Given approved PRICE contract 1099 has End Date 2027-01-02
    When I create a PR for its item with Required Date 2027-01-05 and approve it
    Then the PR becomes "APPR"
    When I convert it to a PO and approve the PO
    Then the PO becomes "APPR"
    # Evidence: PR1058 and PO1152, no warning/error.

  @maximo_gap
  Scenario: Required Date before contract Start Date is still approvable
    Given approved PRICE contract 1099 has Start Date 2026-12-29
    When I create a PR for its item with Required Date 2026-12-28 and approve it
    Then the PR becomes "APPR"
    When I convert it to PO1153 and approve it
    Then PO1153 has Required Date 2026-12-28
    And PO1153 becomes "APPR"

  Scenario: Required Date equal to contract End Date is approvable
    Given approved PRICE contract 1099 has End Date 2027-01-02
    When I create PR1057 with Required Date 2027-01-02
    Then the PR can be approved

  # ---------------------------------------------------------------------------
  # Receipts and invoices
  # ---------------------------------------------------------------------------

  # Evidence: TESTR001.
  Scenario: Zero receipt tolerance caps an attempted over-receipt
    Given an approved PO orders 1 EACH at 100.00 with zero receipt tolerance
    When I attempt to receive 2
    Then Maximo warns with "BMXAA7883W"
    And the warning offers to receive only 1.0

  # Evidence: TESTR002.
  Scenario: A percentage receipt tolerance derives quantity tolerance and caps beyond it
    Given an approved PO orders 1 EACH at 100.00 with Receipt Tolerance % 100
    Then Receipt Tolerance Quantity is derived as 1
    When I attempt to receive 3
    Then Maximo warns with "BMXAA7883W"
    And the warning offers to receive only 2.0

  # Evidence: TESTR002.
  Scenario: Receipt within tolerance but over ordered quantity is advisory
    Given an approved PO orders 1 EACH at 100.00 with Receipt Tolerance % 100
    When I receive 2 in total
    Then Maximo warns with "BMXAA5827W"
    And the receipt is posted for quantity 2

  # Evidence: TESTR003.
  Scenario: A flat quantity tolerance allows ordered quantity plus flat tolerance
    Given an approved PO orders 1 EACH at 100.00
    And Receipt Tolerance Quantity is 5 and Receipt Tolerance % is null
    When I receive 6
    Then the receipt posts with advisory "BMXAA5827W"
    And Material Receipts shows quantity 6

  # Evidence: TESTR003 after return +6/-6 and retry 7.
  Scenario: A flat quantity tolerance caps at ordered plus tolerance
    Given an approved PO orders 1 with flat Receipt Tolerance Quantity 5 and % null
    When I attempt to receive 7
    Then Maximo warns with "BMXAA7883W"
    And the warning offers to receive only 6.0

  # Evidence: PO1140.
  Scenario: Saving a tolerance percentage overwrites a manually entered tolerance quantity
    Given ordered quantity is 1 and Receipt Tolerance Quantity is 5 with % null
    When I enter Receipt Tolerance % 100 and save
    Then Receipt Tolerance Quantity becomes 1
    And Receipt Tolerance % remains 100

  # Evidence: PO1140 and TESTR003.
  Scenario: A receipt tolerance percentage is not derived from a flat tolerance quantity
    Given ordered quantity is 1 and Receipt Tolerance Quantity is 5 with % null
    Then Receipt Tolerance Quantity remains 5 until a percentage is supplied
    And Receipt Tolerance % remains null

  # Evidence: TESTR004 Service line.
  Scenario: Receipt Tolerance Amount is read-only when service Quantity is populated
    Given a Service PO line with Quantity 1
    Then Receipt Tolerance Amount is read-only

  # Evidence: TESTR004 cleared quantity.
  Scenario: Clearing service Quantity enables Receipt Tolerance Amount on the change event
    Given a Service PO line with Quantity 1
    When I clear Quantity
    Then Unit Cost is blank
    And Receipt Tolerance Amount becomes editable

  # Evidence: TESTR004 fresh WAPPR with qty blank and line cost zero.
  Scenario: Amount tolerance editability does not require positive Line Cost
    Given a saved WAPPR Service line has Quantity blank, Unit Cost blank, Line Cost 0
    When I close and reopen the PO line
    Then Receipt Tolerance Amount is editable

  # Evidence: TESTR004 manual qty back to 1 without save.
  Scenario: Manually setting Quantity back to1 immediately disables amount tolerance
    Given a Service line with Quantity blank and amount tolerance enabled
    When I change Quantity to 1 without saving
    Then Receipt Tolerance Amount becomes read-only

  # Evidence: TESTR004 zero coercion edge case.
  Scenario: Entering zero Quantity coerces to1 while amount field remains editable
    Given a Service line with Quantity blank and amount tolerance enabled
    When I enter Quantity 0
    Then Maximo coerces Quantity to 1
    And Receipt Tolerance Amount remains editable in that path

  # Evidence: TESTR004.
  Scenario: Direct amount tolerance persists when Quantity remains blank
    Given a Service line has Quantity blank and Unit Cost blank
    And Line Cost is 500 and Receipt Tolerance Amount is 100
    When I save, close and reopen the line
    Then Receipt Tolerance Amount remains populated at 100 and editable

  # Evidence: TESTR004 then changed back to quantity service.
  Scenario: Saving a quantity-based service line clears amount tolerance
    Given a Service line previously persisted direct Receipt Tolerance Amount 100
    When I set Quantity 1, Unit Cost 500, Line Cost 500 and save and reopen
    Then Receipt Tolerance Amount is cleared

  # Evidence: TESTR004 Receipt Tolerance %10, LineCost500.
  Scenario: Percentage receipt tolerance on a lump-sum service line derives amount tolerance
    Given a Service line has Quantity blank and Line Cost 500
    When I set Receipt Tolerance % 10
    Then Receipt Tolerance Amount becomes 50
    And Receipt Tolerance Quantity remains blank

  # Evidence: TESTR004 Service Receipts entered 600.
  Scenario: Service receipt above amount tolerance is capped
    Given a Service PO line has Line Cost 500 and Receipt Tolerance Amount 50
    When I enter receipt Line Cost 600 in Service Receipts
    Then Maximo prompts with "BMXAA7884"
    And the prompt says allowed receipt is 550.0

  # Evidence: TESTR004 after accepting prompt and returning 50.
  Scenario: Accepted service overage posts then returns to net ordered cost
    Given a Service PO line has Line Cost 500 and Receipt Tolerance Amount 50
    When I accept the BMXAA7884 adjustment for entered cost 600
    Then receipt Line Cost is posted at 550
    And Over Received Amount is 50
    When I return 50
    Then Received Cost is 500
    And Receipts status is COMPLETE

  # Evidence: TESTINV01 on TESTI001.
  Scenario: Exact invoice matches an approved fully received PO
    Given PO TESTI001 is approved and fully received for 500 pretax plus 30 tax
    When I enter invoice TESTINV01 for the same quantity and price
    Then the invoice is approved "APPR"
    And Uninvoiced Total is 0

  # Evidence: TESTINV02 on TESTI002.
  @policy_gap
  Scenario: A price-over invoice is approved with negative Uninvoiced Total
    Given PO TESTI002 is approved and fully received for 500 pretax plus 30 tax
    When I approve invoice TESTINV02 for 10 units at 55 each
    Then the invoice becomes "APPR"
    And Uninvoiced Total is -53

  # Evidence: TESTINV04 on TESTI004.
  Scenario: An underbilling invoice is approved leaving positive uninvoiced balance
    Given PO TESTI004 is approved and fully received for 500 pretax plus 30 tax
    When I approve invoice TESTINV04 for 9 units at 50 each
    Then the invoice becomes "APPR"
    And Uninvoiced Total is 53

  # Evidence: TESTINV03 on TESTI003.
  Scenario: Invoice quantity above received quantity is rejected
    Given PO TESTI003 is approved and fully received for 10 units
    When I attempt to approve an invoice for 11 units
    Then approval is rejected with "BMXAA1981E"

  # Evidence: TESTINV05 on TESTI005.
  Scenario: Invoice requiring receipt is rejected when no receipt exists
    Given PO TESTI005 is approved but has no receipt
    When I attempt to approve its invoice
    Then approval is rejected with "BMXAA1993E"

  # Evidence: contract1097, PO1148, Invoice1090.
  @maximo_gap
  Scenario: Allowed receipt tolerance can breach a hard contract maximum
    Given approved PURCHASE contract 1097 has maximum 300 and cannot exceed it
    And release PO 1148 ordered 200 pretax and was approved
    And its line receipt tolerance allows total receipt 4 units
    When I receive 4 units at 100 each
    Then Received Cost becomes 400
    And Receipts becomes COMPLETE
    And contract View Release Costs shows Committed Cost 400
    And Amount Received is 400
    And Amount Remaining is -100

  # Evidence: Invoice1090 after PO1148 receipt4.
  @maximo_gap
  Scenario: Invoice matching an over-received release is paid above contract maximum
    Given PO1148 has Received Cost 400 and approved contract1097 maximum300
    When I enter and approve Invoice1090 for 400 pretax plus 24 tax
    Then Invoice1090 is "PAID"
    And its invoice total is 424
    And Uninvoiced Total is -212
    And contract1097 Amount Remaining remains -100

  # Evidence: organization purchasing options inspection and vendor IR.
  Scenario: Organization Purchasing Options expose no invoice price variance setting
    Given organization EAGLENA Purchasing Options contains PO, Contract, Tax, PO Labor and Invoice Options
    Then Invoice Options contains no price variance or tolerance field
    And vendor IR Auto Approve Invoice is false

  # ---------------------------------------------------------------------------
  # REST API integrity
  # ---------------------------------------------------------------------------

  # Evidence: GET /maximo/oslc/os/MXPO.
  @api_integrity
  Scenario: Generic MXPO API is unavailable to MAXADMIN
    Given I authenticate to Maximo REST as MAXADMIN
    When I query object structure MXPO
    Then the response is HTTP 400
    And the message contains "BMXAA9301E"

  # Evidence: MXAPIPO create/PATCH with contractrefnum.
  @api_integrity
  Scenario: Explicit contract number attachment is rejected by API guard
    Given an approved BLANKET contract with Create Release true
    When I POST a new ordinary PO with contractrefnum1089
    Then the API returns HTTP 400 with "BMXAA3326E"
    And no PO is created

  # Evidence: TESTAPI1 and TESTAPI2 raw contractrefid.
  @api_integrity
  Scenario: Raw internal contractrefid is accepted without contract number
    Given I create a PO through MXAPIPO with contractrefid236 and no contractrefnum
    Then the API accepts the PO
    And the stored record has contractrefid236 but no contractrefnum or contract revision

  # Evidence: TESTAPI2 potype PATCH.
  @api_integrity
  Scenario: API can change ordinary PO type to REL
    Given TESTAPI2 is an API-created STD PO in WAPPR
    When I PATCH potype to REL
    Then the API accepts the change
    And TESTAPI2 has potype REL

  # Evidence: TESTAPI2 direct status PATCH after forged REL.
  @api_integrity
  Scenario: API direct status update approves forged under-limit REL PO
    Given TESTAPI2 has potype REL, raw contractrefid236 only, and pretax line value250
    When I PATCH status to APPR
    Then the API returns HTTP 204
    And TESTAPI2 becomes APPR

  # Evidence: TESTAPI3 direct status PATCH as REL.
  @api_integrity
  Scenario: API direct status approval still enforces over-limit REL cap
    Given TESTAPI3 has potype REL and pretax line value600 against cap500
    When I PATCH status to APPR
    Then the request is rejected with "BMXAA3279E"
    And the message contains "BMXAA3231E"

  # Evidence: contract1089 and contract1074 Release Costs read-only.
  @api_integrity
  Scenario: API-created forged approved POs remain off-ledger
    Given TESTAPI2 is approved REL total265 with raw contractrefid236 only
    When I view Release Costs for contract1089
    Then TESTAPI2 is absent from Purchase Orders list
    And committed cost is 0
    And uncommitted cost reflects only native PO1125
    And TESTAPI3 is absent from contract1074 ledger

  # Evidence: TESTR004 amount tolerance on service line uses BMXAA7884, not BMXAA7883W.
  Scenario: Amount-based service receipts use amount-specific warning code
    Given a lump-sum Service receipt exceeds ordered Line Cost plus amount tolerance
    When I enter the excess receipt cost
    Then Maximo presents "BMXAA7884"

  # Evidence: contract 1100, PO 1154 edited to 500 pretax and approved while PO 1155 APPR for 500.
  Scenario: A release landing exactly on the contract maximum is approved
    Given approved BLANKET contract 1100 has maximum 1000 and release cap 1000
    And contract 1100 cannot exceed its maximum
    And release PO 1155 for 500 pretax is APPR
    And release PO 1154 is WAPPR at 500 pretax with its line storeroom populated
    When I approve PO 1154
    Then PO 1154 becomes "APPR"
    And contract 1100 has committed cost 1000
    And contract 1100 has amount remaining 0

  # Evidence: contract 1100, approved POs 1154 and 1155; PO 1155 canceled on 30 Dec.
  Scenario: Cancelling an approved release releases its committed amount
    Given approved BLANKET contract 1100 has maximum 1000
    And approved release PO 1154 for 500 pretax is committed
    And approved release PO 1155 for 500 pretax is committed
    And contract 1100 has committed cost 1000 and amount remaining 0
    When I cancel approved release PO 1155
    Then PO 1155 status is "CAN"
    And Maximo reports "BMXAA3280E"
    And contract 1100 has committed cost 500
    And contract 1100 has amount remaining 500
