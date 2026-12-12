/* Карточки, содержимое каждого пакета и состояние «у кого что на руках». */
window.QuestRehearsalMaterials = (() => {
  const esc = escapeHTML;
  const handoutPath = window.location?.pathname === '/station' ? '/api/station/handout/' : '/api/rehearsal/handout/';
  function gameText(text,chapter) {
    return chapter===1?text:String(text||'').replace(/^(Св[ёе]рток)\s+\d+\.\d+\s*/iu,'$1 ');
  }
  function icon(kind) {
    const shapes = {
      fabric:'<path d="M27 9l13 8 13-8 18 15-12 12-8-6v31H29V30l-8 6L9 24z"/><path d="M32 14l18 28M49 15L34 35M27 42h27"/>',
      thread:'<path d="M8 36c16-25 18 22 34 0s24 18 30-4"/><circle cx="27" cy="36" r="4"/><circle cx="51" cy="32" r="4"/>',
      stamp:'<rect x="8" y="17" width="19" height="32" rx="2"/><rect x="31" y="17" width="19" height="32" rx="2"/><rect x="54" y="17" width="19" height="32" rx="2"/><circle cx="17" cy="32" r="6"/><circle cx="40" cy="32" r="6"/><circle cx="63" cy="32" r="6"/>',
      folder:'<path d="M9 18h25l7 7h30v35H9z"/><path d="M17 35h42M17 43h35M17 51h28"/>',
      fan:'<path d="M40 59L8 25a42 42 0 0 1 64 0z"/><path d="M40 59L21 17M40 59V10M40 59L60 18"/>',
      light:'<path d="M25 24h30l-5 35H30zM21 12h38v12H21zM32 7L27 1M48 7l5-6M16 17H5M64 17h11"/><path d="M40 59v8"/>',
      bookmark:'<path d="M27 8h27v54L40 50 27 62z"/><path d="M34 20h13M34 28h13"/>',
      butterfly:'<path d="M40 36C8 1 2 34 28 40 2 51 25 68 40 39c15 29 38 12 12 1 26-6 20-39-12-4z"/><path d="M40 29v19M38 28l-6-8M42 28l6-8"/>',
      butterfly17:'<path d="M40 36C8 1 2 34 28 40 2 51 25 68 40 39c15 29 38 12 12 1 26-6 20-39-12-4z"/><text x="54" y="62" font-size="15" fill="currentColor" stroke="none">17</text>',
      coloring_book:'<path d="M40 20Q26 12 9 16v40q17-4 31 4 14-8 31-4V16q-17-4-31 4zm0 0v40"/><path d="M16 27q9-1 17 3m14 0q8-4 17-3"/>',
      key:'<circle cx="25" cy="27" r="13"/><path d="M35 36l26 25M49 50l8-8M56 57l8-8"/>',
      jewel:'<path d="M22 59L53 21M31 65L62 27"/><path d="M44 22c-20-12-12-29 0-15 12-14 20 3 0 15z"/>',
      lantern:'<path d="M24 15h32v42H24zM30 8h20M30 64h20M40 8v-5M40 64v6"/><path d="M31 16c-9 12-9 28 0 40M49 16c9 12 9 28 0 40"/>',
      accessories:'<path d="M11 44h23l7-10 7 10h23M18 44a10 10 0 1 0 17 0M47 44a10 10 0 1 0 17 0M24 22l8-13 9 13 9-13 9 13z"/>',
      wrapped:'<rect x="12" y="23" width="56" height="37" rx="2"/><path d="M8 19h64v10H8zM40 19v41M40 19c-27-2-23-22-10-15l10 15c27-2 23-22 10-15z"/>',
    };
    return `<svg viewBox="0 0 80 74" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">${shapes[kind]||shapes.wrapped}</svg>`;
  }
  function props(ids, data) {
    return ids.length ? `<div class="physical-items">${ids.map(id=>{const item=data.catalog.items[id];return `<div class="physical-item kind-${item.kind}">${icon(item.kind)}<span>${esc(item.title)}</span></div>`;}).join('')}</div>` : '';
  }
  function papers(ids, data, compact=false) {
    return ids.length ? `<div class="${compact?'inventory-papers':'document-grid'}">${ids.map(id=>`<button class="document-card" data-document="${id}"><img src="${handoutPath}${id}" alt="${esc(data.catalog.documents[id].title)}" loading="lazy"><span>${esc(data.catalog.documents[id].title)}</span></button>`).join('')}</div>` : '';
  }
  function participants(data) {
    const opened=data.progress.done.includes('kits');
    return `<h3>Четыре участницы · что у каждой в свёртке</h3><p class="field-help">Это содержимое начальных свёртков в крафте. Личные конверты открываются сразу при знакомстве с наборами. Архивная запись о свитке выдаётся отдельно по запросу Кати. Реквизит показан условно; документы и карточки — настоящие материалы игры.</p><div class="participant-grid">${data.catalog.participants.map(p=>`<article class="participant-card"><div class="participant-heading"><button class="portrait-button" data-document="${p.portrait}" aria-label="Карточка ${esc(p.name)}"><img src="${handoutPath}${p.portrait}" alt="${esc(p.name)}"></button><div><p class="eyebrow">${opened?'СВЁРТОК ПОЛУЧЕН':'НАЧАЛЬНЫЙ СВЁРТОК'}</p><h3>${esc(p.name)}</h3><p>${esc(p.role)}</p><p class="package-label">${esc(p.package_label)}</p><button class="quiet" data-document="${p.role_document}">Прочитать карточку роли</button></div></div>${p.why?`<div class="artifact-origin"><strong>Почему этот набор у тебя</strong><p>${esc(p.why)}</p></div>`:''}${p.correction?`<p class="material-correction">${esc(p.correction)}</p>`:''}${props(p.items,data)}<div class="sealed-envelope"><strong>Личные материалы</strong><p>${esc(p.sealed_label)}</p></div><p class="participant-use">${esc(p.use)}</p>${opened?papers(p.documents,data):'<p class="field-help">Карточка, оборот с ролью и памятка появятся здесь после «Все получили свои свёртки».</p>'}${p.preparation?`<details class="participant-prep"><summary>Ведущей · как подготовить</summary><p>${esc(p.preparation)}</p></details>`:''}</article>`).join('')}</div>`;
  }
  function deliveries(step, data) {
    const batches=step.actions.filter(a=>data.progress.done.includes(a.id)).flatMap(a=>data.catalog.deliveries[a.id]||[]);
    const studying=step.id==='find1'&&data.progress.done.includes('find1');
    if(studying)batches.unshift(...(data.catalog.deliveries.find1||[]));
    const readEnvelope=step.id==='find7'&&data.progress.done.includes('open_moon_envelope');
    if(readEnvelope)batches.unshift(...data.catalog.deliveries.open_moon_envelope);
    for(const receipt of data.progress.receipts.filter(r=>r.step===step.id)) {
      if(receipt.event==='find_workshop_register'){batches.push({title:'Конверт 3.4 · реестр мастерской',recipient:'Вся группа',documents:receipt.documents,items:[],place:'Конверт за рыжим диваном'});continue;}
      if(receipt.event==='find_he_check'){batches.push({title:'Конверт 3.7 · счёт и проверка Хэ Сюаня',recipient:'Вся группа',documents:receipt.documents,items:[],place:'Конверт на холодильнике'});continue;}
      if(receipt.request==='workshop_register')continue;
      if(receipt.request==='he_check')continue;
      if(receipt.event==='find_trade_documents'){batches.push({title:'Конверт 5.2 (Торговая книга и объявление о предзаказе)',recipient:'Вся группа',documents:receipt.documents,items:[],place:'Конверт за картиной в большой комнате'});continue;}
      if(receipt.event){batches.push(...(data.catalog.deliveries[receipt.event]||[]));continue;}
      if(['trade','shipment','observation','warehouse'].includes(receipt.request)&&!receipt.documents.length)continue;
      if(receipt.request==='archive_sample'&&step.actions.some(a=>a.id==='archive_sample'&&data.progress.done.includes(a.id)))continue;
      const request=data.catalog.requests.find(r=>r.id===receipt.request);
      const envelopeNumber={check_pei:'2.3',check_hua:'3.8',expertise:'3.9',check_qi:'6.7'}[request.id];
      batches.push({title:request.label,game_title:envelopeNumber?`Конверт ${envelopeNumber} · ${request.label}`:(request.game_label||request.game_title||request.display_label||request.label),recipient:request.id==='expertise'?'Элиза → вся группа':'Вся группа',documents:receipt.documents,items:[],place:data.catalog.deliveries['find_'+request.id]?.[0]?.place||receipt.place||(envelopeNumber?'Коробка доставки информатора':receipt.new_documents.length?'Получено по конкретному запросу':'Уже было на руках · повторно не выдаём')});
    }
    if(!batches.length)return '';
    return `<h3>${studying||readEnvelope?'Материалы для изучения':'Что получили на этом этапе'}</h3>${batches.map(d=>{
      return `<article class="delivery-package"><div class="delivery-heading"><span class="package-symbol">✉</span><div><p class="eyebrow">${esc(d.place)}</p><h3>${esc(gameText(step.chapter===1?d.title:(d.game_title||d.game_label||d.title),step.chapter))}</h3><p><strong>Получает:</strong> ${esc(d.recipient)}</p></div></div>${props(d.items,data)}${d.documents.length?'<p class="field-help">Игровые материалы · нажми на лист, чтобы прочитать крупно</p>':''}${papers(d.documents,data)}</article>`;
    }).join('')}${studying&&data.progress.opened.includes('archive_pass')?`<h3>Пропуска для сравнения</h3>${papers(['false_pass','archive_pass'].filter(id=>data.progress.opened.includes(id)),data)}`:''}`;
  }
  function inventory(data) {
    return `<details class="holdings" open><summary>Сейчас на руках · у кого что есть</summary><div class="holdings-grid">${data.inventory.participants.map(p=>`<article class="holding-person"><div class="holding-name"><img src="${handoutPath}${p.portrait}" alt=""><strong>${esc(p.name)}</strong></div>${p.received?`${props(p.items,data)}${papers(p.documents,data,true)}${p.sealed.length?'<p class="sealed-count">Личный конверт ещё закрыт</p>':''}`:'<p class="muted">Начальный свёрток ещё не открыт.</p>'}</article>`).join('')}</div><div class="holding-shared"><h3>Общие улики и материалы группы · ${data.inventory.shared.documents.length}</h3>${props(data.inventory.shared.items,data)}${papers(data.inventory.shared.documents,data,true)||'<p class="muted">Пока не получены.</p>'}</div></details>`;
  }
  return {participants, deliveries, inventory, gameText};
})();
