/* Пульт локального прогона и игры через навык. */
(() => {
  let data, panel = 'collection', openedStep = null, playingClip = null, speechPreview = null, asking = false, actionBusy = false, active = false;
  const el = id => document.getElementById(id);
  const station = window.location?.pathname === '/station';
  let canCallOpening = false;
  const openingCallAvailable = () => canCallOpening && data?.progress.step==='arrival' && !data.progress.done.includes('kits');
  let pendingStationStep = null;
  let pendingOpeningConfirmation = null;
  const gamePath = station ? 'station' : 'rehearsal';
  const sceneOutput = station ? new SkillPlayback({autoLaunch:true}) : null;
  const previewOutput = station ? new SkillPlayback({autoLaunch:true}) : null;
  const studyNextText = el('test-study-next').textContent;
  const esc = escapeHTML;
  const audio = el('test-audio');
  const sceneAudio = el('scene-audio');
  const step = () => data.catalog.steps.find(s => s.id === data.progress.step);
  const gameText = (text,chapter) => QuestRehearsalMaterials.gameText(text,chapter);
  const stageTitle = s => s?gameText(s.chapter===1?(s.display_label||s.title):(s.game_title||s.display_label||s.title),s.chapter):'';
  const actionLabel = (a,chapter=step().chapter) => gameText(chapter===1?(a?.display_label||a?.label):(a?.game_label||a?.display_label||a?.label),chapter);
  const stepTitle = id => { const s=data.catalog.steps.find(s=>s.id===id);return s?stageTitle(s):(id==='worlds'?'Знакомство со своими наборами':id); };
  function availableRequestIds() {
    if(!data||step().chapter===1)return [];
    const known=new Set(data.catalog.requests.map(r=>r.id));
    const ids=Array.isArray(data.available_requests)?data.available_requests:(step().requests||[]);
    return ids.filter(id=>known.has(id));
  }
  const requestAllowed = id => availableRequestIds().includes(id);
  const isParcelHint = turn => turn.id?.startsWith('alice_parcel_') ||
    ['alice_pei_dossier','informant_workshop_full','informant_trade_hide'].includes(turn.id);
  const complaintReady = () => data.progress.opened.includes('complaint');
  const eventAllowed = id => !data.event_blockers?.[id] && (id!=='complaint_studied'||complaintReady()) && (id!=='read_moon_documents'||data.progress.done.includes('open_moon_envelope'));
  const studyReady = () => (data.progress.step==='find1'&&data.progress.done.includes('find1'))||(data.progress.step==='fraud'&&complaintReady());
  function knownContactIds() {
    if(Array.isArray(data?.available_contacts))return data.available_contacts;
    const sources={hua:['tag','A09'],pei:['incident','A10'],he:['workshop','A11'],qi:['identification','A12']};
    return Object.keys(sources).filter(id=>data.progress.opened.includes(id)||data.progress.opened.includes(sources[id][0])||data.progress.listened.includes(sources[id][1]));
  }
  function gameClipAllowed(id) {
    if(['A05','A06','A07','A08','A13','A15','A16','A18','A18_short','A25','A26'].includes(id))return false;
    const who={A09:'hua',A10:'pei',A11:'he',A12:'qi'}[id];
    return !who||knownContactIds().includes(who);
  }
  const requestAPI = (path, body) => api(gamePath + '/' + path, body);
  const scenePlayer = new QuestScenePlayer(sceneAudio, {
    output:sceneOutput,
    allowClip:gameClipAllowed,
    onChange: syncSceneState,
    onClip: id => action('listen',{clip:id}),
    isDone: id => data.progress.done.includes(id),
  });
  let chatSequence=[];
  const chatPlayer = new QuestScenePlayer(audio,{
    output:previewOutput,
    allowClip:gameClipAllowed,
    isDone:()=>false,onClip:id=>action('listen',{clip:id}),
    onChange:state=>{
      if(!data)return;
      const turn=chatSequence.find(b=>b.id===state.beat);
      if(state.status==='playing'&&turn){
        el('test-audio-status').textContent='Сейчас: '+turn.speaker;
        el('test-clip-title').textContent=turn.speaker;el('test-spoken').textContent=turn.text;
        playingClip=turn.clip||null;speechPreview=turn.speech||null;
      }else if(state.status==='error')el('test-audio-status').textContent=state.message;
      else if(state.status==='complete')el('test-audio-status').textContent='Записанное сообщение прослушано.';
    }
  });
  function stopAudio() { pendingStationStep=null;audio.pause(); scenePlayer.stop('');chatPlayer.stop('');window.speechSynthesis?.cancel(); }
  function canConfirmOpening() {
    if(!station||step().id!=='arrival'||!data.progress.done.includes('kits')||data.progress.done.includes('dressed'))return false;
    const {status,beat}=scenePlayer.state;
    return status==='waiting' ? beat==='wait:dressed' : ['idle','complete'].includes(status);
  }
  function syncNext() {
    if(!data)return;
    const s=step(),position=data.catalog.steps.indexOf(s);
    const unfinished=s.actions.some(a=>!data.progress.done.includes(a.id));
    const running=['playing','waiting','pausing'].includes(scenePlayer.state.status);
    el('test-next').hidden=station&&s.id==='arrival'&&!data.progress.done.includes('dressed');
    el('test-next').disabled=(station&&!questStation.connected)||actionBusy||unfinished||running||(s.id==='fraud'&&!complaintReady())||position===data.catalog.steps.length-1;
    el('test-next-when').textContent='Дальше, когда: '+s.next_when;
    if(['find3','find4'].includes(s.id)) el('test-next').textContent='Продолжить →';
    else if(el('test-next').textContent==='Продолжить →') el('test-next').textContent='Дальше →';
  }
  function fitChat() {
    if(!active)return;
    const chat=el('test-chat');
    if(innerWidth<=800){chat.style.height='';return;}
    const top=Math.max(18,chat.getBoundingClientRect().top);
    chat.style.height=Math.max(350,innerHeight-top-18)+'px';
  }
  function syncSceneState(state) {
    if(!data)return;
    el('scene-status').textContent=station&&state.status==='playing'?'Пульт передаёт сцену в навык. Следующая часть прозвучит автоматически.':state.message||(station?'':'Можно прочитать сцену или разыграть её со звуком.');
    if(station&&state.status==='waiting'&&state.beat==='wait:archive_request'){
      el('scene-status').textContent='Катя, произнеси запрос вслух. Если Станция не услышала, ведущая может нажать «Отправили запрос в канцелярию».';
    }
    const running=['playing','waiting','pausing'].includes(state.status);
    if(state.status==='playing'){audio.pause();window.speechSynthesis?.cancel();}
    const missing=!station&&data.scenes[step().id].some(b=>b.kind==='speech'&&(b.recording_ready===false||!b.url));
    const complaintLocked=step().id==='fraud'&&!complaintReady();
    if(missing&&!running)el('scene-status').textContent='Для новых реплик ещё нет записи. Готовые реплики можно слушать по отдельности.';
    if(complaintLocked&&!running)el('scene-status').textContent='Сначала получите жалобу из посылки со свадебным даром Софи. Подтвердите её получение на предыдущем шаге.';
    el('scene-run').disabled=running||missing||complaintLocked||(station&&!questStation.connected&&!openingCallAvailable());
    if(station)el('scene-run').textContent=step().id==='arrival'&&!data.progress.done.includes('kits')?'Начать игру':step().id==='find3'?'Начать сцену':'Запустить сцену';
    el('scene-stop').hidden=!running;
    if(station){
      const next=el('station-continue');
      const wasHidden=next.hidden;
      next.hidden=!canConfirmOpening();
      next.disabled=actionBusy||pendingOpeningConfirmation!==null;
      if(!next.hidden){
        el('scene-status').textContent='Когда все готовы, нажмите «Дальше».';
        if(wasHidden)requestAnimationFrame(()=>{
          if(active&&!next.hidden)next.scrollIntoView({block:'nearest'});
        });
      }
      const readButton=el('station-read');
      readButton.hidden=state.status!=='waiting'||!state.beat?.startsWith('read:');
      if(!readButton.hidden)readButton.dataset.event=state.beat;
    }
    sceneAudio.hidden=!sceneAudio.getAttribute('src');
    document.querySelectorAll('[data-beat]').forEach(li=>li.classList.toggle('playing',li.dataset.beat===state.beat));
    document.querySelectorAll('[data-opening-event],[data-archive-request]').forEach(button=>{
      const event=button.dataset.event,index=step().actions.findIndex(a=>a.id===event);
      const locked=step().actions.slice(0,index).some(a=>!data.progress.done.includes(a.id));
      button.disabled=(station&&!questStation.connected)||data.progress.done.includes(event)||locked||!eventAllowed(event)||actionBusy||(running&&!(state.status==='waiting'&&state.beat==='wait:'+event));
    });
    syncNext();
  }
  function documentCards(ids) {
    return ids.map(id => { const d = data.catalog.documents[id]; return `<button class="document-card" data-document="${id}"><img src="/api/${gamePath}/handout/${id}" loading="lazy" alt=""><span>${esc(d.title)}</span>${data.progress.early.includes(id)?'<small>Выдано раньше</small>':''}</button>`; }).join('');
  }
  function showPanel(name) {
    panel = name;
    for (const n of ['collection', 'notes']) el('test-' + n).hidden = n !== name;
    document.querySelectorAll('[data-test-tab]').forEach(b => b.classList.toggle('active', b.dataset.testTab === name));
  }
  function syncStudyQuestions() {
    if(!data)return;
    const questions=studyReady()?(data.study_questions||[]):[];
    el('test-study-questions').hidden=!questions.length;
    el('test-study-next').textContent=data.progress.step==='fraud'?'Когда закончите чтение и обсуждение, нажмите «Жалобу обсудили — продолжаем». Запрос торговых документов можно выполнить сейчас или вернуться к нему позже.':data.progress.step==='find1'?studyNextText:'';
    el('test-study-question-list').innerHTML=questions.map(q=>`<li class="study-question"><div><p class="study-question-text">${esc(q.question)}</p><p class="study-question-recipient">Кому: ${esc(q.recipient)}</p><small class="study-question-status">${esc(q.status_label)}</small>${q.answer_text?`<div class="study-question-answer"><small>${q.status==='recording'?'Ответ · готовая запись':'Ответ · озвучка TODO'}</small><p>${esc(q.answer_text)}</p></div>`:''}</div><button type="button" data-study-question="${esc(q.id)}" aria-label="Спросить: ${esc(q.question)}" ${asking||actionBusy?'disabled':''}>Спросить</button></li>`).join('');
  }
  function render() {
    const s = step(), p = data.progress, steps = data.catalog.steps, position = steps.indexOf(s);
    const changed = openedStep !== s.id;
    if (changed) { stopAudio(); playingClip = null;speechPreview=null; audio.removeAttribute('src');audio.hidden=true;audio.load();sceneAudio.removeAttribute('src');sceneAudio.load();openedStep = s.id; }
    el('test-summary').textContent = `${p.done.filter(x=>!x.startsWith('request:')).length} действий · ${p.opened.length} документов · прогресс сохранён`;
    if(station)el('test-reset').hidden=position===0&&!p.done.length&&!p.opened.length&&!p.chat.length&&!p.listened.length&&!p.notes.length;
    el('test-chapter').textContent = `Глава ${s.chapter} · шаг ${position+1} из ${steps.length}`;
    el('test-title').textContent = stageTitle(s);
    el('test-story').textContent = s.story;
    el('scene-help').hidden=station&&s.id!=='arrival';
    el('test-task').textContent = s.task;
    const blocked = s.actions.find(a=>data.event_blockers?.[a.id]);
    if(blocked) el('test-task').textContent += ' '+data.event_blockers[blocked.id];
    el('test-roles').innerHTML = s.roles.map(r=>`<span>${esc(r)}</span>`).join('');
    el('test-roles').hidden=s.id==='arrival';
    el('scene-timeline').innerHTML=data.scenes[s.id].map(b=>{
      if(station&&s.id==='arrival'&&b.kind==='wait'&&b.event==='dressed')return '';
      if(s.id==='find7'&&!p.done.includes('read_moon_documents')&&['informant_keeper_intro','warehouse_keeper'].includes(b.id))return '';
      if(s.id==='find8'&&!p.done.includes('find8')&&['participants:request_file','wait:request_meeting'].includes(b.id))return '';
      if(s.id==='find8'&&!p.done.includes('request_meeting')&&(b.event==='open_meeting_file'||b.id==='informant_meeting_reply'||b.id==='alice_parcel_meeting'))return '';
      const openingEvent=s.id==='arrival'&&b.kind==='wait'&&['kits','dressed'].includes(b.event);
      const archiveRequest=s.id==='theft'&&b.kind==='wait'&&b.event==='archive_request';
      const spokenRequest=station&&b.id==='katya:archive_request';
      const done=b.kind==='wait'&&p.done.includes(b.event);
      const type=b.kind==='wait'?(done?'✓ Сделали':'Действие'):b.kind==='pause'?'Автопауза':b.kind==='cue'?(b.speaker==='Обстановка'?'Обстановка':'Письменная ремарка · без озвучки'):b.kind==='clip'?'Запись персонажа':'Реплика';
      const waitAction=b.kind==='wait'&&s.chapter>1?(s.actions.find(a=>a.id===b.event)||data.catalog.optional_actions.find(a=>a.id===b.event)):null;
      const beatText=waitAction?actionLabel(waitAction,s.chapter):b.text;
      const body=openingEvent||archiveRequest?`<button type="button" class="${done?'event-done':'primary'} beat-action" data-event="${esc(b.event)}" ${openingEvent?`data-opening-event="${esc(b.event)}"`:'data-archive-request'} ${done?'disabled':''}>${done?'✓ ':''}${esc(beatText)}</button>`:`<p>${esc(beatText)}</p>`;
      const preview=b.kind==='speech'?`<button type="button" class="quiet beat-listen" data-speech="${esc(b.id)}" aria-label="Прослушать ${b.speaker.startsWith('Алиса')?'Алису':esc(b.speaker)}: ${esc(b.title)}" ${b.recording_ready===false?'disabled':''}>${b.recording_ready===false?'Ожидает записи':b.speaker.startsWith('Алиса')?'▶ Прослушать Алису':'▶ Прослушать реплику'}</button>`:'';
      const stationCue=spokenRequest?'<p>Алиса, попроси Небесную канцелярию выдать архивную запись о благословении Софи.</p>':body;
      return `<li data-beat="${esc(b.id)}" class="beat-${b.kind} ${done?'beat-done':''}"><span class="beat-type">${spokenRequest?'Скажите Станции':type}</span><strong>${esc(station&&b.id.startsWith('alice_')?'Алиса':b.speaker)}</strong>${stationCue}${preview}</li>`;
    }).join('');
    el('test-participants').innerHTML=s.id==='arrival'?QuestRehearsalMaterials.participants(data):'';
    el('test-holdings').innerHTML=QuestRehearsalMaterials.inventory(data);
    const clipId = playingClip || s.clip;
    const preview=data.scenes[s.id].find(b=>b.id===speechPreview)||data.chat_speech?.[speechPreview];
    const clip = preview||data.clips.find(c=>c.id===clipId);
    el('test-play').disabled=data.clips.find(c=>c.id===clipId)?.recording_ready===false;
    el('test-clip-block').hidden = !clip;
    if (clip) {
      el('test-clip-title').textContent = preview?`${clip.speaker} · ${clip.title}`:clip.title;
      el('test-spoken').textContent = clip.text;
      el('test-play').textContent = preview?'Повторить реплику':'Только запись персонажа';
      if (changed) { audio.removeAttribute('src'); audio.load(); playingClip = null; el('test-audio-status').textContent = clip.recording_ready===false?'Новая запись ещё не подключена. Пока доступен согласованный текст.':`${Math.round(clip.duration)} сек. · готовая запись персонажа`; }
    }
    el('test-events').innerHTML = s.actions.map((a,i)=> {
      if(s.id==='arrival'&&['kits','dressed'].includes(a.id))return '';
      if(s.id==='theft'&&a.id==='archive_request')return '';
      if(s.id==='find8'&&i>0&&!p.done.includes(s.actions[i-1].id))return '';
      const done = p.done.includes(a.id), locked = s.actions.slice(0,i).some(e=>!p.done.includes(e.id))||!eventAllowed(a.id);
      return `<button data-event="${a.id}" ${done||locked?'disabled':''} class="${done?'event-done':'primary'}">${done?'✓ ':''}${esc(actionLabel(a,s.chapter))}</button>`;
    }).join('');
    if(s.id!=='find4') el('test-events').innerHTML += (data.optional_actions||[]).filter(a=>a.id!=='seals'||['find1','council'].includes(s.id)).map(a=>`<button data-event="${a.id}" class="primary">${esc(actionLabel(a,s.chapter))}</button>`).join('');
    const optionalResults=s.chapter===1?[]:(data.catalog.optional_actions||[]).filter(a=>a.id!=='seals'&&p.results[a.id]&&p.receipts.some(r=>r.step===s.id&&(r.event===a.id||r.request===a.id)));
    const comparisonReady=['false_pass','archive_pass'].every(id=>p.opened.includes(id));
    const comparisonResult=s.id==='find1'&&comparisonReady&&p.done.includes('seals')&&p.results.seals?`<h3>Результат сравнения пропусков</h3><p class="event-result">${esc(p.results.seals)}</p>`:'';
    el('test-results').innerHTML = [...s.actions.filter(a=>p.results[a.id]),...optionalResults].map(a=>`<p class="event-result">${esc(p.results[a.id])}</p>`).join('')+comparisonResult;
    el('test-new-documents').innerHTML = QuestRehearsalMaterials.deliveries(s,data);
    syncStudyQuestions();
    el('test-guide-block').hidden = !s.guide;
    const complaintGuide = 'После получения жалобы: 1. Сопоставьте название лавки с найденной рекламной карточкой: это одна и та же лавка. 2. Лань заплатила за обещанное благословение; по ответу канцелярии свиток № 700–12 отсутствует в реестре и не обладает духовной силой. 3. Сравните номера: в справке Софи — № 800–04, значит, жалоба касается другого свитка. 4. В квитанции указан продавец Фэн, но его личность не установлена. Упоминание покровительства Хуа Чэна в рекламе само по себе не доказывает его причастность. Жалоба не доказывает, кто похитил свиток Софи. Следующее направление: обсудить жалобу и запросить у информатора торговые документы лавки.';
    el('test-guide').textContent = s.guide + ((['find3','fraud'].includes(s.id) && p.opened.includes('complaint')) ? '\n\n' + complaintGuide : '');
    el('test-position').textContent = `${position+1} / ${steps.length}`;
    el('test-previous').disabled = position===0;
    syncNext();
    const chapters = [...new Set(steps.map(x=>x.chapter))];
    el('test-route').innerHTML = chapters.map(ch=>`<details ${ch===s.chapter?'open':''}><summary>${ch===9?'Утро':'Глава '+ch}</summary>${steps.filter(x=>x.chapter===ch).map(x=>`<button data-step="${x.id}" class="${x.id===s.id?'current':''}" ${x.id===s.id?'aria-current="step"':''}><span>${x.actions.length && x.actions.every(a=>p.done.includes(a.id))?'✓':'·'}</span>${esc(stageTitle(x))}</button>`).join('')}</details>`).join('');
    el('test-doc-count').textContent = p.opened.length;
    el('test-note-count').textContent = p.notes.length;
    el('test-collection-list').innerHTML = p.opened.length ? documentCards(p.opened) : '<p class="empty-state">Пока ничего не открыто. Начни с личных наборов или выбери нужный шаг.</p>';
    const huaAtButterfly=s.id==='find2'&&p.opened.includes('tag')&&knownContactIds().includes('hua');
    el('test-interviews').hidden = s.id!=='interviews'&&!huaAtButterfly;
    if(huaAtButterfly){
      const heard=p.listened.includes('A09');
      el('test-interviews').innerHTML='<h3>Уточнить у Хуа Чэна</h3><p class="field-help">На рекламе упомянуто его покровительство. Можно спросить, разрешал ли он использовать своё имя. Его ответ не доказывает причастность к пропаже.</p><button data-interview="A09">'+(heard?'✓ Повторить ответ Хуа Чэна':'Спросить Хуа Чэна о рекламе')+'</button>'+(heard&&!p.opened.includes('workshop')?'<p class="field-help">Можно попросить информатора прислать полный реестр мастерской.</p><button data-workshop-register>Запросить реестр мастерской</button>':'');
    } else if(s.id==='interviews') {
      const known=knownContactIds();
      const people=[['A09','Хуа Чэн','hua'],['A10','Пэй Мин','pei'],['A11','Хэ Сюань','he'],['A12','Ци Жун','qi']].filter(([, ,id])=>known.includes(id));
      el('test-interviews').innerHTML='<h3>Кого расспросим?</h3><div class="interview-buttons">'+people.map(([clip,name])=>`<button data-interview="${clip}">${p.listened.includes(clip)?'✓ Уже слушали · повторить: ':''}${name}</button>`).join('')+'</div><p class="field-help">Показания с отметкой уже слушали раньше — повторять их необязательно. Позже появятся другие собеседники, когда найдутся связанные с ними улики.</p><div class="interview-buttons">'+[['hua','Хуа Чэна'],['pei','Пэй Мина'],['he','Хэ Сюаня'],['qi','Ци Жуна']].filter(([id])=>known.includes(id)&&!p.opened.includes(id)).map(([id,name])=>`<button data-early-dossier="${id}">Где досье ${name}?</button>`).join('')+'</div>';
    }
    // Разговор появляется рядом с уликой, которая дала основание его начать.
    const contextualPeople = [
      {id:'pei',clip:'A10',name:'Пэй Мина',steps:['theft','find1'],clue:'Его имя есть в журнале посещений архива.'},
      {id:'he',clip:'A11',name:'Хэ Сюаня',steps:['find2','find7'],clue:'В реестре мастерской указан его заказ кольца. Это повод уточнить обстоятельства, но не доказательство вины.'},
      {id:'qi',clip:'A12',name:'Ци Жуна',steps:['find8'],clue:'Его имя появилось в документе с опознанием.'}
    ].filter(person=>person.steps.includes(s.id)&&knownContactIds().includes(person.id));
    if(contextualPeople.length){
      el('test-interviews').hidden=false;
      if(!huaAtButterfly)el('test-interviews').innerHTML='';
      el('test-interviews').innerHTML+=contextualPeople.map(person=>{
        const heard=p.listened.includes(person.clip);
        const check='check_'+person.id;
        return `<h3>Уточнить у ${esc(person.name)}</h3><p class="field-help">${esc(person.clue)}</p><button data-interview="${person.clip}">${heard?'✓ Повторить ответ':'Выслушать ответ'} ${esc(person.name)}</button>`+
          (['he','qi'].includes(person.id)&&!p.opened.includes(person.id)?` <button data-early-dossier="${person.id}">Где досье ${esc(person.name)}?</button>`:'')+
          (heard&&requestAllowed(check)?` <button data-interview-check="${check}">${person.id==='he'?'Попросить информатора проверить':'Проверить слова'} ${esc(person.name)}</button>`:'');
      }).join('');
    }
    if(['find2','craftsman'].includes(s.id)&&p.opened.includes('workshop')){
      el('test-interviews').hidden=false;
      el('test-interviews').innerHTML+='<button data-interview="A19">Спросить ремесленника о заказе бабочек</button>';
    }
    if(s.id==='find7'&&p.done.includes('open_moon_envelope')){
      const answers=[
        ['answer_informant_feng','Информатор, кто такой Фэн?'],
        ['answer_informant_middleman','Информатор, что известно о посреднике и встрече?'],
        ['answer_chancellery_package','Канцелярия, что известно об упаковке свитка Софи?']
      ].filter(([id])=>data.chat_speech?.[id]?.recording_ready);
      if(answers.length){
        el('test-interviews').hidden=false;
        el('test-interviews').innerHTML+='<h3>Вопросы по найденным документам</h3>'+answers.map(([id,label])=>`<button data-chat-speech="${esc(id)}">${esc(label)}</button>`).join('');
      }
    }
    const requests=data.catalog.requests.filter(r=>requestAllowed(r.id)&&!(r.id==='workshop'&&p.opened.includes('workshop')));
    el('test-request-list').closest('.test-requests').hidden=!requests.length;
    el('test-request-list').innerHTML = requests.map(r=>`<button data-request="${r.id}" class="${s.requests.includes(r.id)?'suggested':''}">${p.done.includes('request:'+r.id)?'✓ ':''}${esc(actionLabel(r,s.chapter))}</button>`).join('');
    el('test-codex-status').textContent = data.codex ? 'Ответы через Codex CLI. Для свободных вопросов нужен интернет.' : 'Codex CLI недоступен. Сцены, материалы и готовые команды продолжают работать.';
    el('test-chat-context').textContent=`Сейчас: глава ${s.chapter} · ${stageTitle(s)}`;
    el('test-messages').innerHTML = p.chat.length ? p.chat.map(m=>`<div class="chat-message ${m.role}"><strong>${m.role==='user'?'Ты':esc(m.speaker||(m.clip==='A10'?'Пэй Мин':'Алиса · Codex CLI'))}</strong>${m.step?`<small>${esc(stageTitle(steps.find(x=>x.id===m.step)))}</small>`:''}<p>${esc(m.text)}</p>${m.clip==='A10'?'<small>Записанное сообщение Пэй Мина</small>':''}${m.todo?'<small>Озвучка TODO</small>':''}${m.speech&&!data.chat_speech?.[m.speech]?.url?'<small>Озвучка ещё не готова · ответ текстом</small>':''}${m.clip?`<button data-chat-audio="${m.clip}">Прослушать запись</button>`:''}${(m.speech&&data.chat_speech?.[m.speech]?.url)?`<button data-chat-speech="${esc(m.speech)}">Прослушать ответ</button>`:''}${s.chapter===1?'':(m.actions||[]).filter(id=>(data.optional_actions||[]).some(a=>a.id===id)).map(id=>`<button data-chat-action="${esc(id)}">${esc(actionLabel(data.catalog.optional_actions.find(a=>a.id===id),s.chapter))}</button>`).join('')}${(m.requests||[]).filter(requestAllowed).map(id=>`<button data-chat-request="${id}">Получить: ${esc((()=>{const r=data.catalog.requests.find(r=>r.id===id);return actionLabel(r,s.chapter);})())}</button>`).join('')}</div>`).join('') : '<p class="empty-state">Можно уточнить происходящее, попросить намёк или задать дополнительный вопрос. История диалога сохранится.</p>';
    el('test-messages').scrollTop=el('test-messages').scrollHeight;
    const last = p.chat.at(-1);
    el('test-poll').hidden = !last || last.role!=='assistant' || !last.text.includes('Ответ готов');
    el('test-note-list').innerHTML = p.notes.map(n=>`<article class="test-note"><strong>${esc(stepTitle(n.step))}</strong><p>${esc(n.text)}</p></article>`).join('');
    showPanel(panel);
    syncSceneState(scenePlayer.state);
    requestAnimationFrame(fitChat);
  }
  async function action(action, fields={}) {
    if(station&&!questStation.connected&&['event','navigate','listen'].includes(action)){toast('Сначала проверьте связь с Алисой.');return false;}
    if(action==='request'&&!requestAllowed(fields.request))return false;
    if(action==='event'&&!eventAllowed(fields.event)){toast(data.event_blockers?.[fields.event]||'Сначала получите документы для этого действия.');return false;}
    if(actionBusy) return false;
    actionBusy = true;
    syncStudyQuestions();
    try {
      data = await requestAPI('action', {action,...fields});
      if(active) render();
      if(data.response_sequence&&active&&(el('test-speak').checked||fields.request==='check_he'||
          (station&&data.response_sequence.some(isParcelHint)))){
        playChatSequence(data.response_sequence);
      }
      return true;
    }
    catch(e) { toast(e.message); return false; }
    finally { actionBusy=false;if(active&&data){syncSceneState(scenePlayer.state);syncStudyQuestions();} }
  }
  async function navigate(id) {
    if(actionBusy || id===data.progress.step)return;
    const route=data.catalog.steps;
    const forward=route.findIndex(s=>s.id===id)>route.indexOf(step());
    stopAudio();
    if(!await action('navigate',{step:id})||!active||data.progress.step!==id)return;
    el('test-title').scrollIntoView({block:'start',behavior:'smooth'});
    if(station&&forward){
      pendingStationStep=id;
      startPendingStationScene();
    }
  }
  async function play(id) {
    if(!gameClipAllowed(id)){toast('Запись пока недоступна для текущих материалов.');return;}
    chatPlayer.stop('');
    if(data.clips.find(c=>c.id===id)?.recording_ready===false){toast('Новая запись ещё не подключена. Согласованный текст показан в сцене.');return;}
    if(scenePlayer.state.status==='waiting'){audio.pause();window.speechSynthesis?.cancel();}
    else stopAudio();
    if(station) {
      const clip=data.clips.find(c=>c.id===id);
      if(clip)await playChatSequence([{...clip,kind:'clip',clip:id,speaker:clip.role,url:'/api/audio/'+encodeURIComponent(id)}]);
      return;
    }
    speechPreview=null;playingClip=id;audio.src='/api/audio/'+encodeURIComponent(id);
    audio.hidden=false;el('test-clip-block').open=true;
    const c=data.clips.find(c=>c.id===id);
    el('test-audio-status').textContent = c ? `Сейчас: ${c.title}` : 'Запись';
    el('test-spoken').textContent=c?.text||'';
    try { await audio.play(); await action('listen',{clip:id}); }
    catch { el('test-audio-status').textContent='Браузер не начал воспроизведение. Нажми ▶ на плеере; текст реплики доступен ниже.'; }
  }
  async function previewSpeech(id) {
    chatPlayer.stop('');
    const beat=data.scenes[step().id].find(b=>b.id===id&&b.kind==='speech')||data.chat_speech?.[id];
    if(!beat||!beat.url||beat.recording_ready===false)return;
    if(scenePlayer.state.status==='waiting'){audio.pause();window.speechSynthesis?.cancel();}
    else stopAudio();
    if(station){await playChatSequence([{...beat,kind:'speech',speech:id}]);return;}
    speechPreview=id;playingClip=null;render();audio.src='/api/rehearsal/speech/'+encodeURIComponent(id);audio.hidden=false;el('test-clip-block').open=true;
    el('test-audio-status').textContent='Сейчас: '+beat.speaker+' · '+beat.title;
    try {await audio.play();}
    catch {el('test-audio-status').textContent='Нажми ▶ на плеере, чтобы прослушать реплику.';}
  }
  async function playChatSequence(sequence){
    if(!sequence.some(turn=>turn.kind!=='cue'&&turn.url))return;
    if(scenePlayer.state.status!=='waiting')scenePlayer.stop('');
    audio.pause();window.speechSynthesis?.cancel();
    chatSequence=sequence;speechPreview=null;playingClip=null;
    audio.hidden=false;el('test-clip-block').hidden=false;el('test-clip-block').open=true;
    await chatPlayer.run(station?nativeVoiceBeats(sequence):sequence);
  }
  async function ask(text, {prepared=false}={}) {
    if(asking) return;asking=true;el('test-ask').disabled=true;el('test-ask').textContent='Алиса отвечает…';
    syncStudyQuestions();
    const questionStep=data.progress.step;
    try {
      let result=await requestAPI('ask',{text});
      el('test-question').value='';
      data=await requestAPI('state');if(!active)return;render();
      while(result.waiting && result.job_id && active) {
        await new Promise(resolve=>setTimeout(resolve,1500));
        if(!active)break;
        result=await requestAPI('poll',{job_id:result.job_id});
        data=await requestAPI('state');if(active)render();
      }
      if(!active)return;
      const nativeHint = station && (result.sequence?.some(isParcelHint) || result.speech==='alice_pei_dossier');
      if(data.progress.step===questionStep && !result.waiting && (nativeHint || el('test-speak').checked || (prepared && result.sequence?.some(turn=>turn.kind==='speech'&&turn.recording_ready)))) {
        if(nativeHint && result.sequence) await playChatSequence(result.sequence);
        else if(nativeHint) await previewSpeech(result.speech);
        else if(prepared) {
          if(station&&result.document_recording)await previewOutput.play('/skill/'+result.document_recording);
          else if(result.sequence?.some(turn=>turn.clip==='A10'))await playChatSequence(result.sequence.filter(turn=>turn.kind==='cue'||turn.clip==='A10'));
          else if(result.sequence?.some(turn=>turn.kind==='speech'&&turn.recording_ready))await playChatSequence(result.sequence);
          else if(result.clip==='A10')await play('A10');
        }
        else if(station&&result.document_recording)await previewOutput.play('/skill/'+result.document_recording);
        else if(result.sequence)await playChatSequence(result.sequence);
        else if(result.speech) {if(data.chat_speech?.[result.speech]?.url)await previewSpeech(result.speech);}
        else if(result.clip) await play(result.clip);
        else if(!station&&!result.todo&&window.speechSynthesis) {if(scenePlayer.state.status==='waiting'){audio.pause();window.speechSynthesis.cancel();}else stopAudio();const utterance=new SpeechSynthesisUtterance(result.response.text);utterance.lang='ru-RU';const voice=speechSynthesis.getVoices().find(v=>v.lang.startsWith('ru'));if(voice)utterance.voice=voice;speechSynthesis.speak(utterance); }
      }
      el('test-messages').scrollTop=el('test-messages').scrollHeight;
    } catch(e) { toast(e.message); }
    finally { asking=false;el('test-ask').disabled=false;el('test-ask').textContent='Отправить';if(active)syncStudyQuestions(); }
  }
  function submitQuestion(prepared=false) {
    const text=el('test-question').value.trim();
    if(text)return ask(text,{prepared});
  }
  function sceneBeats(){
    const beats=data.scenes[step().id];
    if(!station)return beats;
    return nativeVoiceBeats(beats);
  }
  function startPendingStationScene() {
    if(!pendingStationStep||pendingStationStep!==data?.progress.step||!active||!questStation.connected)return;
    pendingStationStep=null;
    const actions=step().actions;
    if(actions.length&&actions.every(a=>data.progress.done.includes(a.id)))return;
    startScene(true);
  }
  function startScene(onEntry=false) {
    if(station&&!questStation.connected&&!openingCallAvailable()){toast('Сначала проверьте связь с Алисой.');return;}
    if(step().id==='fraud'&&!complaintReady()){syncSceneState(scenePlayer.state);return;}
    let beats=sceneBeats();
    if(onEntry){
      // Resume after confirmed actions, stopping at the first one still owed by the group.
      let start=0;
      for(let i=0;i<beats.length;i++){
        if(beats[i].kind!=='wait')continue;
        if(!data.progress.done.includes(beats[i].event))break;
        start=i+1;
      }
      beats=beats.slice(start);
    }
    if(beats.some(b=>b.kind==='speech'&&(b.recording_ready===false||!b.url))){syncSceneState(scenePlayer.state);return;}
    speechPreview=null;audio.pause();window.speechSynthesis?.cancel();
    if(station&&step().id==='arrival'&&data.progress.done.includes('kits')&&!data.progress.done.includes('dressed')){
      scenePlayer.runAfter(beats,'kits');
    }else{
      scenePlayer.run(beats);
    }
  }
  el('scene-run').addEventListener('click',()=>{pendingStationStep=null;startScene();});
  el('scene-stop').addEventListener('click',()=>scenePlayer.stop());
  el('test-play').addEventListener('click',()=>{if(speechPreview)return previewSpeech(speechPreview);const s=step();play(s.clip || playingClip);});
  function waitForArchiveParcel(){
    const beats=sceneBeats();
    const parcel=beats.findIndex(b=>b.kind==='wait'&&b.event==='case');
    if(parcel>=0)scenePlayer.run(beats.slice(parcel));
  }
  async function completeEvent(event) {
    if(actionBusy)return;
    const stepId=step().id, generation=scenePlayer.generation;
    const startsRecording=(stepId==='arrival'&&event==='kits')||(stepId==='theft'&&event==='archive_request')
      ||(!data.progress.done.includes(event)&&((stepId==='find8'&&event==='request_meeting')
          ||(station&&((stepId==='warehouse'&&event==='message10')||(stepId==='index'&&event==='index')))));
    const resume=startsRecording&&['idle','complete','error'].includes(scenePlayer.state.status);
    if(!await action('event',{event}))return;
    if(!active||step().id!==stepId||scenePlayer.generation!==generation)return;
    if(station&&event==='archive_request'&&data.archive_request_repeated){
      waitForArchiveParcel();
    } else if(stepId==='arrival'&&event==='dressed'){
      scenePlayer.complete(event);
      await navigate('theft');
    } else if(resume){audio.pause();window.speechSynthesis?.cancel();scenePlayer.runAfter(sceneBeats(),event);}
    else scenePlayer.complete(event);
  }
  el('scene-timeline').addEventListener('click',e=>{
    const event=e.target.closest('[data-event]');
    if(event&&!event.disabled){completeEvent(event.dataset.event);return;}
    const speech=e.target.closest('[data-speech]');if(speech&&!speech.disabled)previewSpeech(speech.dataset.speech);
  });
  audio.addEventListener('play',()=>{
    if(audio.paused)return;
    if(['playing','pausing'].includes(scenePlayer.state.status))scenePlayer.stop('');
    sceneAudio.pause();window.speechSynthesis?.cancel();
  });
  sceneAudio.addEventListener('play',()=>{if(!sceneAudio.paused){audio.pause();window.speechSynthesis?.cancel();}});
  audio.addEventListener('error',()=>{if(playingClip||speechPreview)el('test-audio-status').textContent='Запись не загрузилась. Проверь связь с приложением; текст остаётся доступным.';});
  el('test-route').addEventListener('click',e=>{const b=e.target.closest('[data-step]');if(b)navigate(b.dataset.step);});
  el('test-events').addEventListener('click',e=>{const b=e.target.closest('[data-event]');if(b&&!b.disabled)completeEvent(b.dataset.event);});
  el('test-previous').addEventListener('click',()=>{const a=data.catalog.steps,i=a.findIndex(s=>s.id===data.progress.step);if(i>0)navigate(a[i-1].id);});
  el('test-next').addEventListener('click',()=>{
    const a=data.catalog.steps,i=a.findIndex(s=>s.id===data.progress.step);
    if(i<a.length-1)navigate(a[i+1].id);
  });
  document.querySelector('.test-tabs').addEventListener('click',e=>{const b=e.target.closest('[data-test-tab]');if(b)showPanel(b.dataset.testTab);});
  el('rehearsal').addEventListener('click',e=>{
    const b=e.target.closest('[data-document]');if(b){const id=b.dataset.document,d=data.catalog.documents[id];el('document-title').textContent=d.title;el('document-source').textContent=(d.source==='cards'?'Карточки участниц 6.1':'Раздатка 6.2')+' · стр. '+d.page;el('document-error').hidden=true;el('document-image').src='/api/'+gamePath+'/handout/'+id;el('document-image').alt=d.title;el('document-dialog').showModal();}
    const sound=e.target.closest('[data-chat-audio]');if(sound)play(sound.dataset.chatAudio);
    const speech=e.target.closest('[data-chat-speech]');if(speech)previewSpeech(speech.dataset.chatSpeech);
    const optional=e.target.closest('[data-chat-action]');if(optional)completeEvent(optional.dataset.chatAction);
    const request=e.target.closest('[data-chat-request]');if(request)action('request',{request:request.dataset.chatRequest}).then(ok=>{if(ok)toast(['shipment','observation','warehouse','check_pei','check_hua','check_qi','expertise'].includes(request.dataset.chatRequest)?data.progress.chat.at(-1).text:request.dataset.chatRequest==='archive_sample'?'Запрос отправлен. Найдите конверт по ответу канцелярии.':'Документы добавлены в раздатку.');});
  });
  el('document-image').addEventListener('error',()=>el('document-error').hidden=false);
  el('document-close').addEventListener('click',()=>el('document-dialog').close());
  el('document-dialog').addEventListener('click',e=>{if(e.target===el('document-dialog'))el('document-dialog').close();});
  el('test-request-list').addEventListener('click',async e=>{const b=e.target.closest('[data-request]');if(b && await action('request',{request:b.dataset.request})){showPanel('collection');toast(['shipment','observation','warehouse','check_pei','check_hua','check_qi','expertise'].includes(b.dataset.request)?data.progress.chat.at(-1).text:b.dataset.request==='archive_sample'?'Запрос отправлен. Найдите конверт по ответу канцелярии.':b.dataset.request==='workshop'&&data.progress.done.includes('request:workshop_register')&&!data.progress.opened.includes('workshop')?'Запрос отправлен. Найдите конверт по подсказке информатора.':'Документы добавлены в раздатку.');}});
  el('test-interviews').addEventListener('click',async e=>{if(e.target.closest('[data-workshop-register]')){await action('request',{request:'workshop'});return;}const check=e.target.closest('[data-interview-check]');if(check){await action('request',{request:check.dataset.interviewCheck});return;}const b=e.target.closest('[data-interview]');if(b)play(b.dataset.interview);const d=e.target.closest('[data-early-dossier]');if(d){if(d.dataset.earlyDossier==='hua')await ask('Где досье Хуа Чэна?');else if(d.dataset.earlyDossier==='pei')await ask('Где досье Пэй Мина?');else await action('dossier',{document:d.dataset.earlyDossier});}});
  el('test-chat-form').addEventListener('submit',e=>{e.preventDefault();return submitQuestion();});
  el('test-study-question-list').addEventListener('click',e=>{
    const button=e.target.closest('[data-study-question]');
    if(!button||button.disabled||asking||actionBusy||!studyReady())return;
    const question=(data.study_questions||[]).find(q=>q.id===button.dataset.studyQuestion);
    if(!question)return;
    el('test-question').value=question.question;
    return submitQuestion(true);
  });
  el('test-question').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();el('test-chat-form').requestSubmit();}});
  window.addEventListener('scroll',fitChat,{passive:true});
  window.addEventListener('resize',fitChat,{passive:true});
  el('test-poll').addEventListener('click',()=>ask('Ответ готов?'));
  el('test-note-form').addEventListener('submit',async e=>{e.preventDefault();if(await action('note',{text:el('test-note').value})){el('test-note').value='';toast('Замечание сохранено.');}});
  el('test-export-notes').addEventListener('click',async()=>{const text=data.progress.notes.map(n=>`${stepTitle(n.step)}\n${n.text}`).join('\n\n');try{await navigator.clipboard.writeText(text);toast('Замечания скопированы.');}catch{toast('Не удалось скопировать. Можно выделить текст замечаний вручную.');}});
  el('test-reset').addEventListener('click',()=>el('reset-dialog').showModal());
  el('reset-cancel').addEventListener('click',()=>el('reset-dialog').close());
  el('reset-confirm').addEventListener('click',async()=>{stopAudio();if(await action('reset')){el('reset-dialog').close();showPanel('collection');toast(station?'Можно начинать новую игру.':'Новый тест начат.');}});
  if(station){
    document.body.classList.add('station-mode');
    document.querySelector('.rehearsal-layout').inert=true;
    el('station-read').addEventListener('click',()=>scenePlayer.complete(el('station-read').dataset.event));
    el('station-connection').hidden=false;
    el('station-actions').append(el('station-continue'),el('scene-run'),el('scene-stop'));
    el('playback-mode-label').textContent='ВЕЧЕР С УЧАСТНИЦАМИ';
    el('playback-mode-title').textContent='Игра через навык Алисы';
    el('scene-help').textContent='После проверки связи нажмите «Начать игру». Станция откроет навык, и Алиса начнёт вступление. Вопросы задавайте вслух.';
    el('connection-note').textContent='Пульт запускает сценарий «Квест Софи». В Яндекс Диалогах у навыка должен быть указан адрес обработчика из настроек пульта.';
    el('test-reset').textContent='Начать игру заново';
    el('reset-dialog').querySelector('h2').textContent='Начать игру заново?';
    el('reset-dialog').querySelector('p').textContent='Сбросится прогресс этого вечера, включая документы и чат.';
    el('reset-cancel').textContent='Продолжить игру';
    el('reset-confirm').textContent='Сбросить игру';
    el('test-speak').parentElement.lastChild.textContent=' Воспроизводить готовые записи ответов на Станции';
    el('test-speak').checked=true;
    el('station-settings').hidden=true;
    let checking=false, lastVoiceRequest=0;
    const checkButton=el('station-check');
    function showConnection(r){
      questStation.connected=r.connected===true;
      canCallOpening=r.can_call_opening===true;
      const gameLayout=document.querySelector('.rehearsal-layout');
      if(gameLayout)gameLayout.inert=!questStation.connected;
      checkButton.hidden=r.checking===undefined||questStation.connected;
      checkButton.disabled=!!r.checking;
      checkButton.textContent=r.checking?'Ждём ответа Станции…':'Проверить связь с Алисой';
      el('station-status').textContent=r.connected?'Навык «Небесная канцелярия» на связи. Вопросы можно задавать Станции вслух.':
        r.checking?'Вызываем навык на Станции. Дождитесь ответа Алисы.':
        r.message||(data&&canConfirmOpening()?'Когда все готовы, нажмите «Дальше». Пульт проверит связь с Алисой.':openingCallAvailable()?'Когда будете готовы, нажмите «Начать игру». Алиса прервёт музыку и начнёт вступление на Станции.':'Включите Станцию, подключите её к Wi-Fi и нажмите «Проверить связь с Алисой».');
      if(data)syncSceneState(scenePlayer.state);
    }
    async function applyConnection(r){
      const generation=pendingOpeningConfirmation;
      if(!r.checking)pendingOpeningConfirmation=null;
      showConnection(r);
      if(r.connected&&generation!==null&&active&&generation===scenePlayer.generation&&canConfirmOpening()){
        await completeEvent('dressed');
      }
    }
    let startingCheck=false, checkVersion=0;
    async function checkConnection(){
      if(startingCheck)return;
      startingCheck=true;
      checkVersion++;
      showConnection({checking:true});
      try{await applyConnection(await api('skill/check',{}));}
      catch(error){await applyConnection({checking:false,message:'Не удалось проверить связь. Проверьте интернет на телефоне и повторите попытку. '+error.message});}
      finally{startingCheck=false;}
    }
    checkButton.addEventListener('click',checkConnection);
    el('station-continue').addEventListener('click',async()=>{
      if(!active||!canConfirmOpening()||actionBusy||pendingOpeningConfirmation!==null)return;
      pendingOpeningConfirmation=scenePlayer.generation;
      syncSceneState(scenePlayer.state);
      await checkConnection();
    });
    async function checkOutput(){
      if(checking||startingCheck)return;
      checking=true;
      const version=checkVersion;
      try{
        const r=await api('skill/readiness');
        if(version!==checkVersion)return;
        await applyConnection(r);
        if(active && data && !actionBusy && r.last_request>lastVoiceRequest){
          const before=data;
          const updated=await requestAPI('state');
          if(actionBusy||data!==before)return;
          data=updated;
          lastVoiceRequest=r.last_request;
          if(active){
            render();
            if(before.progress.step==='theft'&&data.progress.step==='theft'&&
                !before.progress.done.includes('archive_request')&&data.progress.done.includes('archive_request')){
              waitForArchiveParcel();
            }
          }
        }
        startPendingStationScene();
        if(active&&data)syncSceneState(scenePlayer.state);
      }catch(error){if(version===checkVersion)await applyConnection({checking:false,message:'Не удалось связаться с пультом. Проверьте интернет на телефоне и повторите проверку.'});}
      finally{checking=false;}
    }
    window.addEventListener('pagehide',()=>{sceneOutput.release();previewOutput.release();});
    window.addEventListener('DOMContentLoaded',async()=>{await chooseMode('station');await checkOutput();});
    setInterval(checkOutput,3500);
  }
  window.rehearsal={async open(){active=true;try{data=await requestAPI('state');if(active)render();}catch(e){toast(e.message);}},close(){active=false;stopAudio();openedStep=null;}};
})();
