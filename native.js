/* Only for the Android app. In a browser this file does nothing.
   It offers the phone's voice, alarm and files with the same names that browsers use, so app.js is the same in both. */
'use strict';
(() => {
  const A = window.SpeakStillAndroid; if (!A) return;
  const define = (o, k, value) => Object.defineProperty(o, k, {value, configurable: true, writable: true});
  const uid = () => 'u' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  const spoken = new Map(), files = new Map();
  let voices = [];

  class Utterance { constructor(text) { Object.assign(this, {text, lang: '', rate: 1, voice: null}) } }
  const synth = {
    onvoiceschanged: null,
    get speaking() { return spoken.size > 0 },
    get pending() { return false },
    getVoices: () => voices,
    speak(u) { const id = uid(); spoken.set(id, u); A.speak(id, u.text, u.lang, u.voice?.voiceURI || '', u.rate) },
    cancel() { spoken.clear(); A.stopSpeaking() }
  };
  define(window, 'SpeechSynthesisUtterance', Utterance);
  define(window, 'speechSynthesis', synth);
  const readVoices = () => { voices = JSON.parse(A.voices()); synth.onvoiceschanged?.() };

  async function send(file) {
    if (!A.fileStart(file.name)) return false;
    const STEP = 3 * 131072;
    for (let i = 0; i < file.size; i += STEP) {
      const part = await new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1]); r.onerror = () => bad(r.error); r.readAsDataURL(file.slice(i, i + STEP)) });
      if (!A.fileAdd(part)) return false;
    }
    return true;
  }
  define(navigator, 'canShare', () => true);
  define(navigator, 'share', async ({files: [f]}) => { if (!await send(f) || !A.fileShare(f.type || '*/*')) throw new Error('share') });
  define(navigator, 'vibrate', () => true); /* the alarm vibrates by itself */

  let saving = null;
  const nativeApp = window.nativeApp = {
    onAlarmStopped: null,
    siren: {
      src: 'phone', volume: 1, currentTime: 0, loop: true, paused: false,
      ringing: () => A.ringing(),
      play: async () => A.startAlarm(t('call'), t('stopCall')),
      pause: () => A.stopAlarm()
    },
    speechFile: (text, lang, voice, rate) => new Promise((ok, bad) => { const id = uid(); files.set(id, {ok, bad}); A.speakToFile(id, text, lang, voice, rate) }),
    save: f => new Promise(async (ok, bad) => { saving = {ok, bad}; if (await send(f)) A.fileSave(f.type || 'application/octet-stream'); else bad(new Error('save')) })
  };

  window.onNative = async (event, id) => {
    if (event === 'voices') return readVoices();
    if (event === 'alarmStopped') return nativeApp.onAlarmStopped?.();
    if (event === 'keyboard') return document.documentElement.classList.toggle('keyboard', !!id);
    if (event === 'saved') return saving?.ok();
    if (event === 'saveFailed') return saving?.bad(new Error('save'));
    const f = files.get(id), u = spoken.get(id); files.delete(id); spoken.delete(id);
    if (u) event === 'done' ? u.onend?.() : u.onerror?.({error: 'synthesis-failed'});
    if (f) try { if (event !== 'done') throw 0; f.ok(new Blob([await (await fetch('/out/' + id + '.wav')).arrayBuffer()], {type: 'audio/wav'})) } catch (e) { f.bad(e) }
  };

  const night = matchMedia('(prefers-color-scheme:dark)'), root = document.documentElement;
  const paint = () => A.dark(root.dataset.theme ? root.dataset.theme === 'dark' : night.matches);
  night.addEventListener('change', paint); new MutationObserver(paint).observe(root, {attributes: true, attributeFilter: ['data-theme']}); paint();
  readVoices();
})();
