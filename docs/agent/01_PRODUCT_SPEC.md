# After Sunday — Product Specification

## Problem

Churches often record Sunday sermons, but follow-up with people who missed the gathering is manual, inconsistent, or nonexistent.

Staff may need to:

- locate the recording
- obtain or prepare a transcript
- identify the main message
- write takeaways
- write reflection/discussion questions
- compose an email
- determine recipients
- send it

After Sunday should reduce that administrative work while preserving pastoral review and church voice.

## Decision (2026-11-29)

After approval, staff create a simple one-time follow-up send rather than a marketing-style campaign. A send goes now or at one scheduled date and time to either the church Google Group address or a pasted email list. Google Group sends use one address; email-list sends deliver one separate message per address.

## Product Promise

A church should be able to give After Sunday the **sermon**, not necessarily a prepared transcript.

```txt
Give us the sermon
→ get/review the transcript
→ generate the follow-up
→ church staff approves it
→ send it
```

## Primary Users

- pastors
- church administrators
- ministry leaders
- communications staff
- discipleship staff

These users operate inside protected `/app/*` routes.

## Recipient

Recipients may be reached through one of two audiences:

1. **Church Google Group** — one editable church address, defaulting to `TESTCHURCH123@googlegroups.com`. Google Groups distributes the email.
2. **Email list** — staff paste addresses separated by commas, spaces, or new lines. Duplicate addresses are removed case-insensitively, and each address receives a separate email.

Recipients do not need After Sunday accounts for MVP.

## Core MVP

### Authentication

- sign up
- log in
- log out
- protect `/app/*`

Supabase currently handles auth.

### Sermon Creation

Collect:

- title
- preacher
- scripture reference
- preached date
- source type

Source types:

```txt
upload
youtube
transcript
```

### Transcript Acquisition

Upload without transcript:

```txt
upload media
→ asynchronous transcription
→ transcript ready
```

Upload with transcript:

```txt
upload media
+
provided transcript
→ transcript ready
```

YouTube may use an authorized church-owned video/caption flow later. If transcript is supplied, use it.

Paste Transcript requires transcript text.

### Transcript Review

Staff must be able to read, edit, and save transcript corrections before generating follow-up content.

### Follow-Up Generation

Generate a draft from the reviewed transcript. It should eventually support:

- subject
- pastoral introduction
- sermon summary
- key takeaways
- reflection/discussion questions
- closing

The current prototype uses an editable subject/body pair.

### Human Review

Staff must be able to:

- edit generated content
- save draft
- preview recipient-facing email
- approve draft

Editing approved content should invalidate approval.

### Recipients and Sending

- A send can only be created for a sermon whose follow-up draft is approved.
- The subject and body are snapshots of the approved draft; staff cannot override them during send creation.
- Staff can send now or schedule one future date and time. There are no recurring schedules.
- Invalid or empty email lists are rejected before a send is saved, and duplicates are removed ignoring case.
- Scheduled sends re-check approval and the exact draft snapshot before delivery. If either changes, the send fails without sending.
- Each send records its status, sent time, error, and failed recipients for review.

## Future Features — Not MVP Priority

- billing/subscriptions
- complex roles/permissions
- team invitations
- advanced analytics
- public member dashboards
- public sermon pages
- drag/drop email designer
- native mobile app
- live transcription
- automated YouTube polling

## UX Principles

Pastoral, not robotic.

Prefer:

```txt
Preparing your follow-up
Draft ready for review
Review before sending
```

over:

```txt
AI output generated successfully
LLM processing completed
```

Prefer specific statuses:

```txt
Transcribing
Transcript Ready
Needs Review
Approved
Ready to Send
Sent
```
