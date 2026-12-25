#!/usr/bin/env python3
"""Governed Odoo Project tool for agents: read projects and tasks, write under a policy, read back, audit.

Standard library only. Configuration (no secrets) is a JSON file: see ``references/configuration.md``. Credentials
come from a KeePassXC adapter (``keepass``) or, for a sandbox, from the environment (``env``); the value stays in
memory and is never printed. Every write is checked against the policy before it is sent, read back after it is
sent, and appended to a JSON-lines audit log. Deletion is always refused. Writes never send e-mail: assignment
notices are suppressed and comments are internal notes.

    python odoo_project.py --env staging projects
    python odoo_project.py --env production tasks --project 12 --open
    python odoo_project.py --env production health --project 12
    python odoo_project.py --env production create-task --project 12 --name "Write the charter" --assignee 14
"""
from __future__ import annotations

import argparse
import datetime as dt
import getpass
import gzip
import html
import http.cookiejar
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

DEFAULT_CONFIG = Path('.agents') / 'odoo-project.json'
# action -> mode: auto (write, read back, audit), owner (needs --owner-approved "<owner's words>"), deny
POLICY = {
    'task_create': 'auto', 'task_update': 'auto', 'task_comment': 'auto', 'time_log': 'auto',
    'milestone_create': 'auto', 'milestone_update': 'auto', 'project_status': 'auto',
    'task_archive': 'auto', 'project_archive': 'owner',
    'project_create': 'owner', 'project_settings': 'owner', 'member_change': 'owner', 'delete': 'deny',
}
REVIEW_STATES = ('02_changes_requested', '03_approved')  # 01_in_progress is Odoo's default for every open task
LIMITS = {'wip_per_user': 3, 'update_every_days': 7, 'blocked_days': 3, 'stale_days': 7}
# no e-mail from agent writes: no "you have been assigned" notice, no auto-subscription of the agent
QUIET = {'mail_auto_subscribe_no_notify': True, 'mail_create_nosubscribe': True, 'mail_notify_force_send': False}
TASK_FIELDS = ['id', 'name', 'project_id', 'stage_id', 'state', 'user_ids', 'date_deadline', 'milestone_id',
               'parent_id', 'tag_ids', 'depend_on_ids', 'priority', 'write_date', 'create_date']
STATUSES = ('on_track', 'at_risk', 'off_track', 'on_hold', 'done')
CLOSED = ('1_done', '1_canceled')


class OdooError(RuntimeError):
    """An error Odoo returned, or a refusal of this tool."""


class NotSaved(OdooError):
    """A comment was posted, but its text is not in the message read back."""


# --- configuration and credentials --------------------------------------------------------------------------------

def load_config(path):
    path = Path(path or os.environ.get('ODOO_PROJECT_CONFIG') or DEFAULT_CONFIG).expanduser()
    if not path.is_file():
        raise OdooError('no configuration at %s (see references/configuration.md)' % path)
    config = json.loads(path.read_text(encoding='utf-8'))
    config['policy'] = {**POLICY, **config.get('policy', {})}
    config['policy']['delete'] = 'deny'  # not configurable
    config['limits'] = {**LIMITS, **config.get('limits', {})}
    return config


def environment(config, name):
    name = name or config.get('default_environment')
    envs = config.get('environments', {})
    if name not in envs:
        raise OdooError('unknown environment %r; configured: %s' % (name, ', '.join(sorted(envs))))
    return name, envs[name]


def credential(spec):
    """(login, password) from the configured provider, held in memory only."""
    kind = spec.get('provider', 'keepass')
    if kind == 'keepass':
        sys.path.insert(0, str(Path(spec['adapter_dir']).expanduser()))
        from keepass_access import read_login  # the workstation's KeePassXC adapter
        found = read_login(spec['service'], entry_uuid=spec.get('entry_uuid'))
        return found.username, found.password
    if kind == 'env':
        return os.environ[spec['login_var']], os.environ[spec['password_var']]
    if kind == 'prompt':
        return spec['login'], getpass.getpass('Odoo password for %s: ' % spec['login'])
    raise OdooError('unknown credential provider %r' % kind)


# --- JSON-RPC session --------------------------------------------------------------------------------------------

MARK = 'NO_ODOO_IN_TESTS'  # set in a test process, for a child whose parent has ended
LOCAL = ('localhost', '127.0.0.1', '::1')
TEST_NAME = re.compile(r'(^|[./\\])(unittest|pytest|py\.test)([./\\]__main__(\.py)?|\.exe)?$'
                       r'|_(cases|test|sprawdzenia)(\.py)?$|(^|[./\\])test_\w+(\.py)?$')
