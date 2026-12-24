"""Opens the app in a browser and checks what people depend on. Run: python3 tests/web.py
With "webkit" at the end, it checks the essential in the engine of Safari, the only one on iPhones"""
import base64, functools, http.server, json, os, re, sys, tempfile, threading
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

PHRASES = 35
# An iPhone with the app installed. As in Safari, the voice starts only inside a tap and refuses in silence
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1'
INSTALLED = """(()=>{const set=(o,k,value)=>Object.defineProperty(o,k,{value,configurable:true});let tap=false,open=false;window.heard=[];window.shared=[];
addEventListener('click',()=>{tap=true;setTimeout(()=>{tap=false})},true);set(navigator,'standalone',true);set(navigator,'canShare',()=>true);set(navigator,'share',async d=>{shared.push(d.files[0].name)});
const voice=(name,voiceURI)=>({name,voiceURI,lang:'en-US'});
set(window,'SpeechSynthesisUtterance',class{constructor(text){this.text=text}});
set(window,'speechSynthesis',{speaking:false,pending:false,cancel(){},getVoices:()=>[voice('Albert','com.apple.speech.synthesis.voice.Albert'),voice('Eddy (English (US))','com.apple.eloquence.en-US.Eddy'),voice('Samantha','com.apple.voice.compact.en-US.Samantha')],speak(u){if(tap)open=true;if(open&&u.text.trim())heard.push(u.text)}})})()"""

for f in ('theme.js', 'i18n.js', 'native.js', 'app.js', 'sw.js'):
    ok('older iPhones can read ' + f, not re.search(r'\(\?<[=!]', open(os.path.join(ROOT, f), encoding='utf8').read()))

if sys.argv[1:] == ['webkit']:
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        # With a folder of its own, because the private mode of Safari does not keep recordings
        browser = p.webkit.launch_persistent_context(tmp, **{k: v for k, v in p.devices['iPhone 13'].items() if k != 'default_browser_type'}, locale='pt-BR'); g = browser.new_page(); g.on('pageerror', lambda e: errors.append(str(e))); g.goto(URL); g.wait_for_timeout(1500)
        ok('opens', g.locator('.phrase').count() == PHRASES and g.evaluate('lang') == 'pt'); wide = "[innerWidth,document.documentElement.scrollWidth,...[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+.5||e.scrollWidth>e.clientWidth+1&&e.clientWidth).map(e=>e.tagName+'#'+e.id+'.'+e.className+' '+Math.round(e.getBoundingClientRect().right)+' '+e.scrollWidth+'/'+e.clientWidth+' '+e.textContent.slice(0,30))]"
        for w, h in [(320, 568), (375, 667), (390, 664), (430, 932), (820, 1180)]: g.set_viewport_size({'width': w, 'height': h}); g.wait_for_timeout(200); ok(f'fits {w}x{h}', g.evaluate('document.documentElement.scrollWidth<=innerWidth'), g.evaluate(wide))
        g.set_viewport_size({'width': 390, 'height': 664})
        g.fill('#text', 'Bom dia'); g.tap('#speak'); g.wait_for_timeout(300); ok('keeps history', g.evaluate('recent[0]') == 'Bom dia')
        for tab in ('history', 'settings', 'phrases'): g.tap(f'nav [data-tab={tab}]'); ok('tab ' + tab, g.is_visible('#tab-' + tab))
        g.tap('#show'); ok('shows in full screen', g.is_visible('#stage')); g.tap('#closeBig')
        g.tap('#edit'); g.fill('#newPhrase', 'Minha frase'); g.tap('#add'); g.evaluate("putRecording('x','Som',new Blob(['1'],{type:'audio/wav'}))"); g.reload(); g.wait_for_timeout(1500)
        ok('phrases and recordings stay after closing', g.evaluate("phrases.some(p=>p.text==='Minha frase')&&recordings.get('x')==='Som'")); ok('no errors', not errors, errors); browser.close()
    print('failed:', bad); sys.exit(bool(bad))

