const $ = s => document.querySelector(s);
if (location.pathname === '/') location.replace('/station');
function questUUID() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}
let state, activeTab = 'scenes', settingsLoaded = false, refreshing = false, selectedMode = null;
const escapeHTML = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path, body) {
  const response = await fetch('/api/'+path, {method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const result = await response.json();
  if (response.status===401) { window.rehearsal?.close();$('#login').hidden=false; $('#app').hidden=true; }
  if (!response.ok) throw Error(result.error || 'Не удалось выполнить действие');
  return result;
}
function toast(text) { $('#toast').textContent=text;$('#toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('#toast').hidden=true,5500); }
function tab(name) {activeTab=name;document.querySelectorAll('.tab-panel').forEach(el=>el.hidden=el.id!==name);document.querySelectorAll('[data-tab]').forEach(el=>el.classList.toggle('active',el.dataset.tab===name));if(name==='connect'&&!settingsLoaded)loadSettings();}
async function refresh() {if(refreshing)return;refreshing=true;try {state=await api('state');$('#login').hidden=true;$('#app').hidden=false;$('#logout').hidden=!!state.local_access;if(selectedMode==='live'&&activeTab!=='connect')render();}catch(e){if(!$('#app').hidden)toast('Связь с сервером прервалась. Прогресс сохранён.');}finally{refreshing=false;}}
async function chooseMode(mode) {window.rehearsal?.close();selectedMode=mode;$('#live-main').hidden=mode!=='live';$('#rehearsal').hidden=mode!=='station';$('#choose-mode').hidden=false;$('#choose-mode').textContent=mode==='live'?'К игре':'Настройки навыка';if(mode==='live'){$('#live-main .hero').hidden=true;$('#live-main .tabs').hidden=true;tab('connect');await refresh();}if(mode==='station')await window.rehearsal.open();}
function render() {
 const g=state.game,c=state.catalog,r=state.readiness;
 const missingSetup = [
   [r.skill, 'приватный навык'],
   [r.public_url, 'адрес обработчика Алисы'],
   [r.launch_scenario ?? r.station, 'сценарий запуска на Станции Мини 3 Про'],
   [r.scenario_access ?? r.station, 'доступ пульта к сценариям Яндекса']
 ].filter(([configured]) => !configured).map(([, label]) => label);
 const setupNeeded = missingSetup.length > 0;
 const chapter=c.chapters.find(x=>x.id===g.chapter),last=c.clips.find(x=>x.id===g.last_clip);
 $('#phase').textContent=({idle:'Готовимся',active:'Игра идёт',paused:'Пауза',finished:'Завершено'})[g.phase]||g.phase;
 $('#chapter-title').textContent=chapter.title;$('#current-scene').textContent=last?last.title:'Алиса передаст личное сообщение Софи, затем заговорит наш ведущий.';
 $('#progress').textContent=g.played.length+' реплик';$('#evidence-count').textContent=g.found.length;
 $('#start').textContent=g.phase==='idle'?'Начать игру':'Начать вступление заново';$('#start').disabled=setupNeeded||!!g.pending;
 $('#pause').disabled=g.phase==='paused';$('#resume').disabled=g.phase!=='paused';$('#repeat').disabled=setupNeeded||!last||!!g.pending;
 $('#delivery').textContent=g.pending?({queued:'Сообщение ожидает запуска.',sending:'Отправляем команду колонке…',sent:'Команда отправлена. Ждём обращения навыка за записью.',failed:'Команду отправить не удалось. Нажми «Пауза», чтобы снять ожидание, затем повтори запуск.'})[g.pending.status]:setupNeeded?'До запуска открой «Подключение». Нужно настроить '+missingSetup.join(', ')+'.':g.busy_until>Date.now()/1000?'Реплика ещё может звучать. Перед новой можно нажать «Пауза».':'Параметры запуска заполнены. Нажми «Начать игру», когда все готовы.';
 const openChapters=new Set([...document.querySelectorAll('.chapter[open]')].map(x=>Number(x.dataset.chapter)));
 $('#chapters').innerHTML=c.chapters.map(ch=>`<details class="chapter" data-chapter="${ch.id}" ${openChapters.has(ch.id)||(!openChapters.size&&ch.id===g.chapter)?'open':''}><summary>${ch.id===9?'Утро':'Глава '+ch.id} · ${escapeHTML(ch.title)}</summary>${ch.clips.map(id=>{const clip=c.clips.find(x=>x.id===id);return `<div class="scene ${id===g.last_clip?'current':''}"><div><strong>${escapeHTML(clip.title)}</strong><small>${escapeHTML(clip.role)} · ${Math.round(clip.duration)} сек.</small></div><div class="scene-actions"><button data-play="${id}">Запустить на колонке</button></div></div>`}).join('')}</details>`).join('');
 $('#evidence-list').innerHTML=c.evidence.map(e=>`<label class="evidence-item"><input type="checkbox" data-evidence="${e.id}" ${g.found.includes(e.id)?'checked':''}><span>${escapeHTML(e.title)}</span></label>`).join('');
 $('#hypotheses').textContent=g.hypotheses.length?g.hypotheses.join('\n'):'Пока нет записанных версий. Предположения сохраняются отдельно от найденных улик.';
 $('#hint-list').innerHTML=c.hints.map(h=>`<div class="hint"><h3>${escapeHTML(h.title)}</h3><div class="hint-buttons">${h.clips.map((id,i)=>`<div class="hint-choice"><span>${['Намёк','Направление','Прямой ответ'][i]}</span><button data-hint="${id}" data-mode="station" class="${(g.hints[h.id]||0)>i?'used':''} ${i===2?'danger':''}">На колонке</button></div>`).join('')}</div></div>`).join('');
 $('#readiness').innerHTML=[['Готовые записи',r.audio===53,r.audio+' из 53'],['Звуки в навыке',r.sounds===53,r.sounds+' из 53'],['Приватный навык',r.skill],['Адрес для Алисы',r.public_url],['Кнопки запуска колонки',r.station],['Ответы Codex',r.codex]].map(([name,ok,detail])=>`<div class="ready-item"><span>${name}</span><span class="${ok?'ready':'not-ready'}">${detail|| (ok?'Настроено':'Нужно подключить')}</span></div>`).join('');
}
async function act(action, extra={}) {try {await api('action',{action,key:questUUID(),...extra});await refresh();return true;}catch(e){toast(e.message);return false;} }
async function ask(text) {$('#answer').textContent='Сверяю сведения…';$('#poll').hidden=true;try{const result=await api('ask',{text});$('#answer').textContent=result.response.text;$('#poll').hidden=!result.response.text.includes('Ответ готов');await refresh();}catch(e){$('#answer').textContent=e.message;}}
async function loadSettings() {try {const s=await api('settings');for(const [k,v]of Object.entries(s)){const el=document.getElementById(k);if(!el)continue;if(k==='sounds')el.value=JSON.stringify(v,null,2);else if(el.type==='checkbox')el.checked=v;else el.value=v;}settingsLoaded=true;}catch(e){toast(e.message);}}
$('#login-form').addEventListener('submit',async e=>{e.preventDefault();try{await api('login',{password:$('#password').value});$('#password').value='';$('#login-error').textContent='';await refresh();if(selectedMode==='station')await window.rehearsal.open();}catch(x){$('#login-error').textContent=x.message;}});
$('#logout').addEventListener('click',async()=>{window.rehearsal?.close();await api('logout',{});location.reload();});
$('#choose-mode').addEventListener('click',()=>chooseMode(selectedMode==='live'?'station':'live'));
let phoneGameScrollPosition = 0;
$('#phone-parcels-open').addEventListener('click', async () => {
  phoneGameScrollPosition = window.scrollY;
  $('#phone-parcels').hidden = false;
  document.body.classList.add('phone-parcels-view');
  window.scrollTo(0, 0);
  try {
    const data = await api('preparation');
    const group = g => {
      const names = [...(g.items || []).map(item => item.title), ...(g.documents || []).map(id => data.documents[id]?.title), ...(g.artifacts || []).map(id => data.artifacts[id]?.title)].filter(Boolean);
      return `<div><strong>${escapeHTML(g.title)}</strong>${g.recipient?`<p>Получает: ${escapeHTML(g.recipient)}</p>`:''}${g.place?`<p>${escapeHTML(g.place)}</p>`:''}${names.length?`<ul>${[...new Set(names)].map(name=>`<li>${escapeHTML(name)}</li>`).join('')}</ul>`:''}</div>`;
    };
    $('#phone-parcels-list').innerHTML = data.packages.map(p => `<details class="phone-parcel"><summary>${escapeHTML(p.display_label)} · ${escapeHTML(p.title)}</summary><p><strong>Куда положить:</strong> ${escapeHTML(p.place)}</p><p><strong>Когда открыть:</strong> ${escapeHTML(p.access)}</p>${p.assembly_note?`<p>${escapeHTML(p.assembly_note)}</p>`:''}${p.status?`<p>${escapeHTML(p.status)}</p>`:''}${p.groups.map(group).join('')}</details>`).join('') + `<details class="phone-parcel"><summary>Справочные материалы</summary>${[...(data.separate_deliveries || []), ...(data.request_copies || [])].map(group).join('')}</details>`;
    $('#phone-parcels-status').hidden = true;
  } catch (error) {
    $('#phone-parcels-status').textContent = error.message;
    $('#phone-parcels-status').hidden = false;
  }
});
$('#phone-parcels-close').addEventListener('click', () => {
  document.body.classList.remove('phone-parcels-view');
  $('#phone-parcels').hidden = true;
  window.scrollTo(0, phoneGameScrollPosition);
});
const passkeyBytes = value => {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/');
  return Uint8Array.from(atob(base64 + '='.repeat((4 - base64.length % 4) % 4)), c => c.charCodeAt(0));
};
const passkeyEncoded = value => {
  if (!value) return null;
  return btoa(Array.from(new Uint8Array(value), b => String.fromCharCode(b)).join('')).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
};
function passkeyJSON(credential) {
  if (typeof credential.toJSON === 'function') return credential.toJSON();
  const response = credential.response;
  const result = {clientDataJSON: passkeyEncoded(response.clientDataJSON)};
  for (const key of ['attestationObject', 'authenticatorData', 'signature', 'userHandle']) {
    if (response[key]) result[key] = passkeyEncoded(response[key]);
  }
  return {id: credential.id, rawId: passkeyEncoded(credential.rawId), type: credential.type, response: result};
}
function passkeyOptions(options, registration) {
  options.challenge = passkeyBytes(options.challenge);
  if (registration) options.user.id = passkeyBytes(options.user.id);
  for (const key of ['allowCredentials', 'excludeCredentials']) {
    if (options[key]) options[key] = options[key].map(entry => ({...entry, id:passkeyBytes(entry.id)}));
  }
  return options;
}
async function updatePasskeyButtons() {
  if (!window.isSecureContext || !window.PublicKeyCredential) return;
  try {
    const response = await fetch('/api/passkeys/available');
    if (!response.ok) return;
    const available = await response.json();
    $('#passkey-login').hidden = !(available.enabled && available.registered);
    $('#passkey-register').hidden = !(available.enabled && !available.registered);
  } catch (_) { /* Ordinary key login stays available. */ }
}
$('#passkey-login').addEventListener('click', async () => {
  try {
    const request = await api('passkeys/auth/options', {});
    const credential = await navigator.credentials.get({publicKey:passkeyOptions(request.options, false)});
    if (!credential) return;
    await api('passkeys/auth/finish', {token:request.token, credential:passkeyJSON(credential)});
    $('#login-error').textContent = '';
    await refresh();
    if (selectedMode === 'station') await window.rehearsal.open();
  } catch (error) { $('#login-error').textContent = error.message || 'Не удалось подтвердить вход.'; }
});
$('#passkey-register').addEventListener('click', async () => {
  try {
    const request = await api('passkeys/register/options', {});
    const credential = await navigator.credentials.create({publicKey:passkeyOptions(request.options, true)});
    if (!credential) return;
    await api('passkeys/register/finish', {token:request.token, credential:passkeyJSON(credential)});
    await updatePasskeyButtons();
    toast('Вход по отпечатку настроен.');
  } catch (error) { toast(error.message || 'Не удалось настроить вход.'); }
});
updatePasskeyButtons();
if (location.protocol === 'https:' && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/service-worker.js').catch(() => {});
}
document.querySelector('.tabs').addEventListener('click',e=>{const b=e.target.closest('[data-tab]');if(b)tab(b.dataset.tab);});
$('#start').addEventListener('click',()=>act('start'));$('#pause').addEventListener('click',()=>act('pause'));$('#resume').addEventListener('click',()=>act('resume'));$('#repeat').addEventListener('click',()=>act('repeat'));
$('#chapters').addEventListener('click',e=>{const p=e.target.closest('[data-play]');if(p)act('play',{clip:p.dataset.play});});
$('#evidence-list').addEventListener('change',e=>{if(e.target.dataset.evidence)act('evidence',{evidence:e.target.dataset.evidence,found:e.target.checked});});
$('#hint-list').addEventListener('click',async e=>{const b=e.target.closest('[data-hint]');if(!b)return;const id=b.dataset.hint,[task,level]=id.split('_L');if(await act('play',{clip:id}))await act('hint',{task,level:Number(level)});});
$('#ask-form').addEventListener('submit',e=>{e.preventDefault();const text=$('#question').value.trim();if(text)ask(text);});
document.querySelector('.examples').addEventListener('click',e=>{const b=e.target.closest('[data-example]');if(b){$('#question').value=b.dataset.example;ask(b.dataset.example);}});
$('#poll').addEventListener('click',()=>ask('Ответ готов?'));
$('#settings-form').addEventListener('submit',async e=>{e.preventDefault();try {const body={};for(const id of ['public_url','skill_id','scenario_id','stop_scenario_id','yandex_token','alice_user','alice_application'])body[id]=$('#'+id).value.trim();body.codex_enabled=$('#codex_enabled').checked;body.sounds=JSON.parse($('#sounds').value||'{}');await api('settings',body);$('#yandex_token').value='';settingsLoaded=false;await loadSettings();await refresh();toast('Подключение сохранено.');}catch(x){toast(x.message);}});
refresh();setInterval(()=>{if(!$('#app').hidden&&selectedMode==='live'&&activeTab!=='connect')refresh();},5000);