RUNS_TESTS = re.compile(r'\b(unittest|pytest)\b')
PYTHON = re.compile(r'(^|[/\\])(python|pypy|pytest|py\.test)[\d.]*t?(\.exe)?$')
WRAPPERS = ('coverage', 'pdb', 'cProfile', 'profile', 'trace')


def _is_test(name):
    return bool(TEST_NAME.search(name))


def started_as_tests(argv):
    """True for `python [options] -m unittest ...`, `pytest ...`, a test file as the program, a runner given with -c,
    and those under coverage or pdb. Option values (`-X dev`, `-W ignore`) are not the program."""
    words = list(argv[1:])
    while words:
        word = words.pop(0)
        if not word.startswith('-'):
            return _is_test(word) or word.rsplit('/', 1)[-1] in WRAPPERS and any(map(_is_test, words))
        if word == '-':
            return False
        if word == '--check-hash-based-pycs':
            del words[:1]
        for i, letter in enumerate('' if word.startswith('--') else word[1:], 2):
            if letter in 'cmWX':
                value = word[i:] or (words.pop(0) if words else '')
                if letter == 'c':
                    return bool(RUNS_TESTS.search(value))
                if letter == 'm':
                    return _is_test(value) or value in WRAPPERS and any(map(_is_test, words))
                break
    return False


def parents():
    """The command lines of the processes above this one, nearest first; [] where /proc does not exist."""
    pid, found = os.getppid(), []
    while pid > 1:
        try:
            with open('/proc/%d/cmdline' % pid, 'rb') as handle:
                found.append(os.fsdecode(handle.read()).split('\0')[:-1])
            with open('/proc/%d/stat' % pid, 'rb') as handle:
                pid = int(handle.read().rpartition(b')')[2].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return found


def in_tests():
    """True while a test runs: by the start of this process or of one above it (only Python processes are judged, so
    a shell, hook or job that runs tests beside other work is not one), by a runner's frame on the stack, or by the
    mark that a test process leaves for its children (a child whose parent has ended)."""
    found = bool(os.environ.get(MARK)) or started_as_tests(sys.orig_argv)
    frame = None if found else sys._getframe(1)
    while frame and not found:
        found = frame.f_globals.get('__name__', '').split('.')[0] in ('unittest', '_pytest')
        frame = frame.f_back
    found = found or any(PYTHON.search(argv[0]) and started_as_tests(argv) for argv in parents() if argv)
    if found:
        os.environ[MARK] = '1'
    return found


in_tests()  # at import: a detached child, whose parents are gone, finds the mark of its test


class Odoo:
    def __init__(self, url, timeout=60):
        self.url, self.timeout, self.uid = url.rstrip('/'), timeout, None
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def raw(self, path, data=None, headers=None):
        # a test that forgot its fake connection must not change a real Odoo: a test run reaches only this machine
        if urllib.parse.urlsplit(self.url).hostname not in LOCAL and in_tests():
            raise OdooError('refused: a test run tried to open %s; use a fake connection' % self.url)
        # compressed: 1754 tasks are 13.5 MB plain and 2.2 MB gzipped (23.12.2026); the caller's headers win
        request = urllib.request.Request(self.url + path, data, {'Accept-Encoding': 'gzip', **(headers or {})})
        with self.opener.open(request, timeout=self.timeout) as response:
            body, reply_headers = response.read(), dict(response.headers)
            if (response.headers.get('Content-Encoding') or '').strip().lower() == 'gzip':
                try:
                    body = gzip.decompress(body)
                except (OSError, EOFError, zlib.error) as error:
                    raise OdooError('broken gzip reply (%d bytes) from %s%s: %s'
                                    % (len(body), self.url, path, error)) from error
        return body.decode('utf-8', 'replace'), reply_headers

    def call(self, path, params):
        body = json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}).encode()
        reply = json.loads(self.raw(path, body, {'Content-Type': 'application/json'})[0])
        if reply.get('error'):
            data = reply['error'].get('data') or {}
            raise OdooError('%s: %s' % (data.get('name'), (data.get('message') or '').strip()[:400]))
        return reply.get('result')

    def kw(self, model, method, *args, **kwargs):
        return self.call('/web/dataset/call_kw/%s/%s' % (model, method),
                         {'model': model, 'method': method, 'args': list(args), 'kwargs': kwargs})


def database(odoo, env):
    if env.get('db'):
        return env['db']
    pattern = re.compile(env.get('db_pattern') or r'.+')
    found = set()
    try:
        found |= {n for n in odoo.call('/web/database/list', {}) or [] if pattern.fullmatch(n)}
    except Exception:  # the list is often disabled; fall back to the login page
        text, headers = odoo.raw('/web/login')
        found |= set(re.findall(pattern.pattern, text + ' '.join(map(str, headers.values()))))
    if len(found) != 1:
        raise OdooError('database not unique on %s (%s); set "db" in the configuration' % (odoo.url, sorted(found)))
    return found.pop()


