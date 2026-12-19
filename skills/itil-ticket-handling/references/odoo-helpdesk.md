# Odoo Helpdesk adapter

How to do each lifecycle step on an Odoo Helpdesk ticket (`helpdesk.ticket`, Odoo 17 or later, Enterprise). The examples use a JSON-RPC helper `kw(model, method, args, **kwargs)` that calls `/web/dataset/call_kw` as the agent's own Odoo user; use whatever session helper the site provides. Check every write against the site profile first: the snippets show *how*, the profile says *whether*.

## One write path: the site's posting helper

Several agent sessions can watch the same queue, so the requester gets the same news twice unless one place checks before every post. When the site has a posting helper, it is the **only** way an agent posts on a ticket; the `message_post` snippets below then describe what the helper does, not something to run. At Optiguard:

```bash
python3 ~/work/optiguard-procesy/scripts/ticket_post.py <ticket id> <body file> [--reason odczyt|pytanie|korekta] [--stage <name>] [--ping] --apply
```

Without `--apply` it only says whether the post would pass. It refuses a second agent message within 4 hours unless the requester wrote since, the stage changed (or this call changes it), or the post is a real change: a production fix read back (`odczyt`), a question (`pytanie`) or a correction (`korekta`). The same text is refused within 24 hours whatever the reason. It adds the signature, checks the language and reads the message back. A refusal means: post nothing.

## Find the queue and the agent

```python
team = kw('ir.model.data', 'search_read',
          [['module', '=', '<module>'], ['name', '=', '<team xml id>']], fields=['res_id'])[0]['res_id']
me = kw('res.users', 'read', [<agent user id>], fields=['partner_id'])[0]['partner_id'][0]
stages = {s['name']: s['id'] for s in kw('helpdesk.stage', 'search_read',
          [['team_ids', 'in', [team]]], fields=['name'])}
```

Resolve stages and tags by XML ID or by the team's own stage list, never by a hard-coded database ID.

## New and waiting tickets

```python
for t in kw('helpdesk.ticket', 'search_read', [['team_id', '=', team]],
            fields=['id', 'name', 'stage_id', 'partner_id', 'create_date'], order='id'):
    msgs = kw('mail.message', 'search_read',
              [['model', '=', 'helpdesk.ticket'], ['res_id', '=', t['id']],
               ['message_type', 'in', ['comment', 'email']]],
              fields=['id', 'date', 'author_id', 'subtype_id', 'body'], order='id')
    mine = [m for m in msgs if m['author_id'] and m['author_id'][0] == me]
    new = not mine
    waiting = mine and any(m['id'] > mine[-1]['id'] and m['author_id'][0] != me for m in msgs)
```

- **New:** the agent never wrote on it.
- **Waiting on the agent:** someone other than the agent wrote after the agent's last entry. Read that message first.
- A form may post an automatic note (a screenshot, for example) as the agent's own user. Count only entries that start with `Agent:` or were addressed to the requester as the agent's work, or the first ticket will look handled.
- The lifecycle state is in the last `Agent:` internal note; the stage alone is not enough, because several states share one stage.

## Read the ticket

```python
t = kw('helpdesk.ticket', 'read', [ticket_id],
       fields=['name', 'description', 'stage_id', 'tag_ids', 'partner_id', 'user_id', 'priority', 'create_date'])[0]
files = kw('ir.attachment', 'search_read',
           [['res_model', '=', 'helpdesk.ticket'], ['res_id', '=', ticket_id]],
           fields=['id', 'name', 'mimetype'])
```

Download an image with `GET /web/content/<attachment id>?download=true` in the same session, save it to a scratch folder and look at it. Read the requester's user and groups (`res.users` with `partner_id = t['partner_id']`) to know what they can see. `description` is HTML; strip tags before analysis.

## Internal note

```python
kw('helpdesk.ticket', 'message_post', [ticket_id],
   body='<p>Agent: classified as change request, priority Low ...</p>', body_is_html=True,
   message_type='comment', subtype_xmlid='mail.mt_note', partner_ids=[])
```

`mail.mt_note` is visible to internal users who can read the ticket and notifies nobody.

**HTML over JSON-RPC.** A string body arrives as a plain `str`, not a `Markup`, so `message_post(body='<p>…</p>')` stores it escaped and the reader sees raw tags (`<p>`, `<ol>`). Either pass `body_is_html=True` with HTML, as in these examples (Odoo logs a warning for internal users; harmless), or send plain text with no tags at all (its line breaks collapse, so keep it to one short paragraph). Never send tags without `body_is_html=True`. Escape any text quoted from the requester with `html.escape` before putting it into an HTML body.

## Links in every message

Every ticket or chat message links what it names (owner, 2026-12-16: „use links to simplify movement, links to knowledgebase if applicable and for example links to orders”):

