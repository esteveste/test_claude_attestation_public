"""What a maintainer installs, how a pull request is found, and the session page."""
import json, os, re, subprocess, sys, tempfile, unittest
from util import ROOT, make_repo
import check_pr, session

A, B, C = 'a' * 40, 'b' * 40, 'c' * 40


def certify(repo, *a): return subprocess.run([sys.executable, ROOT + '/certify', *a], cwd=repo, capture_output=True, text=True)


class Init(unittest.TestCase):
    def test_install_and_update(self):
        r = make_repo({'x': '1'}); p = certify(r, 'init', '--tools', f'o/t@{A}'); self.assertEqual(p.returncode, 0, p.stderr)
        cfg = lambda: json.load(open(r + '/.github/certified-agent.json')); c = cfg()
        self.assertEqual(c['signer_digests'], [A]); self.assertEqual(c['signer_workflow'], 'o/t/.github/workflows/certified-agent.yml')
        for n, w in (('certify', 'certified-agent'), ('verify', 'certified-verify')):
            t = open(f'{r}/.github/workflows/{n}.yml').read(); self.assertIn(f'uses: o/t/.github/workflows/{w}.yml@{A}\n', t); self.assertNotIn('TOOLS_', t)
        c['environments'] = {'default': {'test': 'make test'}}; c['models'] = ['claude-opus-']; json.dump(c, open(r + '/.github/certified-agent.json', 'w'))
        certify(r, 'init', '--tools', f'o/t@{B}'); certify(r, 'init', '--tools', f'o/t@{B}'); self.assertEqual(cfg()['signer_digests'], [B, A])
        certify(r, 'init', '--tools', f'o/t@{C}'); c = cfg()
        self.assertEqual((c['signer_digests'], c['environments'], c['models']), ([C, B], {'default': {'test': 'make test'}}, ['claude-opus-']))
    def test_keeps_a_file_that_is_not_ours(self):
        r = make_repo({'.github/workflows/verify.yml': 'name: mine\n'}); p = certify(r, 'init', '--tools', f'o/t@{A}')
        self.assertNotEqual(p.returncode, 0); self.assertEqual(open(r + '/.github/workflows/verify.yml').read(), 'name: mine\n')


class Check(unittest.TestCase):
    def test_uncommitted_files_are_used_and_nothing_changes(self):
        r = make_repo({'a': '1'}); git = lambda *a: subprocess.run(['git', '-C', r, *a], capture_output=True, text=True).stdout
        os.makedirs(r + '/.github'); f = r + '/.github/certified-agent.json'
        before = git('rev-parse', 'HEAD')
        for test, code in (('test -f new && echo FOUND', 0), ('exit 3', 1)):
            with open(f, 'w') as h: json.dump({'environments': {'default': {'test': test}}}, h)
            open(r + '/new', 'w').close(); status = git('status', '--porcelain')
            p = certify(r, 'check'); self.assertEqual(p.returncode, code, p.stdout + p.stderr)
            self.assertEqual('FOUND' in p.stdout.replace('echo FOUND', ''), code == 0); self.assertEqual((git('status', '--porcelain'), git('rev-parse', 'HEAD')), (status, before))


class FindPR(unittest.TestCase):
    def test_exact_commit_and_repository(self):
        pr = lambda n, sha, owner: {'number': n, 'headRefOid': sha, 'headRepository': {'name': 'p'}, 'headRepositoryOwner': {'login': owner}, 'body': ''}
        prs = [pr(1, A, 'other'), pr(2, B, 'me'), {**pr(4, A, 'x'), 'headRepository': None, 'headRepositoryOwner': None}, pr(3, A, 'Me')]
        self.assertEqual(check_pr.find_pr(prs, 'me/p', A)['number'], 3); self.assertIsNone(check_pr.find_pr(prs, 'me/p', C))
    def test_run_ids(self):
        self.assertEqual(check_pr.run_ids('hi\r\nCertified-Runs: 12, 34\r\n'), ['12', '34'])
        for bad in (None, '', 'Certified-Runs: $(x)', 'x Certified-Runs: 1', 'Certified-Runs: 1; rm'): self.assertEqual(check_pr.run_ids(bad), [])


def outside_fences(md):
    """The lines GitHub would interpret, following the CommonMark rule for closing a fence."""
    out, fence = [], None
    for x in md.split('\n'):
        m = re.match(r'(`{3,})(.*)$', x)
        if fence is None and m: fence = len(m.group(1))
        elif fence is not None and m and len(m.group(1)) >= fence and not m.group(2).strip(): fence = None
        elif fence is None: out.append(x)
    return out, fence


EVIL = '```\n</details><h1>EVIL</h1>\n````text\n![EVIL](https://evil.example/x)\n@EVIL \u202eEVIL\n`````\n'


class Page(unittest.TestCase):
    def runs(self, n=1):
        use = [{'type': 'tool_use', 'id': f't{i}', 'name': k, 'input': v} for i, (k, v) in enumerate((('Bash', {'command': EVIL}), ('Write', {'file_path': EVIL, 'content': EVIL}),
               ('Edit', {'file_path': EVIL, 'old_string': EVIL, 'new_string': EVIL}), ('Read', {'file_path': EVIL}), (EVIL, {EVIL: EVIL}), ('Bash', {'command': 7}), ('Edit', {})))]
        first = {'system': [{'type': 'text', 'text': EVIL}], 'tools': [{'name': EVIL}], 'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': EVIL}]}]}
        second = {'messages': [{'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': u['id'], 'is_error': True, 'content': [{'type': 'text', 'text': EVIL * n}, {'type': 'image'}]} for u in use]}]}
        return [{'statement': {'prompt': EVIL}, 'exchanges': [{'request': first, 'complete': True, 'response': [{'type': 'thinking', 'thinking': EVIL}, {'type': 'text', 'text': EVIL}, *use]},
                                                             {'request': second, 'complete': False, 'response': []}]}]
    def test_hostile_content_stays_text(self):
        md = session.render(self.runs()); out, fence = outside_fences(md)
        self.assertIsNone(fence); self.assertIn('EVIL', md); self.assertNotIn('EVIL', '\n'.join(out)); self.assertNotIn('\u202e', md)
        self.assertEqual(sum(x.startswith('<details>') for x in out), out.count('</details>'))
    def test_long_sessions_fit(self):
        for limit in (400_000, 60_000, 9_000):
            md = session.render(self.runs(3000) * 20, limit); out, fence = outside_fences(md)
            self.assertLessEqual(len(md.encode()), limit); self.assertIsNone(fence); self.assertNotIn('EVIL', '\n'.join(out))
            self.assertEqual(sum(x.startswith('<details>') for x in out), out.count('</details>'))


if __name__ == '__main__': unittest.main()