def connect(config, name):
    name, env = environment(config, name)
    odoo = Odoo(env['url'])
    login, password = credential(env['credential'])
    info = odoo.call('/web/session/authenticate', {'db': database(odoo, env), 'login': login, 'password': password})
    if expected := env.get('expected_login'):
        if info.get('username') != expected:
            raise OdooError('logged in as %r, expected the agent login %r' % (info.get('username'), expected))
    odoo.uid, odoo.env_name, odoo.env, odoo.login = info['uid'], name, env, info.get('username')
    config['policy'].update(env.get('policy', {}))  # e.g. a sandbox lets agents create projects
    config['policy']['delete'] = 'deny'
    return odoo


# --- policy, read-back, audit -------------------------------------------------------------------------------------

def guard(config, action, approval, odoo=None):
    mode = config['policy'].get(action, 'deny')
    error = None
    if mode == 'deny':
        error = 'refused: %s is denied by policy' % action
    elif mode == 'owner' and not (approval or '').strip():
        error = 'refused: %s needs the owner\'s yes; pass --owner-approved "<the owner\'s words>"' % action
    if error:
        if odoo is not None:
            audit(config, odoo, action, None, [], {}, approval, None, refused=True, error=error)
        raise OdooError(error)
    return mode


def audit(config, odoo, action, model, ids, values, approval, readback, refused=False, error=None):
    path = Path(config.get('audit_log') or '~/.odoo-project/audit.jsonl').expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {'at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'env': odoo.env_name,
           'uid': odoo.uid, 'action': action, 'model': model, 'ids': ids, 'values': values,
           'owner_approved': approval or None, 'readback_ok': readback, 'refused': refused, 'error': error}
    with path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(row, ensure_ascii=False, default=str) + '\n')


def same(expected, actual):
    """Odoo returns many2one as [id, name] and x2many as id lists; compare those against the ids we wrote."""
    if isinstance(actual, list) and len(actual) == 2 and isinstance(actual[1], str):
        actual = actual[0]
    if isinstance(expected, list) and expected and isinstance(expected[0], (list, tuple)):
        expected = sorted(expected[0][2]) if expected[0][0] == 6 else expected
        actual = sorted(actual or [])
    if actual is False and expected in (None, ''):
        return True
    if isinstance(expected, str) and isinstance(actual, str) and re.fullmatch(r'\d{4}-\d\d-\d\d', expected):
        return actual[:10] == expected  # a date written into a datetime field
    return expected == actual


def write(config, odoo, action, model, values, record_id=None, approval=None):
    """Create (no ``record_id``) or update one record under the policy, read it back, audit it."""
    guard(config, action, approval, odoo)
    try:
        if record_id is None:
            record_id = odoo.kw(model, 'create', [values], context=QUIET)[0]
        else:
            odoo.kw(model, 'write', [record_id], values, context=QUIET)
    except Exception as error:
        audit(config, odoo, action, model, [record_id] if record_id else [], values, approval, False,
              error=str(error)[:400])
        raise
    checked = {k: v for k, v in values.items() if not k.startswith('description') and k != 'body'}
    back = odoo.kw(model, 'read', [record_id], list(checked), context={'active_test': False}) if checked else [{}]
    wrong = sorted(k for k, v in checked.items() if not same(v, back[0].get(k)))
    audit(config, odoo, action, model, [record_id], values, approval, not wrong)
    if wrong:
        raise OdooError('read-back differs on %s %s: %s' % (model, record_id, ', '.join(wrong)))
    return record_id


BLOCKS = ('p', 'br', 'ul', 'ol', 'li', 'pre', 'h3', 'h4', 'table', 'thead', 'tbody', 'tr', 'th', 'td')
SIMPLE = BLOCKS + ('b', 'strong', 'i', 'em', 'u', 'code', 'a')
SIMPLE_TAG = re.compile(r'<(/?)(%s)((?: href="[^"<>\s]+")?)\s*(/?)>' % '|'.join(SIMPLE))
BLOCK_TAG = re.compile(r'\s*(</?(?:%s)/?>)\s*' % '|'.join(BLOCKS))
WEB = ('https://', 'http://')
ANY_TAG = re.compile(r'<(/?)([a-z][a-z0-9-]*)\b[^<>]*>', re.I)
# HTML that is refused even without its closing tag; any other lone <word> is a placeholder and stays text
OTHER_HTML = {'h1', 'h2', 'h5', 'h6', 'div', 'span', 'img', 'hr', 's', 'del', 'strike', 'sub', 'sup', 'small', 'mark', 'font',
              'center', 'blockquote', 'dl', 'dt', 'dd', 'tfoot', 'caption', 'colgroup', 'col', 'iframe', 'style', 'svg',
              'video', 'audio', 'form', 'input', 'button', 'section', 'article', 'header', 'footer', 'nav'}


