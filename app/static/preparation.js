/* Отдельный просмотр подготовки: только GET, без обращения к прогрессу. */
(() => {
  const el=id=>document.getElementById(id);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  let data;
  const anchor=number=>'parcel-'+number.replace('.','-');
  function papers(ids){
    return ids.length?`<div class="packing-papers">${ids.map(id=>{const d=data.documents[id]||data.artifacts[id];return `<button class="packing-paper" type="button" data-paper="${esc(id)}" aria-label="Открыть крупно: ${esc(d.title)}"><img src="${esc(d.image_url)}" alt="${esc(d.title)}" loading="lazy"><strong>${esc(d.title)}</strong><small>${esc(d.source_title)} · стр. ${d.page}<br>${esc(d.part)}</small>${d.note?`<small class="paper-note">${esc(d.note)}</small>`:''}</button>`;}).join('')}</div>`:'';
  }
  function group(value){
    return `<section class="packing-group"><h3>${esc(value.title)}</h3>${value.recipient?`<p class="muted">Получает: ${esc(value.recipient)}</p>`:''}${value.place?`<p class="muted">${esc(value.place)}</p>`:''}${value.items.length?`<ul class="packing-items">${value.items.map(item=>`<li>${esc(item.title)}</li>`).join('')}</ul>`:''}${papers(value.documents)}${papers(value.artifacts||[])}${!value.documents.length?'<p class="packing-empty">Бумажных вложений в этой части нет.</p>':''}</section>`;
  }
  function render(){
    el('packing-sources').innerHTML=data.sources.map(s=>`<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)} · исходный PDF ↗</a>`).join('');
    el('packing-nav').innerHTML=data.packages.map(p=>`<a href="#${anchor(p.label)}" aria-label="К свёртку ${esc(p.label)}">${esc(p.label)}</a>`).join('')+(data.separate_deliveries.length?'<a href="#separate-papers">Справочные материалы</a>':'');
    el('packing-packages').innerHTML=data.packages.map(p=>`<article id="${anchor(p.label)}" class="packing-package"><p class="eyebrow">ГЛАВА ${p.chapter}</p><h2>${esc(p.display_label)}</h2><p class="packing-title">${esc(p.title)}</p><dl class="packing-facts"><div><dt>Где подготовить</dt><dd>${esc(p.place)}</dd></div><div><dt>Когда выдать или открыть</dt><dd>${esc(p.access)}</dd></div></dl>${p.assembly_note?`<p class="packing-note">${esc(p.assembly_note)}</p>`:''}${p.status?`<p class="packing-status-note">${esc(p.status)}</p>`:''}${p.groups.map(group).join('')}</article>`).join('');
    el('packing-separate-list').innerHTML=[...data.separate_deliveries,...(data.request_copies||[])].map(group).join('');
    el('separate-papers').hidden=!data.separate_deliveries.length;
    el('packing-status').hidden=true;
  }
  function openDocument(id){
    const d=data?.documents[id]||data?.artifacts[id];if(!d)return;
    el('packing-document-title').textContent=d.title;
    el('packing-document-source').textContent=`${d.source_title} · стр. ${d.page} · ${d.part}`;
    el('packing-document-note').textContent=d.note;el('packing-document-note').hidden=!d.note;
    el('packing-document-pdf').href=d.pdf_url;
    el('packing-image-error').hidden=true;
    el('packing-document-image').src=d.image_url;el('packing-document-image').alt=d.title;
    el('packing-viewer').showModal();
  }
  document.addEventListener('click',event=>{const button=event.target.closest('[data-paper]');if(button)openDocument(button.dataset.paper);});
  el('packing-close').addEventListener('click',()=>el('packing-viewer').close());
  el('packing-viewer').addEventListener('click',event=>{if(event.target===el('packing-viewer'))el('packing-viewer').close();});
  el('packing-document-image').addEventListener('error',()=>el('packing-image-error').hidden=false);
  fetch('/api/preparation',{credentials:'same-origin'}).then(async response=>{
    if(!response.ok)throw Error(response.status===401?'Войди в пульт игры, затем вернись к подготовке.':'Не удалось загрузить подготовку. Обнови страницу.');
    data=await response.json();render();
  }).catch(error=>{el('packing-status').textContent=error.message;});
})();
