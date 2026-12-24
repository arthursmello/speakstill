"""Opens the app on an emulator and checks what only the Android app does."""
import json, subprocess, sys, time, urllib.request, websocket
OUT, PKG = sys.argv[1], 'io.github.arthursmello.speakstill.test'
log = open(OUT + '/test.txt', 'w'); bad = []; info = []
def sh(c): return subprocess.run(['adb', 'shell', c], capture_output=True, text=True).stdout
def say(*a): print(*a, flush=True); print(*a, file=log, flush=True)
def ok(name, v, note=''):
    say('ok  ' if v else 'FAIL', name, note)
    if not v: bad.append(name); info.append(name + ': ' + str(note).replace('\n', ' ')[:300])
def shot(n): open(f'{OUT}/{n}.png', 'wb').write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True).stdout)
def connect():
    for _ in range(40):
        try:
            pid = sh('pidof ' + PKG).strip(); subprocess.run(['adb', 'forward', 'tcp:9222', 'localabstract:webview_devtools_remote_' + pid], capture_output=True)
            u = [x for x in json.load(urllib.request.urlopen('http://localhost:9222/json', timeout=5)) if 'index.html' in x['url']][0]
            return websocket.create_connection(u['webSocketDebuggerUrl'], suppress_origin=True, timeout=60)
        except Exception as e: err = e; time.sleep(1.5)
    raise err
n = 0
def js(code):
    global n; n += 1
    ws.send(json.dumps({'id': n, 'method': 'Runtime.evaluate', 'params': {'expression': code, 'awaitPromise': True, 'returnByValue': True, 'userGesture': True}}))
    while True:
        r = json.loads(ws.recv())
        if r.get('id') == n:
            r = r['result']; return 'EXCEPTION ' + str(r['exceptionDetails'].get('exception', {}).get('description')) if 'exceptionDetails' in r else r['result'].get('value')
start = lambda: sh(f'am start -W -n {PKG}/io.github.arthursmello.speakstill.MainActivity')
def front():
    """In the background Android limits the app, and the results would not mean anything"""
    for _ in range(15):
        if PKG in sh('dumpsys activity activities | grep topResumedActivity'): return
        start(); time.sleep(2)
    raise Exception('the app is not in front')