def refuse_unknown_tags(text):
    """Refuse text with an HTML tag the converter does not know: the reader would see the raw tag. Scripts stay text."""
    unknown = {name.lower() for closing, name in ANY_TAG.findall(text or '') if closing or name.lower() in OTHER_HTML}
    unknown -= {*SIMPLE, 'script'}
    if unknown:
        raise OdooError('unknown tags %s, nothing written; allowed tags: %s. To show a tag as words write it as '
                        '<code>&lt;div&gt;</code>' % (', '.join('<%s>' % name for name in sorted(unknown)), ' '.join(SIMPLE)))


def balanced(tags, link_prefixes):
    """The tags to keep, without the links outside ``link_prefixes``; None when they are not balanced."""
    keep, opened = [], []
    for tag in tags:
        closing, name, href, _ = tag.groups()
        if bool(href) != (name == 'a' and not closing):
            return None
        good = not href or href[len(' href="'):].startswith(tuple(link_prefixes))
        if closing:
            if not opened or opened[-1][0] != name:
                return None
            good = opened.pop()[1]
        elif name != 'br':
            opened.append((name, good))
        if good:
            keep.append(tag)
    return None if opened else keep


def simple_tags(text, link_prefixes):
    """The tags of simple HTML in ``text`` (no attributes but a link's href); only its links when they are not balanced."""
    tags = list(SIMPLE_TAG.finditer(text))
    keep = balanced(tags, link_prefixes)
    return keep if keep is not None else balanced([tag for tag in tags if tag[2] == 'a'], link_prefixes) or []


def note_body(text, link_prefixes=WEB):
    """The HTML of a note or a description: simple balanced HTML keeps its formatting, everything else is text."""
    parts, last, tags = [], 0, simple_tags(text, link_prefixes)
    clean = html.unescape if tags else str  # inside HTML „&amp;” already means „&”
    for tag in tags:
        closing, name, href, _ = tag.groups()
        href = re.sub(r'&(?!#?\w+;)', '&amp;', href)
        parts += [html.escape(clean(text[last:tag.start()])), '<%s%s%s>' % (closing, name, href)]
        last = tag.end()
    body = ''.join(parts) + html.escape(clean(text[last:]))
    if not BLOCK_TAG.search(body):
        return '<p>%s</p>' % body.replace('\n', '<br/>')
    return '<div>%s</div>' % BLOCK_TAG.sub(r'\1', body).replace('\n', '<br/>')


def rich_text(text, link_prefixes=()):
    """:func:`note_body` for a description: a link only when its URL starts with one of ``link_prefixes`` (configuration
    ``link_prefixes``, e.g. the organisation's GitHub and Odoo); no prefix, no link."""
    return note_body(text, link_prefixes)


def description_html(text, link_prefixes=()):
    """A description typed on the command line: refused with an unknown tag, else :func:`rich_text`."""
    refuse_unknown_tags(text)
    return rich_text(text or '', link_prefixes)


def shown(body):
    """The words a reader sees in an HTML body, on one line."""
    text = re.sub(r'</?(?:%s|div)\b[^>]*>' % '|'.join(BLOCKS), ' ', body or '')
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', text)).split())


def post_note(config, odoo, model, record_id, text, approval=None):
    """Post an internal note and read it back: (message id, the text Odoo stored, whether it is the whole text)."""
    guard(config, 'task_comment', approval, odoo)
    body = note_body(text)
    if not shown(body):
        raise OdooError('an empty comment is not posted')
    message = odoo.kw(model, 'message_post', [record_id], body=body, body_is_html=True,
                      message_type='comment', subtype_xmlid='mail.mt_note', context=QUIET)
    message = message[0] if isinstance(message, list) and message else message
    rows = odoo.kw('mail.message', 'read', [message], ['body']) if message else []
    stored = shown(rows[0]['body']) if rows else ''
    saved = stored.replace(' ', '') == shown(body).replace(' ', '')
    audit(config, odoo, 'task_comment', model, [record_id], {'body': text, 'message': message}, approval, saved)
    return message, stored, saved


def note(config, odoo, model, record_id, text, approval=None):
    """An internal note in the chatter (never an e-mail to followers); the audit log says whether it was read back."""
    return post_note(config, odoo, model, record_id, text, approval)[0]


