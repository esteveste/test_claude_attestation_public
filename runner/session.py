"""session: a readable page of certified runs, as Markdown for a GitHub job summary.

Everything that comes from the session (prompts, replies, commands, outputs) is untrusted, so it is only
ever shown inside code fences longer than any fence it contains, with invisible characters spelled out.

  session.py RUN_DIR...        prints the page (for a contributor's own run; nothing is verified)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import verify  # noqa: E402

LIMIT = 900_000   # GitHub accepts 1 MiB per summary


def cut(text, n):
    return text if len(text) <= n else f'{text[:n * 2 // 3]}\n[… {len(text) - n} characters left out; they are in the record …]\n{text[-(n // 3):]}'


def flat(content):
    """Tool results and message contents as text."""
    if isinstance(content, str): return content
    return '\n'.join(b.get('text') or flat(b.get('content') or '') or f'[{b.get("type")}]' for b in content or [])


def fold(title, body): return ['<details><summary>' + title + '</summary>', '', body, '', '</details>', '']


def call(b, n):
    """One tool call: a fixed label and its input."""
    i, name = b.get('input') or {}, b.get('name')
    if name == 'Bash' and isinstance(i.get('command'), str): return 'Command', cut(i['command'], n)
    if name == 'Write' and isinstance(i.get('content'), str): return 'Write a file', cut(f'{i.get("file_path")}\n\n{i["content"]}', n)
    if name == 'Edit' and isinstance(i.get('old_string'), str) and isinstance(i.get('new_string'), str):
        diff = [f'- {x}' for x in i['old_string'].split('\n')] + [f'+ {x}' for x in i['new_string'].split('\n')]
        return 'Edit a file', cut(f'{i.get("file_path")}\n\n' + '\n'.join(diff), n)
    if name == 'Read': return 'Read a file', cut(str(i.get('file_path')), n)
    return 'Tool call', cut(f'{name}\n{json.dumps(i, ensure_ascii=False, indent=1)}', n)


def page(runs, n):
    out = ['# Session', '']
    for k, r in enumerate(runs, 1):
        st, results = r['statement'], {}
        for e in r['exchanges']:
            for m in e['request'].get('messages') or []:
                for b in verify.blocks(m.get('content')) if m.get('role') == 'user' else []:
                    if b.get('type') == 'tool_result': results.setdefault(b.get('tool_use_id'), b)
        out += [f'## Run {k}', '', '**Prompt**', '', verify.fence(cut(st['prompt'].strip(), 20_000)), '']
        if r['exchanges']:
            q = r['exchanges'][0]['request']
            given = ['System prompt:', flat(q.get('system') or ''), '', 'Tools: ' + ', '.join(str(t.get('name')) for t in q.get('tools') or []), '']
            given += [x for m in (q.get('messages') or [])[:1] for b in verify.blocks(m.get('content')) if (x := b.get('text')) and x.strip() != st['prompt'].strip()]
            out += fold('What the model was given besides the prompt', verify.fence(cut('\n'.join(given), n * 5)))
        for e in r['exchanges']:
            for b in e['response']:
                t = b.get('type')
                if t == 'text' and b.get('text', '').strip(): out += ['**Model**', '', verify.fence(cut(b['text'].strip(), n * 2)), '']
                elif t == 'thinking' and b.get('thinking', '').strip(): out += fold('Thinking', verify.fence(cut(b['thinking'].strip(), n)))
                elif t == 'tool_use':
                    label, text = call(b, n); out += [f'**{label}**', '', verify.fence(text), '']
                    res = results.get(b.get('id'))
                    if res: out += fold('Result (error)' if res.get('is_error') else 'Result', verify.fence(cut(flat(res.get('content')), n)))
            if not e['complete']: out += ['*This response was cut.*', '']
    return out


def render(runs, limit=LIMIT):
    for n in (6000, 2000, 600, 200):
        text = '\n'.join(page(runs, n)) + '\n'
        if len(text.encode()) <= limit: return text
    out, size, open_part = [], 0, []   # still too long: whole parts only, so no fence is left open
    for part in page(runs, 200):
        size += len(part.encode()) + 1
        if size > limit - 200: break
        out.append(part)
    while out and out[-1] != '': out.pop()
    if out.count('</details>') < sum(x.startswith('<details>') for x in out): out += ['</details>', '']
    return '\n'.join(out) + '\n*The session is longer than this page can hold. The rest is in the record.*\n'


if __name__ == '__main__': print(render([verify.load_run(d) for d in sys.argv[1:]]))
