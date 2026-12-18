# Reflection

## What I built

An agentic lead workflow: webhooks from Instagram and a website, extraction with an LLM, de-duplication, a transparent
scoring rubric, guardrails, follow-up and human handover, and an evaluation harness.

## The hardest part: where the model ends and the code begins

The tool-heavy parts were straightforward. The design question was harder: which decisions belong to the model and
which do not. I settled on a clear split. The model reads a message and reports facts. Code decides the score, the
route, the status and what is sent. This made the system explainable and testable, and it means a message cannot
instruct the system. The cost is that the rules are fixed assumptions that I chose and that real outcomes would have to
tune.

Three other design problems took time:

- **Repeated and overlapping leads.** A webhook can arrive twice, and one person can use both channels. I used the
  event ID for idempotency and contact details for matching, and found during evaluation that Instagram and website
  leads could not be matched at all until both accepted the same contact fields.
- **State across replies.** A lead who answers a question must continue the same record. State lives in the database,
  and extraction runs over the whole conversation so a new answer adds to earlier facts.
- **Uncertainty.** I decided that doubt should lead to a human, not a lower score, so that a possible Hot lead is not
  lost to a model mistake.

## What the evaluation changed

I started with the smaller model by default. Running both models on the same labelled cases showed a clear difference in
routing and in Hot-lead recall, which is why I moved to the larger one. Inspecting each failure also exposed two prompt
gaps and a missed Hinglish opt-out request; I fixed the prompt and moved the opt-out check into a deterministic rule.
Evaluation runs were also affected by API rate limits, which I treated as a reliability finding: in those runs leads
went to human review instead of being lost.

## What I would do with another day

1. **Secure and scale intake:** verify webhook signatures and process leads through a queue with workers.
2. **Real evidence for the rubric:** calibrate the weights and the confidence threshold on real outcomes, and build a
   larger held-out evaluation set that is not used for tuning, with repeated runs per model.
3. **Real delivery:** send follow-ups through a verified channel with consent handling, and book meetings through a
   calendar.
4. **Fix the known gaps:** use contact details found inside a message for de-duplication, queue failed database writes,
   and broaden multilingual opt-out detection.
5. **Operate it:** a small dashboard for the sales owner and alerts for the error queue.

## How I used AI assistance

I worked with Claude on design discussion, code drafts, tests and reviews, and I ran and verified everything on my own
machine. I can explain each decision above and what the evaluation does and does not prove.

## Cost and latency

The extraction uses about 840 tokens per lead, so cost per lead depends on the provider's token price. Latency
measured a few seconds per lead, but it varied from run to run with rate limits, so I did not use it to choose a
model. In production I would measure both on real traffic, cache the fixed prompt and move extraction to a queue.