- each document is a clickable link to its record, `<a href="https://<host>/odoo/<model>/<id>">MG/WZ/00298</a>` (for example `stock.picking`, `sale.order`, `purchase.order`, `account.move`, `helpdesk.ticket`);
- when a how-to exists, link the Knowledge article (`/odoo/knowledge/<id>`); search `knowledge.article` by name first;
- conversations with an employee happen in a group chat that includes the owner, never 1:1 and never in OdooBot's chat (OdooBot answers every message there).

Read the posted body back: the links must render (no `&lt;a`).

## Message to the requester

Optiguard override (owner, 2026-12-03): agents do not use this call; they post the same text as an internal note (`mt_note`, no `partner_ids`), because a message to followers goes out as a real e-mail. Only a human may send a message.

```python
kw('helpdesk.ticket', 'message_post', [ticket_id],
   body='<p>Hello,</p><ol><li>…</li></ol><p>…</p>', body_is_html=True,
   message_type='comment', subtype_xmlid='mail.mt_comment', partner_ids=[requester_partner_id])
```

`mail.mt_comment` with `partner_ids` notifies exactly those partners and any followers subscribed to discussions. Check the followers before posting (`mail.followers` with `res_model='helpdesk.ticket'`); if anyone other than the requester and the support team follows, ask before posting. Whether the requester also gets an e-mail depends on their notification preference (`res.users.notification_type`: `inbox` keeps it inside Odoo). The site profile says which is expected; never send mail any other way.

## Stage change

```python
kw('helpdesk.ticket', 'write', [[ticket_id], {'stage_id': stages['In progress']}])
```

A stage with an e-mail, SMS or rating template sends it to the requester. Check `template_id`, `sms_template_id` and `rating_template_id` on the target `helpdesk.stage` before the first move; a stage with a template needs the profile's explicit consent. Odoo tracks the change in the chatter, so no extra note is needed for the move itself, only for the reason.

## After writing

Re-read the ticket and the message you just posted to confirm the write landed as intended (stage, subtype, recipients), then run the profile's guard checks.

```python
msg = kw('mail.message', 'read', [message_id], fields=['body', 'subtype_id', 'partner_ids'])[0]
assert '&lt;' not in msg['body'], 'body stored escaped: the reader sees raw tags'
```

`message_post` returns the new message's ID. If the body holds `&lt;`, the reader sees raw tags: post a corrected entry with `body_is_html=True`, and note on the ticket (internally) that the earlier entry was garbled.

## Owner's decision field

When the profile names a decision field on the ticket (a selection the owner sets with buttons, for example pending / approved as FR / approved as NFR / rejected), read it with the ticket and treat it as the scope gate:

```python
decision = kw('helpdesk.ticket', 'read', [ticket_id], fields=['<decision field>'])[0]['<decision field>']
```

Build, merge or create a requirement only when it holds one of the profile's approved values. The agent never writes it; the server should refuse such a write anyway.

## Fields not to touch without approval

Assignee, team, priority, tags, customer, SLA, and any record other than the ticket, unless the site profile allows it. Record the suggested priority in the classification note instead.

## One audience in Odoo

Agents post only internal notes (`mail.mt_note`), never messages to followers (`mail.mt_comment`): followers are notified by e-mail, notes are not, and the requester reads the notes anyway (owner, 2026-12-03). Write the notes in plain language without technical terms (see "One audience" in SKILL.md). Sign messages with the two-line signature from SKILL.md.

**The requester is pinged in Odoo** (owner, 2026-12-09, ticket #329: "she should also get odoo notifications and pings"). A silent note reaches nobody, so an answer meant for the requester is an internal note that @mentions them, when their user's `notification_type` is `inbox` (the ping stays in Odoo: bell, inbox, phone app; no e-mail):

```python
mention = Markup('<a href="/odoo/res.partner/%d" class="o_mail_redirect" data-oe-id="%d" data-oe-model="res.partner" target="_blank">@%s</a>') % (pid, pid, name)
kw('helpdesk.ticket', 'message_post', [ticket_id], body=f'<p>Agent: {mention}, …</p>', body_is_html=True,
   message_type='comment', subtype_xmlid='mail.mt_note', partner_ids=[pid])
```

Read back that `mail.notification` for the requester exists with `notification_type` `inbox`. A requester with `notification_type` `email` would get a real e-mail from the mention: post the note without `partner_ids` and ask the owner. The requester of an Optiguard „Zgłoś” report also follows its Notes and Stage Changed subtypes when they are an inbox user (`optiguard_helpdesk_category` 20.0.1.5.4), so every note and stage change pings them.

To fix a wrong note, change its body in place (`mail.message` `write` on `body`) or post one replacing note; never post "correction:" notes.