alarm = lambda: 'usage=USAGE_ALARM' in sh("dumpsys audio | grep 'state:started'")
try:
    subprocess.run(['adb', 'install', '-r', OUT + '/speakstill-test.apk'], check=True); sh(f'pm grant {PKG} android.permission.POST_NOTIFICATIONS'); subprocess.run(['adb', 'logcat', '-c']); start(); ws = connect(); time.sleep(4)
    front(); shot('2-home')
    ok('app loaded', js("!!window.nativeApp && document.querySelectorAll('.phrase').length") == 35); ok('webview', True, js('navigator.userAgent'))
    for _ in range(20):
        v = js('speechSynthesis.getVoices().length')
        if v: break
        time.sleep(1)
    ok('phone voices', v, v); say(js("JSON.stringify(deviceVoices().slice(0,3))"))
    js("speakNow('Good morning')"); ok('speaking', js('now.phase') == 'speaking'); time.sleep(6); ok('ends', js('now.phase') == '', js("now.phase+'|'+document.getElementById('notice').textContent"))
    js("$('text').value='Good morning everyone';$('send').click()"); time.sleep(5)
    ok('phone voice file', js("sendFile && sendFile.size > 20000 && sendFile.type==='audio/wav'"), js("(sendFile?.size)+' '+$('sendStatus').textContent"))
    js("$('download').click()"); time.sleep(2); ok('saved', 'good-morning-everyone.wav' in sh('ls -l /sdcard/Download'), sh('ls -l /sdcard/Download') + js("$('sendStatus').textContent"))
    js("$('sendDialog').open||openSend('Good morning everyone')"); time.sleep(3); js("$('share').click()")
    for _ in range(25):
        time.sleep(1); top = sh('dumpsys activity activities | grep -i resumed')
        if 'hooser' in top or 'esolver' in top: break
    time.sleep(2); ok('share screen', 'hooser' in top or 'esolver' in top, top + str(js("$('sendStatus').textContent"))); shot('3-share')
    sh('input keyevent BACK'); time.sleep(3); front(); js("document.querySelector('dialog[open]')?.close()")
    for i in range(5):
        js("$('copyStatus').textContent='';$('exportCopy').click()")
        for _ in range(12):
            time.sleep(1); m = js("$('copyStatus').textContent")
            if m: break
        ok(f'backup {i + 1}', m.startswith('Copy sent') and sh('ls /sdcard/Download').count('.json') == i + 1, m)
        if bad: say(subprocess.run('adb logcat -d | grep -iE "SpeakStill|MediaProvider|chromium.*backup" | tail -40', shell=True, capture_output=True, text=True).stdout); break
    sh('cmd media_session volume --stream 4 --set 1'); sh('cmd audio set-ringer-mode SILENT')
    before = sh('cmd media_session volume --stream 4 --get'); js("$('call').click()"); time.sleep(3); ok('alarm rings', alarm() and js('SpeakStillAndroid.ringing()')); vol = sh('cmd media_session volume --stream 4 --get'); ok('alarm volume', 'is 7' in vol, vol.strip()[-60:]); shot('4-call')
    sh('input keyevent SLEEP'); time.sleep(8); ok('rings with screen off', alarm()); sh('input keyevent WAKEUP'); sh('wm dismiss-keyguard'); time.sleep(1)
    sh('input keyevent HOME'); time.sleep(3); ok('rings in background', alarm()); sh('cmd statusbar expand-notifications'); time.sleep(2); shot('5-notification'); sh('cmd statusbar collapse')
    front(); time.sleep(1); js("$('call').click()"); time.sleep(2); ok('alarm stops', not alarm() and not js('SpeakStillAndroid.ringing()')); vol = sh('cmd media_session volume --stream 4 --get'); ok('volume comes back', vol.strip()[-30:] == before.strip()[-30:], vol.strip()[-60:])
    js("$('call').click()"); time.sleep(2); sh(f'am startservice -n {PKG}/io.github.arthursmello.speakstill.AlarmService -a stop'); subprocess.run(['adb', 'root'], capture_output=True); time.sleep(4); sh(f'am startservice -n {PKG}/io.github.arthursmello.speakstill.AlarmService -a stop'); time.sleep(2)
    ws = connect(); ok('stop from notification', js('ringing === null') and not alarm(), js("$('call').textContent"))
    js("openTab('settings')"); time.sleep(1); shot('6-settings'); sh('input keyevent BACK'); time.sleep(1); ok('back button', js("!$('tab-phrases').hidden"))
    js("addPhrase('My own phrase')"); time.sleep(3); sh('am force-stop ' + PKG); start(); ws = connect(); time.sleep(2); ok('phrases kept', js("phrases.some(p=>p.text==='My own phrase')"))
    sh('rm -f /sdcard/Download/same*')
    r = js("Promise.all(['a','b'].map(x=>nativeApp.save(new File([x.repeat(2000000)],'same.json',{type:'application/json'})))).then(()=>'saved',e=>String(e))"); time.sleep(1)
    got = sorted(sh('for f in /sdcard/Download/same*; do echo $(head -c 1 "$f") $(tail -c 1 "$f") $(stat -c %s "$f"); done').split('\n')); ok('two files at once stay whole', [x for x in got if x] == ['a a 2000000', 'b b 2000000'], str(r) + str(got))
    ok('no copy left inside the app', not sh(f'find /data/data/{PKG}/cache/share -name "*.json"').strip(), sh(f'ls -R /data/data/{PKG}/cache/share'))
    js("SpeakStillAndroid.speakToFile('../../files/bad','hi','en-US','',1)"); time.sleep(3); ok('file stays in its folder', not sh(f'ls /data/data/{PKG}/files | grep bad').strip())
    js("$('call').click()"); time.sleep(2); ok('rings again', alarm()); media = sh('pidof mediaserver').strip(); sh('kill -9 ' + media); time.sleep(6); seen = sh('logcat -d -s SpeakStill | grep "alarm sound"').strip()
    ok('rings after the sound fails', alarm() and seen and sh('pidof mediaserver').strip() != media, seen)
    js('window.before = 1'); pid = sh('pidof ' + PKG).strip(); ws.send(json.dumps({'id': 999, 'method': 'Page.crash'})); time.sleep(6)
    ok('rings after the page ends', sh('pidof ' + PKG).strip() == pid and alarm() and 'the page ended' in sh('logcat -d -s SpeakStill'), sh('logcat -d -s SpeakStill | grep "page ended"')); ws = connect(); time.sleep(2)
    ok('page comes back ringing', js("!window.before && !!ringing && document.querySelectorAll('.phrase').length > 34")); js("$('call').click()"); time.sleep(2); ok('stops after that', not alarm())
    r = js("fetch('https://api.elevenlabs.io/v1/voices',{headers:{'xi-api-key':'none'}}).then(r=>r.status,e=>String(e))"); ok('ElevenLabs reachable', r in (400, 401), r)
    js("$('theme').value='dark';$('theme').onchange()"); time.sleep(1); sh('input tap 400 200'); time.sleep(3); shot('7-dark-keyboard')
except Exception as e: ok('test run', False, repr(e)); shot('error')
open(OUT + '/logcat.txt', 'w').write(subprocess.run('adb logcat -d | grep -iE "speakstill|chromium|AndroidRuntime|TextToSpeech" | tail -200', shell=True, capture_output=True, text=True).stdout)
say('failed:', bad)
if bad: print('::error::Failed on the emulator: ' + ', '.join(bad) + '%0A' + '%0A'.join(info) + '%0A' + subprocess.run('adb logcat -d | grep -E "FATAL EXCEPTION|AndroidRuntime: |E SpeakStill|CONSOLE|DeadObject" | grep -A14 -E "FATAL|SpeakStill|DeadObj|CONSOLE" | cut -c32-230 | head -45', shell=True, capture_output=True, text=True).stdout[-3800:].replace('\n', '%0A'))
sys.exit(bool(bad))
