# Deletion request email — Colorado

Use when a target has no working webform, or when you want a dated paper trail independent of a
portal. Send from an address you control and keep the sent copy. California residents use
`request-email.md`; the statutory cites are not interchangeable.

---

**To:** {{privacy_email}}
**Cc:** {{dpo_or_legal_email}}
**Subject:** Request to delete personal information — {{subject_legal_name}}

To the Privacy Office:

I am a Colorado resident requesting the deletion of my personal information under the Colorado
Privacy Act, C.R.S. §6-1-1306(1). Please treat this email as a verifiable consumer request to
delete.

**Identifying information**, so you can locate my records:

- Name: {{legal_name}} (also known as: {{aliases}})
- Date of birth: {{dob}}
- ZIP: {{zip}}
- Email(s): {{emails}}
- Phone(s): {{phones}}
- Account / customer ID, if any: {{account_id}}

The request covers all personal information you collected about me, including information held by
processors acting on your behalf, and information you have sold or shared with third parties.
Please direct those parties to delete it as well.

Please respond within 45 days of receipt, as C.R.S. §6-1-1306(2)(a) requires. If you extend that
period by up to 45 additional days, tell me within the first 45 days and state the reason.

If you decline any part of this request, state your reasons and the appeal instructions in the
response itself, as C.R.S. §6-1-1306(2)(b) requires. I understand that an appeal must be decided
within 45 days, extendable by 60, under C.R.S. §6-1-1306(3).

This email is a deletion request. Separately, I am exercising my right to opt out of sale and
targeted advertising under C.R.S. §6-1-1306(1)(a)(IV)(B) and 4 CCR 904-3 Part 5; my browser sends
Global Privacy Control. Please treat that signal as a valid opt-out request.

Please send confirmation of completion, including the date of deletion and any categories retained,
to this address.

Sincerely,
{{name}}
{{contact_block}}

---

## Notes for the operator

- Send one email per target. CC'ing five privacy offices in one thread gives each of them a reason to
  say "we thought someone else handled it".
- Put the receipt (message ID + timestamp) straight into the ledger:
  `file --target <id> --method email --execute --attest self --receipt <message-id>`
- A Colorado denial must carry the appeal instructions. If it does not, record it and file the
  appeal as its own request with `--notes "appeal of <receipt>"` so the second clock is tracked.
- If the target replies with a portal link, use the portal **and keep the email thread** — the email
  is your proof the request existed before the portal did.
- Do not attach an ID document in the first message. Offer it only if they ask, and only through
  their secure channel. A privacy request should not become an identity-theft kit in someone's inbox.