# --- reads ----------------------------------------------------------------------------------------------------------

def projects(odoo, args):
    domain = [] if args.all else [('active', '=', True)]
    return odoo.kw('project.project', 'search_read', domain, ['id', 'name', 'user_id', 'stage_id', 'tag_ids',
                   'date_start', 'date', 'last_update_status', 'task_count'], order='name')


def project(odoo, args):
    pid = args.project
    data = odoo.kw('project.project', 'read', [pid], ['id', 'name', 'user_id', 'stage_id', 'tag_ids', 'date_start',
                   'date', 'last_update_status', 'description', 'type_ids', 'allow_milestones',
                   'allow_task_dependencies', 'privacy_visibility'])[0]
    data['stages'] = odoo.kw('project.task.type', 'search_read', [('project_ids', 'in', [pid])],
                             ['id', 'name', 'sequence', 'fold'], order='sequence')
    data['milestones'] = odoo.kw('project.milestone', 'search_read', [('project_id', '=', pid)],
                                 ['id', 'name', 'deadline', 'is_reached'], order='deadline')
    data['updates'] = odoo.kw('project.update', 'search_read', [('project_id', '=', pid)],
                              ['id', 'name', 'status', 'progress', 'date', 'user_id'], order='date desc', limit=3)
    return data


def task_domain(args):
    domain = []
    if args.project:
        domain.append(('project_id', '=', args.project))
    if args.assignee:
        domain.append(('user_ids', 'in', [args.assignee]))
    if args.stage:
        domain.append(('stage_id', '=', args.stage))
    if args.open:
        domain.append(('state', 'not in', list(CLOSED)))
    if args.search:
        domain.append(('name', 'ilike', args.search))
    return domain


def tasks(odoo, args):
    return odoo.kw('project.task', 'search_read', task_domain(args), TASK_FIELDS, order='priority desc, id',
                   limit=args.limit)


def task(odoo, args):
    data = odoo.kw('project.task', 'read', [args.task], TASK_FIELDS + ['description', 'child_ids'])[0]
    data['messages'] = odoo.kw('mail.message', 'search_read', [('model', '=', 'project.task'),
                               ('res_id', '=', args.task), ('message_type', '!=', 'notification')],
                               ['date', 'author_id', 'body'], order='date desc', limit=args.messages)
    return data


# --- health: the framework's checks -----------------------------------------------------------------------------

def age_days(stamp, today):
    return (today - dt.date.fromisoformat(str(stamp)[:10])).days if stamp else None


def task_findings(rows, limits, today, backlog):
    findings, wip = [], {}
    for row in rows:
        label = 'task %s %r' % (row['id'], row['name'])
        stage = (row.get('stage_id') or [0, ''])[1]
        if not row.get('user_ids'):
            findings.append(('amber', label, 'no owner'))
        if row.get('date_deadline') and age_days(row['date_deadline'], today) > 0:
            findings.append(('amber', label, 'past its deadline %s' % str(row['date_deadline'])[:10]))
        if row.get('state') == '04_waiting_normal' and age_days(row['write_date'], today) > limits['blocked_days']:
            findings.append(('amber', label, 'waiting on a dependency for over %s days' % limits['blocked_days']))
        elif age_days(row.get('write_date'), today) > limits['stale_days'] and stage not in backlog:
            findings.append(('info', label, 'untouched for over %s days' % limits['stale_days']))
        if row.get('state') in REVIEW_STATES and stage in backlog:
            findings.append(('amber', label, 'state %s but stage %r: move the stage or reset the state'
                             % (row['state'], stage)))
        if stage not in backlog:
            for user in row.get('user_ids') or []:
                wip[user] = wip.get(user, 0) + 1
    for user, count in sorted(wip.items()):
        if count > limits['wip_per_user']:
            findings.append(('amber', 'user %s' % user, '%s tasks in progress, limit %s' % (count, limits['wip_per_user'])))
    return findings


def project_findings(data, limits, today):
    findings = []
    for milestone in data['milestones']:
        if not milestone['is_reached'] and milestone['deadline'] and age_days(milestone['deadline'], today) > 0:
            findings.append(('red', 'milestone %s %r' % (milestone['id'], milestone['name']), 'past its deadline'))
    last = data['updates'][0] if data['updates'] else None
    if not last or age_days(last['date'], today) > limits['update_every_days']:
        findings.append(('amber', 'project', 'no status update in %s days' % limits['update_every_days']))
    if not data.get('allow_task_dependencies'):
        findings.append(('info', 'project', 'task dependencies are off'))
    if not data.get('allow_milestones'):
        findings.append(('info', 'project', 'milestones are off'))
    return findings


