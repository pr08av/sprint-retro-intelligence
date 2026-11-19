# n8n Code Nodes

Both are Code nodes set to **JavaScript** and **Run Once for Each Item**.

## 1. Anonymize (node name must be exactly `Anonymize`)

```javascript
const body = $json.body || {};
const raw = typeof body.comment_text === 'string' ? body.comment_text.trim() : '';

// Roster of known names (synthetic team). For real data, use a proper PII tool.
const names = [
  'Maya','Rohan','Liam','Priya','Devon',
  'Sara','Tom','Ananya','Chris','Neil',
  'Elena','Karthik','Jake','Meera','Omar'
];

const submitter = String(body.submitted_by ?? '').trim();
if (submitter && !names.map(n => n.toLowerCase()).includes(submitter.toLowerCase())) {
  names.push(submitter);
}

let text = raw;
text = text.replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '[EMAIL]');
text = text.replace(/https?:\/\/\S+/g, '[URL]');
text = text.replace(/(^|\s)@[\w.-]+/g, '$1[HANDLE]');
text = text.replace(/\+?\d[\d\s().-]{7,}\d/g, '[PHONE]');

const escaped = names.map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
const nameRegex = new RegExp("\\b(" + escaped.join('|') + ")(?:'s)?\\b", 'gi');
text = text.replace(nameRegex, '[PERSON]');

const input_ok = raw.length >= 3 && raw.length <= 2000;

return {
  json: {
    sprint_id: String(body.sprint_id ?? '').slice(0, 20),
    team_name: String(body.team_name ?? '').slice(0, 50),
    submitted_by: String(body.submitted_by ?? '').slice(0, 50),
    raw_comment: raw.slice(0, 2000),
    anonymized_comment: text.slice(0, 2000),
    input_ok
  }
};
```

## 2. Validate (create two copies: `Validate 1` and `Validate 2`)

In `Validate 1` keep `const FINAL = false;`. In `Validate 2` change it to `const FINAL = true;`. Everything else is identical.

```javascript
const FINAL = false;            // false in "Validate 1", true in "Validate 2"
const LOW_CONFIDENCE = 0.6;

const ALLOWED = {
  'Technical / Infrastructure': ['Environment down','Tooling/API limits','CI/CD failures','Access & permissions'],
  'Process / Workflow': ['Meeting overhead','Unclear acceptance criteria','Delayed code reviews','Late handoff to QA'],
  'Scope & Product Direction': ['Mid-sprint scope creep','Sudden priority shifts'],
  'External Dependencies': ['Blocked on cross-team work','Vendor clarification'],
  'No blocker': ['None'],
  'Uncategorized': ['Uncategorized']
};
const SEVERITIES = ['High','Medium','Low','N/A'];

const meta = $('Anonymize').first().json;

function extract(j) {
  if (!j || typeof j !== 'object') return null;
  let cand = null;
  if (j.content && j.content.parts && j.content.parts[0]) {
    cand = j.content.parts[0].text !== undefined ? j.content.parts[0].text : j.content.parts[0];
  } else if (j.primary_category) {
    cand = j;
  } else if (typeof j.text === 'string') {
    cand = j.text;
  } else if (typeof j.output === 'string') {
    cand = j.output;
  }
  if (typeof cand === 'string') {
    const cleaned = cand.replace(/```json|```/gi, '').trim();
    try { return JSON.parse(cleaned); } catch (e) {}
    const m = cleaned.match(/\{[\s\S]*\}/);
    if (m) { try { return JSON.parse(m[0]); } catch (e) {} }
    return null;
  }
  return cand && typeof cand === 'object' ? cand : null;
}

function check(o) {
  if (!o || typeof o !== 'object') return { reason: 'not_json' };
  const p = o.primary_category, s = o.sub_issue_tag, v = o.severity;
  let c = o.confidence;
  if (typeof c === 'string') c = parseFloat(c);
  if (!Object.prototype.hasOwnProperty.call(ALLOWED, p)) return { reason: 'bad_category' };
  if (!ALLOWED[p].includes(s)) return { reason: 'bad_subtype' };
  if (!SEVERITIES.includes(v)) return { reason: 'bad_severity' };
  if (p === 'No blocker' ? v !== 'N/A' : v === 'N/A') return { reason: 'severity_mismatch' };
  if (typeof c !== 'number' || !isFinite(c) || c < 0 || c > 1) return { reason: 'bad_confidence' };
  if (typeof o.actionable_insight !== 'string') return { reason: 'bad_insight' };
  return { ok: true, clean: { primary_category: p, sub_issue_tag: s, severity: v, confidence: c, actionable_insight: o.actionable_insight.slice(0, 400) } };
}

const base = {
  timestamp: new Date().toISOString(),
  sprint_id: meta.sprint_id,
  team_name: meta.team_name,
  submitted_by: meta.submitted_by,
  raw_comment: meta.raw_comment,
  anonymized_comment: meta.anonymized_comment
};

const result = meta.input_ok ? check(extract($json)) : { reason: 'invalid_input' };

if (result.ok) {
  const status = result.clean.confidence < LOW_CONFIDENCE ? 'review_low_confidence' : 'auto_classified';
  return { json: { ...base, ...result.clean, status, valid: true } };
}

if (!FINAL) {
  return { json: { ...base, valid: false, reason: result.reason } };
}

return {
  json: {
    ...base,
    primary_category: 'Uncategorized',
    sub_issue_tag: 'Uncategorized',
    severity: '',
    confidence: 0,
    actionable_insight: 'Could not be classified automatically. Please review manually.',
    status: result.reason === 'invalid_input' ? 'review_invalid_input' : 'review_invalid_output',
    valid: false,
    reason: result.reason
  }
};
```

## 3. Node order and settings

```
Webhook
  -> Anonymize (Code)
  -> Input OK? (IF: {{ $json.input_ok }} is true)
       true  -> Wait 1 (2 seconds) -> Gemini 1 -> Validate 1 -> Valid? (IF: {{ $json.valid }} is true)
                    true  -> Append row in sheet
                    false -> Wait 2 (3 seconds) -> Gemini 2 -> Validate 2 -> Append row in sheet
       false -> Validate 2
```

Gemini 1 and Gemini 2 (identical):
- Model: a Flash model. Resource: Text, operation: Message a model.
- Message (Expression): `<comment>{{ $json.anonymized_comment }}</comment>`
- Options: System Message = the prompt file. Temperature = 0. Turn on **Output Content as JSON** if the option is present.
- Settings tab: **Retry On Fail** on (Max Tries 2, Wait 2000 ms). **On Error: Continue**.

Append row in sheet mapping (all as Expressions from the previous node):

| Column | Value |
|---|---|
| timestamp | `{{ $json.timestamp }}` |
| sprint_id | `{{ $json.sprint_id }}` |
| team_name | `{{ $json.team_name }}` |
| submitted_by | `{{ $json.submitted_by }}` |
| raw_comment | `{{ $json.raw_comment }}` |
| anonymized_comment | `{{ $json.anonymized_comment }}` |
| primary_category | `{{ $json.primary_category }}` |
| sub_issue_tag | `{{ $json.sub_issue_tag }}` |
| severity | `{{ $json.severity }}` |
| confidence | `{{ $json.confidence }}` |
| actionable_insight | `{{ $json.actionable_insight }}` |
| status | `{{ $json.status }}` |
| human_override | leave empty |

Status values you will see: `auto_classified`, `review_low_confidence`, `review_invalid_output`, `review_invalid_input`.
