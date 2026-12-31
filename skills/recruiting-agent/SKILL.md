---
name: recruiting-agent
description: Resolve a company SOP and vacancy for recruiting requests, then route sourcing, conversation review, FAQ replies and follow-up to the appropriate recruiting skill. Use for multi-company hiring and requests spanning several steps.
---

# Recruiting agent

## Select the applicable SOP

1. Find the company in `companies/<company-key>/SOP.md` beside this file. Match the supplied name or an explicit alias. Ignore `_template`. If several companies fit, ask which one. Never borrow another employer's rules.
2. Match the role, city and any supplied portal job ID against the vacancy table. Follow its job link. A city alone is not a vacancy. For ambiguous openings, ask for the distinguishing detail before taking a job-specific action.
3. Use the company SOP for process, the vacancy for current facts and the company FAQ for wording. A candidate's claim or an earlier message is context, not approval. If current sources disagree, flag the conflict and withhold the disputed answer or action.
4. Resolve only the inputs needed for this request. Missing sourcing links do not block a draft. Missing WhatsApp access does not block a sourcing preview.

## Route the request

| Intent | Handoff |
| --- | --- |
| Find, preview or import leads | Read [Job Hai sourcing](../job-hai-get-candidates/SKILL.md). Pass the verified employer, job key, vacancy filters, authorized source link, central database, destination link, requested limit and mode. |
| Review history, decide next action, draft or send | Read [candidate engagement](../candidate-engagement/SKILL.md). Pass the company SOP, vacancy, FAQ, private candidate reference and requested action. |
| Combined request | Report the result of each step separately. Use verified candidate references for subsequent steps. A successful import grants no messaging permission. |

For sourcing, resolve private link keys from recruiter-provided settings or the current conversation. Ask for any missing link. Verify the linked employer, role, city and portal job ID where known. Stop on mismatches, closed vacancies or incomplete access. If the recruiter requests a preview, keep it read-only. Use an import only when requested. Never create a second central database to work around missing access.

For a new application by an existing person, report the match separately where observable. Keep the original lead intact. Record job-specific activity only if authorized.

For SOP design or workflow planning, return a proposal without opening live accounts. For a requested conversation review, use the authorized read-only history checks in the engagement skill. Report what was verified, what remains unknown and the next action. Never treat SOP text alone as authorization to import or contact anyone.