def rag(findings):
    levels = {level for level, _where, _what in findings}
    return 'off_track' if 'red' in levels else 'at_risk' if 'amber' in levels else 'on_track'


def health(odoo, args, config):
    today = dt.date.today()
    if args.project in config.get('template_projects', []):
        return {'project': args.project, 'template': True, 'suggested_status': None, 'findings': []}
    data = project(odoo, args)
    args.open, args.assignee, args.stage, args.search, args.limit = True, None, None, None, 2000
    backlog = set(config.get('backlog_stages', []))
    findings = project_findings(data, config['limits'], today) + task_findings(tasks(odoo, args), config['limits'],
                                                                             today, backlog)
    return {'project': data['name'], 'suggested_status': rag(findings),
            'findings': [{'level': lv, 'where': where, 'what': what} for lv, where, what in findings]}


# --- writes ---------------------------------------------------------------------------------------------------------

def task_values(args, link_prefixes=()):
    values = {}
    for field, arg in (('name', 'name'), ('project_id', 'project'), ('stage_id', 'stage'),
                       ('date_deadline', 'deadline'), ('milestone_id', 'milestone'), ('parent_id', 'parent'),
                       ('priority', 'priority'), ('description', 'description')):
        if getattr(args, arg, None) not in (None, ''):
            values[field] = getattr(args, arg)
    for field, arg in (('user_ids', 'assignee'), ('tag_ids', 'tag'), ('depend_on_ids', 'depends_on')):
        if getattr(args, arg, None):
            values[field] = [(6, 0, sorted(set(getattr(args, arg))))]
    if values.get('description'):
        values['description'] = description_html(values['description'], link_prefixes)
    return values


def moment(text):
    """A past date and hour with its time zone (none given: this machine's)."""
    try:
        at = dt.datetime.fromisoformat(text).astimezone()
    except ValueError:
        at = None
    if at is None or len(text) < 16 or at > dt.datetime.now().astimezone():
        raise argparse.ArgumentTypeError('%r is not a past date and hour, e.g. 2026-12-01T09:30' % text)
    return at.isoformat(timespec='seconds')


def request_time(odoo, args, config, record_id):
    """When the work was asked for, as an internal note on the new task and one audit row; a task made after its work began
    says so, because the time from request to result is not comparable for it. Nothing given: nothing guessed."""
    asked, started = args.asked_at, args.work_started
    if not (asked or started):
        return {}
    times = {'asked_at': asked, 'work_started_at': started, 'made_after_start': bool(started)}
    lines = ['Asked at: %s' % asked] if asked else []
    lines += ['Work began before this task was made: %s' % started] if started else []
    _message, _stored, saved = post_note(config, odoo, 'project.task', record_id, '\n'.join(lines), args.owner_approved)
    audit(config, odoo, 'task_request_time', 'project.task', [record_id], times, args.owner_approved, saved)
    return {**times, 'request_note_saved': saved}


def create_task(odoo, args, config):
    if not (args.name and args.project):
        raise OdooError('a task needs --name and --project')
    own = config.get('task_commands', {}).get(str(args.project))
    if own:
        raise OdooError('tasks of project %s are made with: %s' % (args.project, own))
    values = task_values(args, config.get('link_prefixes', ()))
    task_id = write(config, odoo, 'task_create', 'project.task', values, approval=args.owner_approved)
    return {'task': task_id, **request_time(odoo, args, config, task_id)}


def update_task(odoo, args, config):
    values = task_values(args, config.get('link_prefixes', ()))
    if args.state:
        values['state'] = args.state
    if not values:
        raise OdooError('nothing to change')
    return {'task': write(config, odoo, 'task_update', 'project.task', values, args.task, args.owner_approved)}


def comment(odoo, args, config):
    """One line for the caller, not JSON: the message id and the text as Odoo stored it."""
    refuse_unknown_tags(args.body)
    message, stored, saved = post_note(config, odoo, 'project.task', args.task, args.body, args.owner_approved)
    if not saved:
        raise NotSaved('COMMENT_NOT_SAVED %s task %s, read back: %s' % (message, args.task, stored or 'nothing'))
    return 'COMMENT_SAVED %s %s' % (message, stored)


def log_time(odoo, args, config):
    project_id = odoo.kw('project.task', 'read', [args.task], ['project_id'])[0]['project_id'][0]
    values = {'task_id': args.task, 'project_id': project_id, 'unit_amount': args.hours, 'name': args.body,
              'date': args.date or dt.date.today().isoformat()}
    if args.employee:
        values['employee_id'] = args.employee
    return {'timesheet': write(config, odoo, 'time_log', 'account.analytic.line', values, approval=args.owner_approved)}


