# Mini PRD: Lead Automation Agent

## Problem

A small services business gets enquiries from Instagram and its website form. Replies are slow and uneven, details
arrive in free text, the same person can appear twice, and serious buyers are not separated from browsers. Sales
time is wasted and good leads go cold.

## Users

- **Sales owner:** wants a short list of serious leads with the facts and the reason for the priority.
- **Lead:** wants a quick, relevant reply, and wants to be left alone if they ask.
- **Operator:** wants to see what the system did and why, and to catch errors.

## Goals

1. Capture every lead from both channels once, without duplicates.
2. Turn free text into structured details and a Hot, Warm or Cold class with a reason.
3. Reply instantly with the right next step: ask, follow up or hand over.
4. Hand over risky or unclear cases to a human, never lose a lead.
5. Keep a full audit trail.

## Non-goals (this version)

- Real message sending and real calendar booking (both simulated or a fixed link)
- Dashboards, CRM integration and multi-language support beyond basic Hinglish
- Learning scoring weights from outcomes

## Requirements

| Area | Requirement |
|---|---|
| Intake | Webhooks for Instagram and website, validated, safe to receive twice |
| Extraction | Service, budget, timeline, intent, company, location, decision-maker, contact, confidence |
| Scoring | Transparent rules with a stored reason; see the scoring rubric |
| Actions | Clarifying question, follow-up, handover with a consultation link, park, close, opt-out |
| Safety | Opt-out honoured at once; complaints, refunds, legal and abuse go to a human; message limit per lead |
| Reliability | Model timeouts and invalid output are retried, then escalated and logged |
| Audit | Input, model output with model and prompt version, decision and action for every lead |

## Key flows

1. A new buyer writes a clear request. The system scores it and either hands it over or follows up.
2. A lead leaves out the budget. The system asks once or twice, then continues with the combined facts.
3. A lead writes STOP. The system stops, at any stage, and sends nothing more.
4. The model fails. The lead goes to a human with the error logged.

## Success measures (proposed targets, not yet measured on real traffic)

| Measure | Target |
|---|---|
| Hot-lead recall | No Hot lead scored Cold; uncertain cases go to a human |
| Opt-out compliance | 100%: no automated message after an opt-out |
| Duplicate records for one person | Near zero when contact details overlap |
| Routing accuracy on the labelled set | Tracked per release in `eval/REPORT.md` |
| Share of leads needing a human | Monitored; too high means the agent adds little value |
| Cost per lead | Tracked from token usage |
| Handover acceptance rate | Share of handed-over leads that sales accepts as worth a call; tracked to tune the Hot threshold |
| Response rate to follow-ups | Share of leads that reply to a clarifying question or follow-up |

## Risks and answers

| Risk | Answer |
|---|---|
| Prompt injection in a message | The model only extracts; code decides; fixed message templates |
| Model errors or outages | Retry, repair once, then human review |
| Wrong score from a weak prompt | Labelled evaluation before each prompt change |
| Over-messaging | Hard cap of 3 automated messages per lead |
| Privacy | Synthetic data here; secrets in environment variables; message text kept out of logs |

## Open questions

- What does the business consider a Hot lead in practice? The current weights are our assumption.
- Which channel sends the real follow-ups, and under what consent rules?
- How quickly must a human respond to a Hot handover?