with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    browser = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    def new(locale='en-US', w=360, h=780, script='', **more):
        c = browser.new_context(locale=locale, viewport={'width': w, 'height': h}, service_workers='block', **more); c.route('https://api.elevenlabs.io/**', elevenlabs); c.add_init_script(script)
        g = c.new_page(); g.on('pageerror', lambda e: errors.append(str(e))); g.on('request', lambda r: contacted.add(r.url.split('/')[2]) if r.url.startswith('http') else None)
        g.goto(URL); g.wait_for_timeout(300); return g
    def restore(g, data):
        f = os.path.join(tmp, 'copy.json'); json.dump({'app': 'speakstill', **data}, open(f, 'w')); g.set_input_files('#copyFile', f); g.wait_for_timeout(700)

    for l, code in [('en-US', 'en'), ('pt-BR', 'pt'), ('es-MX', 'es'), ('zh-CN', 'zh')]:
        g = new(l); missing = g.evaluate("[...document.querySelectorAll('[data-t]')].filter(e=>!e.textContent.trim()).map(e=>e.dataset.t).concat(Object.keys(I18N.en).filter(k=>!(k in I18N[lang])))")
        ok('language ' + code, g.evaluate('lang') == code and g.locator('.phrase').count() == PHRASES and not missing, missing)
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

    # Ready-made phrases that come in a new version
    old = "if(!localStorage.ss_tags){localStorage.ss_tags=0;localStorage.ss_phrases=JSON.stringify([%s].map((k,i)=>({id:'p'+i,text:{%s}[k],tag:k==='love'?'talk':['help','pain','breath'].includes(k)?'urgent':['yes','no','wait','thanks','please'].includes(k)?'answers':'needs',k})))}"
    first = new().evaluate("FIRST_STARTERS.map(k=>[k,I18N.en.phraseSet[k]])"); keys, texts = ','.join(json.dumps(k) for k, _ in first), ','.join(f'{json.dumps(k)}:{json.dumps(t)}' for k, t in first)
    n = new(script=old % (keys, texts)); ok('new phrases arrive by themselves for who never edited', n.evaluate('phrases.length') == PHRASES and n.is_visible('#undo')); n.click('#undo'); ok('and can be undone', n.evaluate('phrases.length') == len(first))
    n.reload(); n.wait_for_timeout(300); ok('and do not come back', n.evaluate('phrases.length') == len(first) and not n.is_visible('#offer'))
    n = new(script=old % (keys, texts.replace('"Yes"', '"Yep"'))); ok('who edited is asked first', n.evaluate('phrases.length') == len(first) and n.is_visible('#offer')); n.click('#offerYes'); ok('and adds them with a tap', n.evaluate("phrases.length") == PHRASES and not n.is_visible('#offer') and n.evaluate("phrases[%d].text" % [k for k, _ in first].index('yes')) == 'Yep')

    # iPhone
    n = new(script=INSTALLED, user_agent=IPHONE); ok('iPhone: starts with a normal voice', n.evaluate("$('deviceVoice').selectedOptions[0].text") == 'Samantha')
    n.evaluate("save('source','eleven');save('apiKey','sk_test');save('extVoice','v')"); n.reload(); n.wait_for_timeout(300); n.context.route('https://api.elevenlabs.io/**', lambda r: r.abort())
    n.fill('#text', 'I am here'); n.click('#speak'); n.wait_for_timeout(600); ok('iPhone: speaks when ElevenLabs fails', n.evaluate("heard.join()") == 'I am here', n.evaluate('heard'))
    n.evaluate("openTab('settings')"); n.click('#exportCopy'); n.wait_for_timeout(500); ok('iPhone: the copy waits for a tap', n.is_visible('#keepCopy') and not n.evaluate('shared.length')); n.click('#keepCopy'); n.wait_for_timeout(200)
    ok('iPhone: the copy goes through the share sheet', n.evaluate("shared.length===1&&/^speakstill-.*json$/.test(shared[0])") and not n.is_visible('#keepCopy'))
    n.evaluate("putRecording('r','Hi',new Blob(['1'],{type:'audio/wav'})).then(()=>{phrases.push({id:'r',text:'Hi',tag:''});return readRecordings()}).then(()=>openSend('Hi'))"); n.wait_for_timeout(300); ok('iPhone: audio is only shared', n.is_visible('#share') and not n.is_visible('#download'))
    n = new(); n.evaluate("window.a='One, two; three. '.repeat(40)+'x'.repeat(400)+'，好'.repeat(100);0"); ok('long texts lose nothing', n.evaluate("pieces(a).join('')===a&&pieces(a).every(x=>x.length<=180)"))

    c = browser.new_context(); o = c.new_page(); o.goto(URL); o.evaluate('navigator.serviceWorker.ready.then(()=>1)'); o.wait_for_timeout(700); server.shutdown(); server.server_close(); o.reload(); ok('works offline', o.locator('.phrase').count() == PHRASES)
    ok('talks only to itself and ElevenLabs', all(h.startswith('localhost') or h == 'api.elevenlabs.io' for h in contacted), contacted); ok('no errors', not errors, errors); browser.close()
print('failed:', bad); sys.exit(bool(bad))