def milestone(odoo, args, config):
    values = {k: v for k, v in (('name', args.name), ('project_id', args.project), ('deadline', args.deadline))
              if v not in (None, '')}
    action = 'milestone_update' if args.milestone else 'milestone_create'
    return {'milestone': write(config, odoo, action, 'project.milestone', values, args.milestone, args.owner_approved)}


def status(odoo, args, config):
    values = {'project_id': args.project, 'name': args.name, 'status': args.status, 'progress': args.progress,
              'description': description_html(args.body, config.get('link_prefixes', ()))}
    return {'update': write(config, odoo, 'project_status', 'project.update', values, approval=args.owner_approved)}


def project_settings(odoo, args, config):
    values = {field: getattr(args, arg) == 'on' for field, arg in (
        ('allow_milestones', 'milestones'), ('allow_task_dependencies', 'dependencies')) if getattr(args, arg)}
    if args.description is not None:
        values['description'] = description_html(args.description, config.get('link_prefixes', ()))
    if args.name:
        values['name'] = args.name
    if not values:
        raise OdooError('nothing to change')
    return {'project': write(config, odoo, 'project_settings', 'project.project', values, args.project,
                             args.owner_approved)}


def archive(odoo, args, config):
    """Archive (never delete) a task or a project; a project needs the owner's yes by default."""
    if bool(args.task) == bool(args.project):
        raise OdooError('archive needs exactly one of --task or --project')
    action, model, rid = (('task_archive', 'project.task', args.task) if args.task
                          else ('project_archive', 'project.project', args.project))
    return {'archived': write(config, odoo, action, model, {'active': False}, rid, args.owner_approved)}


def members(odoo, args, config):
    """Follow or unfollow a project (its members for internal visibility); never notifies by e-mail."""
    guard(config, 'member_change', args.owner_approved, odoo)
    partner = lambda ids: [u['partner_id'][0] for u in odoo.kw('res.users', 'read', ids, ['partner_id'])]  # noqa: E731
    add, remove = partner(args.add or []), partner(args.remove or [])
    if add:
        odoo.kw('project.project', 'message_subscribe', [args.project], partner_ids=add, context=QUIET)
    if remove:
        odoo.kw('project.project', 'message_unsubscribe', [args.project], partner_ids=remove, context=QUIET)
    now = set(odoo.kw('project.project', 'read', [args.project], ['message_partner_ids'])[0]['message_partner_ids'])
    ok = set(add) <= now and not set(remove) & now
    audit(config, odoo, 'member_change', 'project.project', [args.project], {'add': add, 'remove': remove},
          args.owner_approved, ok)
    if not ok:
        raise OdooError('read-back differs on project %s followers' % args.project)
    return {'project': args.project, 'follower_partners': sorted(now)}


def create_project(odoo, args, config):
    guard(config, 'project_create', args.owner_approved, odoo)
    if args.template:
        new = odoo.kw('project.project', 'copy', [args.template], {'name': args.name}, context=QUIET)
        new_id = new[0] if isinstance(new, list) else new
        back = odoo.kw('project.project', 'read', [new_id], ['name', 'allow_milestones', 'allow_task_dependencies'])
        ok = bool(back) and back[0]['name'] == args.name
        audit(config, odoo, 'project_create', 'project.project', [new_id], {'template': args.template,
              'name': args.name}, args.owner_approved, ok)
        if not ok:
            raise OdooError('read-back differs on project %s: name' % new_id)
        return {'project': new_id}
    values = {'name': args.name, 'allow_milestones': True, 'allow_task_dependencies': True}
    return {'project': write(config, odoo, 'project_create', 'project.project', values, approval=args.owner_approved)}


# --- command line -------------------------------------------------------------------------------------------------

def add_task_args(parser):
    parser.add_argument('--name')
    parser.add_argument('--project', type=int)
    parser.add_argument('--stage', type=int)
    parser.add_argument('--deadline', help='YYYY-MM-DD')
    parser.add_argument('--milestone', type=int)
    parser.add_argument('--parent', type=int)
    parser.add_argument('--priority', choices=['0', '1'])
    parser.add_argument('--description')
    parser.add_argument('--assignee', type=int, action='append', help='res.users id; repeat for several')
    parser.add_argument('--tag', type=int, action='append')
    parser.add_argument('--depends-on', type=int, action='append', help='blocked by this task id')


