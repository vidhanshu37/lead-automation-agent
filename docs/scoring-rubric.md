# Scoring rubric

A lead is scored out of 100 from four signals. The language model only *extracts* the facts; the points are
added by code in `app/policy.py`, so the same facts always give the same score.

| Signal | Points | Why it matters for a services business |
|---|---|---|
| Budget | 40 / 25 / 10 for at least ₹1,00,000 / at least ₹40,000 / below | Money decides whether a project is worth a sales call |
| Timeline | 25 / 15 / 5 for up to 30 days / up to 90 days / longer | Short timelines mean a live need and a decision soon |
| Intent | 25 for buying, 10 for enquiring | Separates buyers from people browsing |
| Service fit | 10 if the request is a service we offer, 0 if "other" | Avoids spending time on out-of-scope work |

## Bands and actions

| Score | Class | Action |
|---|---|---|
| 80 or more | Hot | Hand over to sales and send the consultation link |
| 45 to 79 | Warm | Automated follow-up template |
| Below 45 | Cold | Parked with the reason recorded; a later reply re-qualifies the lead |

The Hot threshold is 80 so that a mid-size budget with a relaxed timeline does not count as Hot.

## Checks that run before scoring

A score never overrides these. They are checked in this order:

1. Opt-out request (pattern check in English and Hinglish, then the model's flag): no further messages.
2. Complaint, refund, legal or abuse topic: human review.
3. Request for a human: human review.
4. Model confidence below 0.6: human review.
5. Spam: closed. Support request from an existing customer: human review.
6. Missing service, budget or timeline: ask one clarifying message (at most 2 questions per lead, then a human).

## Confidence and missing information

Confidence is the model's own estimate and has not been calibrated. It is used only as a safety threshold, not as a score.
A lead waiting for a reply carries a provisional Cold score, so an unanswered lead is never over-prioritised.
When a human receives a lead, the extracted facts, the reason and the full history travel with it.

## Protecting Hot-lead recall

A wrong Hot lead costs a few minutes of sales time; a missed Hot lead costs revenue. So uncertainty always leads to
a human, never to a lower class: low confidence, extraction failure and any error route the lead to a person.
The evaluation reports Hot recall separately for this reason.

## Assumptions

Weights, bands and thresholds are our assumptions for a small Indian services agency. They are constants at the top
of `app/policy.py` and are meant to be tuned against real outcomes. Decision-maker, company and location are
extracted and stored but do not yet change the score.