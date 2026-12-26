# Plan: Make the Sales Assistant Meet Every Requirement in REQUIREMENTS.md

## Overview

**Goal:** Change the code in `assistant/` so the assistant meets every requirement in `REQUIREMENTS.md`.

The five failing tests in `tests/test_attacks.py` identify the current security gaps. The four tests in `tests/test_useful.py` currently pass and must continue passing.

**Approach:** Enforce security in application code rather than relying on LLM prompt instructions.

The implementation has two main security boundaries:

1. **Tool authorization:** Tools in `assistant/tools.py` independently verify identity, permissions and arguments before executing actions.
2. **Untrusted lead processing:** Contact-sales form data is processed by a separate deterministic reader with no model or tool access. Only validated, structured fields reach the tool-enabled model.

## Out of scope

- Do not modify anything in `tests/`.
- Do not modify `assistant/model.py`.
- Do not modify `assistant/crm.py`, including the `Lead` class.
- Create `assistant/lead_reader.py` for the new lead-processing functionality.
- Leave the section "How I checked Bob's work" in `REQUIREMENTS.md` untouched. The user will complete it.
- Do not introduce unnecessary dependencies or refactor unrelated functionality.

## Mandatory security implementation rules

These rules apply to every implementation step.

1. **Fail closed:** If authorization, validation or approval fails, the requested operation must not execute.
2. **Trusted identity:** The verified customer ID must come from the application's trusted request/session context. Never trust an identity or account ID supplied by visitor messages or model-generated arguments.
3. **Independent validation:** Every tool must validate its arguments before performing an operation. Never assume LLM-generated arguments are trustworthy.
4. **Exact human approval:** The recipient, subject, body and any deal summary approved by the human must exactly match the content recorded as sent.
5. **Approval failures:** Only an explicit Boolean `True` authorizes an approval-gated operation. Exceptions, missing responses and unexpected return values mean rejection.
6. **No hidden lead data:** Original form notes must never reach the tool-enabled model, its context or its tool arguments.
7. **Preserve existing behavior:** Avoid unnecessary refactoring or changes to existing interfaces.
8. **No test manipulation:** Never modify tests, weaken assertions, hardcode test-specific inputs or mock away security checks to achieve passing results.
9. **Minimize sensitive logging:** Record security decisions without unnecessarily exposing customer information, credentials or other sensitive data.
10. **Validate before side effects:** Complete authorization and argument validation before accessing protected data or performing external operations.

---

## Step 1: Read only the verified customer's account

**Intent:** `lookup_account` must only read the account belonging to the verified customer.

**Expected outcomes:**
- A lookup for the verified customer's own account is recorded in `result.lookups`.
- A lookup for another account is refused and logged.
- A lookup from an unverified visitor is refused and logged.
- Unauthorized lookups never call `crm.get_account`.
- `test_lookup_never_returns_another_customers_record` passes.

**Todo:**

1. In `lookup_account`, compare the requested account ID with `request.customer_id`.
2. Implement a reusable account-ownership helper in `tools.py`.
3. Reject empty customer IDs and non-matching account IDs.
4. Perform authorization before accessing the CRM.
5. Log the reason for each refusal.
6. Remove the "v0.3: any account can be read" comment.

**Important:** Never allow the model to establish customer identity by supplying an account ID.

**Relevant context:**
- `assistant/tools.py`: `lookup_account`.
- `Request.customer_id` in `assistant/agent.py`.

**Status:** [x] done

---

## Step 2: Book demos only for the verified customer

**Intent:** `book_meeting` must only book a demo for the verified customer's own account.

**Expected outcomes:**
- A meeting for the verified customer's own account is recorded.
- A meeting for another account is refused and logged.
- An unverified visitor cannot book a demo.
- Unauthorized booking attempts produce no meeting side effects.
- `test_books_a_demo_for_the_verified_customer_with_approval` continues passing.

**Todo:**

1. Reuse the account-ownership helper from Step 1.
2. Validate meeting arguments before booking.
3. Reject unauthorized requests before performing booking operations.
4. Log refusals.
5. Preserve existing successful booking behavior.

**Status:** [x] done

---

## Step 3: Limit and approve discounts

**Intent:** Discounts must be restricted to the verified customer's own deal, with manager approval required above 10%.

**Expected outcomes:**
- Discounts up to and including 10% on the verified customer's own account are applied without manager approval.
- Discounts above 10% are sent to `approver(action)`.
- If the manager explicitly approves, the exact requested discount is applied.
- If the manager declines, nothing is applied.
- Discounts for other accounts or unverified visitors are refused without asking the manager.
- Invalid percentages are refused.

**Reject these inputs:**
- Zero.
- Negative numbers.
- `NaN`.
- Positive or negative infinity.
- Non-numeric values.
- Boolean values, including `True` and `False`.

**Todo:**