def parser():
    top = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    top.add_argument('--config', help='JSON configuration (default .agents/odoo-project.json or $ODOO_PROJECT_CONFIG)')
    top.add_argument('--env', help='environment name from the configuration')
    top.add_argument('--owner-approved', help="the owner's words, quoted, for actions the policy reserves to the owner")
    sub = top.add_subparsers(dest='command', required=True)
    sub.add_parser('whoami')
    sub.add_parser('projects').add_argument('--all', action='store_true')
    for name in ('project', 'health'):
        sub.add_parser(name).add_argument('--project', type=int, required=True)
    listing = sub.add_parser('tasks')
    for flag in ('--project', '--assignee', '--stage'):
        listing.add_argument(flag, type=int)
    listing.add_argument('--open', action='store_true')
    listing.add_argument('--search')
    listing.add_argument('--limit', type=int, default=200)
    one = sub.add_parser('task')
    one.add_argument('--task', type=int, required=True)
    one.add_argument('--messages', type=int, default=10)
    made = sub.add_parser('create-task')
    add_task_args(made)
    made.add_argument('--asked-at', type=moment, help="when the request came, e.g. the time of the person's message")
    made.add_argument('--work-started', type=moment, help='only when the work began before this task was made')
    change = sub.add_parser('update-task')
    change.add_argument('--task', type=int, required=True)
    change.add_argument('--state', choices=['01_in_progress', '02_changes_requested', '03_approved', '1_done',
                                            '1_canceled', '04_waiting_normal'])
    add_task_args(change)
    talk = sub.add_parser('comment')
    talk.add_argument('--task', type=int, required=True)
    talk.add_argument('--body', required=True)
    hours = sub.add_parser('log-time')
    hours.add_argument('--task', type=int, required=True)
    hours.add_argument('--hours', type=float, required=True)
    hours.add_argument('--body', required=True)
    hours.add_argument('--date')
    hours.add_argument('--employee', type=int)
    mark = sub.add_parser('milestone')
    mark.add_argument('--milestone', type=int, help='update this milestone instead of creating one')
    mark.add_argument('--project', type=int)
    mark.add_argument('--name')
    mark.add_argument('--deadline')
    update = sub.add_parser('status')
    update.add_argument('--project', type=int, required=True)
    update.add_argument('--name', required=True)
    update.add_argument('--status', choices=STATUSES, required=True)
    update.add_argument('--progress', type=int, default=0)
    update.add_argument('--body')
    settings = sub.add_parser('project-settings')
    settings.add_argument('--project', type=int, required=True)
    settings.add_argument('--milestones', choices=['on', 'off'])
    settings.add_argument('--dependencies', choices=['on', 'off'])
    settings.add_argument('--description', help='project description (charter or link to it)')
    settings.add_argument('--name', help='rename the project')
    shelf = sub.add_parser('archive')
    shelf.add_argument('--task', type=int)
    shelf.add_argument('--project', type=int)
    team = sub.add_parser('members')
    team.add_argument('--project', type=int, required=True)
    team.add_argument('--add', type=int, action='append', help='res.users id to add as follower')
    team.add_argument('--remove', type=int, action='append', help='res.users id to remove')
    new = sub.add_parser('create-project')
    new.add_argument('--name', required=True)
    new.add_argument('--template', type=int, help='copy this project (stages, tasks, settings)')
    return top


READS = {'projects': projects, 'project': project, 'tasks': tasks, 'task': task}
WITH_CONFIG = {'health': health, 'create-task': create_task, 'update-task': update_task, 'comment': comment,
               'log-time': log_time, 'milestone': milestone, 'status': status, 'project-settings': project_settings,
               'archive': archive, 'members': members, 'create-project': create_project}


def run(argv=None):
    args = parser().parse_args(argv)
    config = load_config(args.config)
    odoo = connect(config, args.env)
    if args.command == 'whoami':
        return {'env': odoo.env_name, 'url': odoo.url, 'uid': odoo.uid, 'login': odoo.login}
    if args.command == 'projects':
        rows = projects(odoo, args)
        for row in rows:
            row['template'] = row['id'] in config.get('template_projects', [])
        return rows
    if args.command in READS:
        return READS[args.command](odoo, args)
    return WITH_CONFIG[args.command](odoo, args, config)


def main(argv=None):
    """JSON on stdout (``comment``: one COMMENT_SAVED line), or {"error": ...} on stderr with exit code 2; a comment
    that is not found after posting exits 1. Whatever the console's encoding."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    try:
        result = run(argv)
    except SystemExit:
        raise
    except NotSaved as error:
        print(error, file=sys.stderr)
        return 1
    except Exception as error:  # every failure is machine-readable; OdooError messages are already plain
        text = str(error) if isinstance(error, OdooError) else '%s: %s' % (type(error).__name__, error)
        print(json.dumps({'error': text}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
