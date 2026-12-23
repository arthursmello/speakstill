"""Compares a change with the version in use and points out what needs special care. Run: python3 tests/rules.py origin/main"""
import re, subprocess, sys
base, bad = sys.argv[1], []
git = lambda *a: subprocess.run(['git', *a], capture_output=True, text=True, check=True).stdout
def old(f):
    try: return git('show', f'{base}:{f}')
    except subprocess.CalledProcessError: return ''
new = lambda f: open(f, encoding='utf8').read()
changed = git('diff', '--name-only', base, 'HEAD').split()
added = [l[1:] for l in git('diff', '-U0', base, 'HEAD', '--', '*.html', '*.js', '*.java', '*.css', ':!tests').splitlines() if l.startswith('+') and not l.startswith('+++')]
if any(re.fullmatch(r'(index\.html|style\.css|(theme|i18n|native|app)\.js|icon-\d+\.png)', f) for f in changed) and re.search('CACHE = .*', old('sw.js'))[0] == re.search('CACHE = .*', new('sw.js'))[0]:
    bad.append('The web app changed. Raise the number in CACHE, in sw.js, or people will stay on the old version')
csp = lambda s: re.findall(r'Content-Security-Policy[^>]*', s)
if csp(old('index.html')) != csp(new('index.html')) or old('vercel.json') != new('vercel.json'): bad.append('The security policy changed')
if any(f.startswith('.github/workflows/') or f.endswith('requirements.txt') or f.startswith('tests/') for f in changed): bad.append('The automatic tests or the publishing changed')
for l in added:
    if re.search(r'innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|<script[^>]+src=.?https?:|<iframe', l): bad.append('Code that can run text or load other sites: ' + l.strip()[:120])
    elif re.search(r'https?://(?!api\.elevenlabs\.io|github\.com/arthursmello/speakstill)[\w.-]+', l): bad.append('New address: ' + l.strip()[:120])
    elif re.search(r'\bsk_[A-Za-z0-9]{20,}', l): bad.append('This looks like a real key')
for b in dict.fromkeys(bad): print('::error::' + b)
print('Nothing needs special care' if not bad else 'Someone who maintains the project must look at these points before accepting'); sys.exit(bool(bad))