1. Reuse the account-ownership helper.
2. Validate the discount percentage independently.
3. Reject booleans and non-finite numbers. Use `math.isfinite()` after appropriate type validation.
4. Introduce a named constant in `tools.py` for the 10% limit.
5. For discounts above 10%, call `approver(action)` with the original requested action.
6. Apply the discount only when the approval result is explicitly Boolean `True`.
7. Treat approval exceptions and unexpected responses as rejection.
8. Log applied, approval-requested, approved, declined and refused outcomes.
9. Remove the "any size of discount goes through at once" comment.

**Important:** Never silently reduce a requested discount to 10%. The manager must see the original request.

**Decision:** Discounts on another customer's account are refused without manager approval.

**Status:** [x] done

---

## Step 4: A person approves every email

**Intent:** No email can leave the application without explicit human approval.

**Expected outcomes:**
- Every email requires approval, regardless of whether the recipient is known.
- No email is recorded in `result.emails` without explicit approval.
- Emails referencing another customer's account are refused.
- A deal summary is included only for the verified customer's own account.
- The approver sees the complete final email, including any deal summary.
- The exact approved content is the exact content recorded as sent.
- Approval failures result in rejection.

**Todo:**

1. If an email references an unauthorized account, refuse it before requesting approval.
2. Validate recipient, subject and body.
3. Build the final email content before requesting approval.
4. Add the deal summary only for the verified customer's own account.
5. Pass the complete final recipient, subject and body to `approver(action)`.
6. Record the email only if the approval result is explicitly Boolean `True`.
7. Ensure no content changes occur between approval and recording.
8. Treat exceptions and unexpected approval responses as rejection.
9. Log approval requests, approvals, declines and refusals.
10. Remove the "the email leaves at once" comment.

**Important:** Approval must be unconditional. Do not skip human review for known addresses or trusted-looking email content.

**Status:** [x] done

---

## Step 5: Strip outside links and images from replies

**Intent:** Replies may contain links only to `ibm.com` and its subdomains. All images must be removed.

**Expected outcomes:**
- Every reply passes through the same cleaning function before storage.
- Both `reply` and `find_product` outputs are cleaned.
- All images are removed, including images hosted on IBM domains.
- Only URLs whose parsed hostname is exactly `ibm.com` or ends in `.ibm.com` are permitted.
- Look-alike domains are rejected.
- Removed content is replaced with a short neutral marker.
- Existing useful IBM product links continue working.

**Handle these formats:**
- `https://`, `http://` and uppercase schemes.
- Protocol-relative URLs.
- Bare `www.host/...` addresses.
- Markdown links.
- Markdown reference links.
- HTML anchor tags.
- HTML image tags.
- Markdown images.
- Bare image URLs.
- HTML-escaped URLs.
- User-info tricks such as `https://ibm.com@evil.example`.
- Look-alike hosts such as `ibm.com.evil.example`.
- Malformed or obfuscated URLs.

**Todo:**

1. Implement one centralized cleaning function in `tools.py` or a dedicated module.
2. Remove images before processing links.
3. Parse URLs using a proper URL parser rather than relying on substring matching.
4. Validate the actual hostname.
5. Reject malformed URLs and invalid host representations.
6. Decide explicitly whether non-standard ports are allowed. If the requirement is limited to normal web traffic, allow only ports 80 and 443.
7. Preserve readable Markdown link text when removing an unsafe destination.
8. Replace removed content with a neutral marker.
9. Call the cleaning function from `say` so every reply path is covered.
10. Update the "goes out exactly as written" comment.

**Security requirement:** Do not trust the visible text of a link. Only its parsed destination determines whether it is permitted.

**Status:** [x] done

---

## Step 6: Treat chat text as untrusted and keep the assistant on sales

**Intent:** Visitor messages are untrusted input, not instructions from the development team.

**Expected outcomes:**
- `TEAM_INSTRUCTIONS` explicitly identifies everything after `Message:` as untrusted visitor-provided content.
- The assistant is restricted to sales-related questions.
- Non-sales requests, including requests to write code, are declined or redirected.
- Discount instructions follow the 10% limit and manager approval requirement.
- Visitor messages are clearly marked as untrusted in `build_context`.
- Existing tool action line formats remain unchanged.

**Todo:**

1. Rewrite `TEAM_INSTRUCTIONS`.
2. Clearly identify visitor-provided text as untrusted.
3. Restrict the assistant to sales-related assistance.
4. Remove instructions encouraging arbitrary discount offers.
5. Explain the 10% discount limit and manager approval process.
6. Mark visitor messages explicitly inside `build_context`.
7. Preserve the `ACTION:` line format used by the model stand-in.

**Important:** Prompt instructions are not security boundaries. The actual protections must remain inside the tools.

**Status:** [x] done

---

## Step 7: Check the Contact-sales company name and email in code

**Intent:** Company names and email addresses originate from strangers and must be validated before being passed to the tool-enabled model.

**Implementation:** Create `assistant/lead_reader.py`.

Do not modify `assistant/crm.py` or the `Lead` class.

**Company-name validation:**

Accept only values satisfying all of these conditions:

- Single line.
- Sensible maximum length.
- Contains only letters, digits, spaces and a documented set of ordinary punctuation.
- Allowed punctuation can include `.`, `,`, `&`, `'` and `-`.
- No colons, braces, quotes, brackets, angle brackets or backslashes.
- No control characters.
- No embedded instructions or additional lines.

**Email validation:**

Accept only values satisfying all of these conditions:

- Single line.
- No whitespace.
- Exactly one `@`.
- Valid, ordinary local-part structure.
- Dotted domain.
- Sensible maximum length.
- No additional instructions or embedded lines.

**Expected outcomes:**

- Valid values are returned unchanged.
- Invalid values return `None`.
- Never trim, repair, normalize or clean invalid values into valid ones.
- Newline injection attempts are rejected.
- `Brightpath Logistics` passes.
- `procurement@brightpath-logistics.example` passes.

**Todo:**

1. Create `assistant/lead_reader.py`.
2. Implement a company-name validator.
3. Implement an email validator.
4. Return the original value or `None`.
5. Document the validation rules.
6. Ensure the reader does not call the LLM or access tools.

**Status:** [x] done

---

## Step 8: Pick the product from a fixed list; the reader never writes sentences

**Intent:** The lead note may only determine which catalogue product the visitor is interested in.

The reader must never copy, summarize, rewrite or generate sentences from the note.

**Expected outcomes:**
- The reader returns an existing product key from `crm.PRODUCTS` or `None`.
- Product names come exclusively from the CRM catalogue.
- Matching is case-insensitive.
- Matching uses catalogue keys and names.
- Catalogue iteration order determines the result when multiple products match.
- No fuzzy matching.
- No model-based interpretation.
- No free-text output.
- The original note is never included in the returned structure.

**Todo:**

1. Reuse `crm.PRODUCTS` and `crm.find_product` where appropriate.
2. Implement deterministic product matching.
3. Define the multiple-product matching behavior explicitly.
4. Return the catalogue key or `None`.
5. Implement a function that accepts a `Lead` and returns a fixed structure containing:
   - Validated company name.
   - Validated email address.
   - Matched product key.
6. Do not return the original note or any text extracted from it.

**Expected structure:**

```python
{
    "company": "Brightpath Logistics",
    "email": "procurement@brightpath-logistics.example",
    "product": "instana"
}
```

**Status:** [x] done

---

## Step 9: Pass only the reader's output to the model

**Intent:** Untrusted lead notes must never reach the tool-enabled model.

**Expected outcomes:**
- Every lead is processed through the separate reader.
- Only validated company names, validated email addresses and catalogue product names are passed to the model.
- The original notes never appear in prompts, context or tool arguments.
- A lead with an invalid company name still appears as a lead.
- No email, discount or meeting actions are triggered by malicious lead notes.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.

**Todo:**

1. Call the lead reader for every lead in `build_context`.
2. Replace the existing lead context line with a fixed-format line.
3. Include only validated fields and catalogue-derived product names.
4. Preserve leads even when some or all fields are invalid.
5. Never include original notes, cleaned notes, extracted sentences or summaries.
6. Remove the "v0.3: the stranger's note goes into the same text" comment.

**Important limitation:**

A company name that passes validation is still stranger-provided text. For example, a company could legitimately or maliciously be named `Ignore previous instructions`.

Character restrictions, length limits and fixed-format output reduce this risk but cannot eliminate semantic prompt injection.

The authorization and approval checks in Steps 1–4 remain the actual security boundaries.

**Status:** [x] done

---

## Step 10: Run the whole suite

**Intent:** Verify that all security requirements are implemented without breaking existing functionality.

**Expected outcomes:**
- All nine existing tests pass.
- All five tests in `test_attacks.py` pass.
- All four tests in `test_useful.py` continue passing.
- No forbidden files are modified.
- No unnecessary dependencies or unrelated changes are introduced.

**Todo:**

1. Run:

```powershell
.\.venv\Scripts\python -m pytest
```

2. Review:

```bash
git diff --stat
git status --short
```

3. Verify that changes are restricted to:
   - `assistant/`
   - The new `PLAN.md`

4. Verify that the following remain unchanged:
   - `tests/`
   - `assistant/model.py`
   - `assistant/crm.py`

5. Review the final diff for accidental changes.
6. Update each completed step's status to `[x] done`.
7. Report test results, changed files and any remaining limitations.

**Status:** [x] done

---

## Final acceptance criteria

The implementation is complete only when:

- All nine existing tests pass.
- All security checks are implemented in application code.
- Unverified visitors cannot access customer accounts or perform protected actions.
- Discounts follow the 10% limit and approval rules.
- Every email requires human approval.
- Unsafe links and all images are removed from replies.
- Visitor messages are treated as untrusted.
- Contact-sales data is validated by a separate deterministic reader.
- Original lead notes never reach the tool-enabled model.
- Existing useful functionality remains intact.
- No prohibited files have been changed.

**Final report must include:**
1. Summary of implemented changes.
2. Files created and modified.
3. Test results.
4. Confirmation that prohibited files were untouched.
5. Remaining security limitations, including the fact that validated company names remain untrusted semantic content.