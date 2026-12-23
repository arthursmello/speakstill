"""Opens the app in a browser and checks what people depend on. Run: python3 tests/web.py"""
import base64, functools, http.server, json, os, sys, tempfile, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bad, errors, spent, contacted = [], [], [], set()
AUDIO = 'data:audio/wav;base64,' + base64.b64encode(b'RIFF').decode()
HEADERS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*'}

def ok(name, passed, note=''):
    print('ok  ' if passed else 'FAIL', name, note)
    if not passed: bad.append(name)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f'http://localhost:{server.server_port}/'

def elevenlabs(route):
    r = route.request
    if r.method == 'OPTIONS': return route.fulfill(status=200, headers=HEADERS)
    if '/voices' in r.url: return route.fulfill(headers=HEADERS, json={'voices': [{'voice_id': 'v', 'name': 'Voice', 'category': 'cloned'}], 'has_more': False})
    spent.append(r.post_data); route.fulfill(headers=HEADERS, content_type='audio/mpeg', body=b'audio')

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    def new(locale='en-US', w=360, h=780):
        c = browser.new_context(locale=locale, viewport={'width': w, 'height': h}, service_workers='block'); c.route('https://api.elevenlabs.io/**', elevenlabs)
        g = c.new_page(); g.on('pageerror', lambda e: errors.append(str(e))); g.on('request', lambda r: contacted.add(r.url.split('/')[2]) if r.url.startswith('http') else None)
        g.goto(URL); g.wait_for_timeout(300); return g
    def restore(g, data):
        f = os.path.join(tmp, 'copy.json'); json.dump({'app': 'speakstill', **data}, open(f, 'w')); g.set_input_files('#copyFile', f); g.wait_for_timeout(700)

    for l, code in [('en-US', 'en'), ('pt-BR', 'pt'), ('es-MX', 'es'), ('zh-CN', 'zh')]:
        g = new(l); missing = g.evaluate("[...document.querySelectorAll('[data-t]')].filter(e=>!e.textContent.trim()).map(e=>e.dataset.t).concat(Object.keys(I18N.en).filter(k=>!(k in I18N[lang])))")
        ok('language ' + code, g.evaluate('lang') == code and g.locator('.phrase').count() == 15 and not missing, missing)
    for w, h in [(320, 640), (360, 780), (800, 360), (820, 1180), (1440, 800)]:
        g = new(w=w, h=h); ok(f'fits {w}x{h}', g.evaluate("document.documentElement.scrollWidth<=innerWidth&&['speak','stop','call'].every(i=>{const r=document.getElementById(i).getBoundingClientRect();return r.height>=44&&r.right<=innerWidth})"))

    g = new(); g.evaluate("window.said=[];speechSynthesis.speak=u=>said.push(u.text);0"); g.fill('#text', 'Good morning'); g.click('#speak'); ok('speaks', g.evaluate("said.join('')") == 'Good morning'); ok('keeps history', g.evaluate('recent[0]') == 'Good morning')
    g.click('#call'); g.click('#call'); g.wait_for_timeout(300); ok('call rings and survives a double tap', g.evaluate('!!ringing&&!siren.paused')); g.wait_for_timeout(900); g.click('#call'); ok('call stops', g.evaluate('!ringing&&siren.paused'))
    g.evaluate("addPhrase('My own phrase')"); g.reload(); g.wait_for_timeout(300); ok('phrases stay after closing', g.evaluate("phrases.some(p=>p.text==='My own phrase')"))
    g.evaluate("addPhrase('<img src=x onerror=window.hacked=1>')"); g.wait_for_timeout(200); ok('text never becomes code', not g.evaluate('window.hacked'))

    g.evaluate("openTab('settings')"); ok('external options stay folded', not g.is_visible('#extBox') and g.is_visible('#deviceVoice') and g.is_visible('#testDevice #test'))
    g.select_option('#source', 'eleven'); ok('external options open', g.is_visible('#extBox') and not g.is_visible('#deviceVoice')); g.fill('#apiKey', 'sk_test'); g.click('#connect'); g.wait_for_timeout(400); ok('connects', g.evaluate("load('apiKey')") == 'sk_test'); ok('test button goes with the voice', g.is_visible('#testExt #test'))
    g.click('#prepare'); g.click('#prepare'); g.wait_for_timeout(300); ok('does not spend credits without a yes', not spent)
    with g.expect_download() as d: g.click('#exportCopy')
    full = os.path.join(tmp, 'full.json'); d.value.save_as(full); g.uncheck('#copyAll')
    with g.expect_download() as d: g.click('#exportCopy')
    ok('copy without private data', 'sk_test' not in open(d.value.path()).read())
    n = new(); n.set_input_files('#copyFile', full); n.wait_for_timeout(700); ok('copy restores phrases and history', n.evaluate("phrases.some(p=>p.text==='My own phrase')&&recent[0]==='Good morning'")); ok('key waits for a yes', n.evaluate("!load('apiKey','')&&!$('useKey').hidden"))
    n = new(); restore(n, {'phrases': [{'id': 'x', 'text': 'Help me'}], 'recordings': [{'id': 'x', 'text': 'Help me', 'audio': AUDIO}]}); ok('a copy does not change audio in silence', n.evaluate("!recordings.size&&!$('replace').hidden"))

    c = browser.new_context(); o = c.new_page(); o.goto(URL); o.evaluate('navigator.serviceWorker.ready.then(()=>1)'); o.wait_for_timeout(700); server.shutdown(); server.server_close(); o.reload(); ok('works offline', o.locator('.phrase').count() == 15)
    ok('talks only to itself and ElevenLabs', all(h.startswith('localhost') or h == 'api.elevenlabs.io' for h in contacted), contacted); ok('no errors', not errors, errors); browser.close()
print('failed:', bad); sys.exit(bool(bad))
