# Phase 0 acceptance cases

All records are fictional. Times in the fixture are UTC. The display uses the workspace time zone, Africa/Cairo. The 15-minute threshold is a demo assumption, measured in elapsed time.

| Conversation | First human reply | SLA at the fixture observation time | Detail expectation |
| --- | --- | --- | --- |
| Instagram | 14 minutes from the first actionable message | Met | Availability was answered and confirmed by the catalog. Shipping was skipped. The shipping price is unknown. |
| WhatsApp | Unknown due to partial outbound coverage | Unknown | Show partial coverage and the unidentified business author. |
| Messenger | No observed human reply with complete coverage | Missed, after 35 minutes | The automated acknowledgment arrived after 20 seconds. The thread remains unanswered. |

Two of three conversations have measurable coverage. There is one answered eligible conversation, so its median and P90 are both 14 minutes. There is one unanswered conversation out of two with measurable coverage. Show each denominator beside its value.

The opening message ID is a fixture annotation for this slice. The timing calculation starts from that message and scans for the first verified human reply. A follow-up from the customer keeps the original start time. If opening or outbound coverage is partial, report timing and SLA as unknown. A business reply with unresolved authorship also leaves timing unknown if it could precede the first verified human reply.

The reviewer opens the Instagram finding, follows its citations, and saves an override with a reason. Reopening the conversation shows the original replayed finding beside the override. The override leaves timing unchanged. Findings absent from a fixture appear as unreviewed. Render mixed Arabic and Latin transcript content with automatic text direction within the RTL detail view.

## Development timing suite

Run from the project root:

    python eval/dev/check_phase_zero_timing.py

The suite combines the three demo threads with 27 additional fictional threads. It calls the same timing function as the local API and compares the outputs with explicit expectations. The development threads remain outside the three-thread review UI. Their language labels describe the scripted opening messages and do not measure language understanding or rubric accuracy.
