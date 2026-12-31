# Recruiting toolkit

Start with the company and vacancy. The same three skills serve every company. Each company owns its hiring rules, job facts and approved answers.

Open the repository in Codex to use the project skills. Start with `$recruiting-agent` for a company-specific request. For example, try “Review the Chaayos Bengaluru Cook SOP and list what is missing before the first import.” This review needs no live account access.

| Recruiter request | What the agent does | Result |
| --- | --- | --- |
| “Find new Chaayos cooks in Bangalore.” | [Recruiting agent](.agents/skills/recruiting-agent/SKILL.md) finds the Bengaluru vacancy and hands its source and destination to [Job Hai](.agents/skills/job-hai-get-candidates/SKILL.md). | A preview or verified new leads, with duplicates and exceptions counted separately. |
| “Have we spoken to this candidate? What next?” | [Candidate engagement](.agents/skills/candidate-engagement/SKILL.md) checks the matched WhatsApp conversation and the private recruiting record. | Last exchange, outstanding question, next action, owner and any agreed deadline. |
| “They asked about salary and the interview location. Draft a reply.” | Match each question to the company's FAQ and check the exact vacancy. | One draft plus a private list of facts the recruiter still needs to confirm. |
| “Send the draft I approved.” | Recheck the recipient, latest message, approval and vacancy facts. | One verified outcome or an explicit reason the message was not sent. |

## Folder structure

```text
recruiter-workflow/
  README.md
  .agents/skills/
    recruiting-agent/SKILL.md
    job-hai-get-candidates/SKILL.md
    candidate-engagement/SKILL.md
  companies/
    chaayos/
      SOP.md
      FAQ.md
      jobs/cook-bengaluru.md
    _template/
      SOP.md
      FAQ.md
      jobs/role-city.md
```

## First company to review

The [Chaayos SOP](companies/chaayos/SOP.md) covers sourcing and communication. Follow-up is part of communication for now. The third SOP section is open for definition.

The [Bengaluru Cook job](companies/chaayos/jobs/cook-bengaluru.md) is the only vacancy described so far. The Job Hai URL is incomplete and the Drive destination is missing. Mumbai has no specified role yet. A third city was mentioned but not named.

### Example review

Suppose the last message about the Bengaluru Cook role reads “Night shift hai? Interview kahan hoga?” and there is no later reply. The [Chaayos FAQ](companies/chaayos/FAQ.md) matches both questions. The job record has neither fact confirmed.

**Recruiter summary** — The candidate is waiting for shift and venue details. The recruiter needs to confirm both for this vacancy. No deadline was agreed.

**WhatsApp draft** — “Namaste! Bengaluru Cook role ki shift timing aur interview ka exact address abhi confirm hona baaki hai. Details confirm hote hi hum aapko yahin batayenge.”

The recruiter can revise the draft. A draft never counts as a sent message.

## Where information belongs

| Location | Contents |
| --- | --- |
| Git | SOPs, stable job keys, FAQ wording, approved shareable facts and review dates. Review changes in a Git diff. |
| Private recruiter settings or the current authorized session | Actual Job Hai and Drive links mapped to the source and destination keys in each job file. Keys are labels until the recruiter supplies the links. |
| Private Google Drive folder | One Excel workbook per vacancy with a `Candidates` worksheet. Keep follow-up activity in that job's activity tab or the existing private application log. |
| Recruiter's local WhatsApp | Original messages and visible delivery evidence. Keep chats, candidate details, credentials and session data out of Git. |

## One Excel workbook per job

Provide a Drive folder or a dedicated workbook link for each vacancy. A shared folder can contain many jobs. The first import with new rows creates a missing workbook such as `Chaayos - Cook - Bengaluru - chaayos-cook-bengaluru-01.xlsx`. Keep the returned file link in private settings under the job's workbook key. Repeat imports append to that file.

The same person can appear once in each job they apply for. For example, if a Bengaluru Cook applicant later applies for a Mumbai vacancy, add that application to the Mumbai workbook only. Repeating either import adds no duplicate. An existing central list can be checked read-only.

## Add a company

1. Copy the entire [company template](companies/_template/) to a unique company folder under `companies/`. Use the folder name as the company key.
2. Fill in the SOP and FAQ. Copy the job template once per vacancy, rename the files and link each from the SOP. Give repeat openings distinct job keys.
3. Map private links, verify the vacancy and review each answer. Use the live job record for changing facts such as pay and venue.
4. Test a sourcing preview, a known duplicate, a missing answer and an ambiguous recipient before using live actions. No shared skill edits are needed for another company using the same channels.

Codex can discover these [repository skills](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) in `.agents/skills/`. Keep the repository together because the workflows read the shared company files. Live imports and messaging still require authorized accounts and compatible tools.
