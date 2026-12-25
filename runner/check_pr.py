#!/usr/bin/env python3
"""check_pr: the project's check on a pull request, inside the pinned workflow certified-verify.yml.

Finds the pull request, downloads its runs, verifies them, sets the commit status "certified", posts the
report and writes the session page. Everything from the pull request is data: nothing is checked out or run.
Environment: EVENT, REPO, HEAD, RUNS, BASE, GITHUB_* and GH_TOKEN; the project is in ./project.
"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import session, verify  # noqa: E402

HERE = os.environ.get('GITHUB_REPOSITORY', '')
PAGE = f'{os.environ.get("GITHUB_SERVER_URL")}/{HERE}/actions/runs/{os.environ.get("GITHUB_RUN_ID")}'


def gh(*a, ok=False):
    p = subprocess.run(['gh', *a], capture_output=True, text=True)
    if p.returncode and not ok: raise RuntimeError(f'gh {a[0]} {a[1]}: {p.stderr.strip()[:300]}')
    return p.stdout


def find_pr(prs, repo, head):
    """The open pull request with exactly this commit from this repository."""
    for p in prs:
        if p['headRefOid'] == head and f'{(p["headRepositoryOwner"] or {}).get("login")}/{(p["headRepository"] or {}).get("name")}'.lower() == repo.lower(): return p


def run_ids(text):
    m = re.search(r'(?m)^Certified-Runs:[ \t]*([0-9][0-9, ]*)\r?$', text or '')
    return re.findall('[0-9]+', m.group(1))[:50] if m else []


def main():
    repo, head, base = os.environ['REPO'], os.environ['HEAD'], os.environ['BASE']
    pr = None
    if os.environ['EVENT'] == 'workflow_run':
        pr = find_pr(json.loads(gh('pr', 'list', '-R', HERE, '--state', 'open', '--base', base, '--limit', '1000',
                                   '--json', 'number,headRefOid,headRepository,headRepositoryOwner,body')), repo, head)
        if not pr: return print(f'no open pull request to {base} has this commit') or 0
        ids = run_ids(pr['body'])
    else: ids = re.findall('[0-9]+', os.environ.get('RUNS') or '')
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo) or not re.fullmatch(r'[\w./][\w./-]*', head): raise SystemExit('bad input')
    subprocess.run(['git', '-C', 'project', 'fetch', '--quiet', '--no-tags', f'https://github.com/{repo}', head], check=True)
    commit = verify.git('project', 'rev-parse', 'FETCH_HEAD').stdout.decode().strip()

    def status(state, text):
        if pr: gh('api', f'repos/{HERE}/statuses/{commit}', '-f', 'context=certified', '-f', f'state={state}', '-f', f'description={text[:138]}', '-f', f'target_url={PAGE}', '--silent')
    status('pending', 'Checking the runs')
    try:
        dirs, missing = [], []
        for i in ids:
            gh('run', 'download', i, '-R', repo, '-n', 'certified-run', '-D', f'runs/{i}', ok=True)
            (dirs if os.path.isfile(f'runs/{i}/statement.json') else missing).append(f'runs/{i}' if os.path.isfile(f'runs/{i}/statement.json') else i)
        rep = verify.verify('project', f'origin/{base}', commit, json.loads(verify.read('project/.github/certified-agent.json')), repo, dirs)
        if missing: rep['errors'].insert(0, f'the files of these runs are not available (they expire): {", ".join(missing)}'); rep['certified'] = False
        report = verify.markdown(rep); print(report)
        first, rest = report.split('\n', 1)
        comment = f'{first} · [read the session]({PAGE})\n{rest}'
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'w') as f:
            f.write(report[:100_000] if len(report) <= 100_000 else first + '\n\n')
            if rep['loaded']: f.write('\n' + session.render(rep['loaded'], session.LIMIT - 100_000))
        if pr:
            with open('report.md', 'w') as f: f.write(comment if len(comment) < 60_000 else comment.split('\n')[0] + '\n')
            gh('pr', 'comment', str(pr['number']), '-R', HERE, '--edit-last', '--create-if-none', '--body-file', 'report.md')
        status('success' if rep['certified'] else 'failure', first.replace('*', ''))
        return 0 if rep['certified'] else 1
    except BaseException:
        status('error', 'The check itself failed'); raise


if __name__ == '__main__': sys.exit(main())
