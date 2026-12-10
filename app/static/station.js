// Each player owns its playback ID, so closing a preview cannot stop a scene.
class StationPlayback {
  static tail = Promise.resolve();
  static command(fn) {
    const next = StationPlayback.tail.then(fn);
    StationPlayback.tail = next.catch(() => {});
    return next;
  }
  constructor() {
    this.current = null;
  }
  stop() {
    const id = this.current;
    if (!id) return;
    this.current = null;
    StationPlayback.command(() => api('bluetooth/stop', {id}));
  }
  async play(url) {
    this.stop();
    const id = questUUID();
    this.current = id;
    const start = StationPlayback.command(() => this.current === id ? api('bluetooth/play', {id, url}) : null);
    let status;
    try {
      let answer = await start;
      while (this.current === id && answer?.status === 'playing') {
        await new Promise(resolve => setTimeout(resolve, 200));
        if (this.current !== id) return;
        answer = await api('bluetooth/status/' + id);
      }
      status = answer?.status;
      if (this.current === id && status !== 'ended') {
        throw Error(status === 'disconnected' ? 'Станция отключилась. Подключи её по Bluetooth и запусти реплику снова.' : 'Воспроизведение на Станции прервалось.');
      }
    } finally {
      if (this.current === id) {
        if (!status) this.stop();
        this.current = null;
      }
    }
  }
  release() {
    if (this.current) {
      fetch('/api/bluetooth/stop', {method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:this.current}), keepalive:true}).catch(() => {});
    }
  }
}

const questStation = {
  connected:false,
  async refresh() {
    const status = document.getElementById('station-status');
    const choice = document.getElementById('station-output-choice');
    const select = document.getElementById('station-output');
    try {
      const output = await api('bluetooth/outputs');
      this.connected = output.connected;
      document.getElementById('station-settings').hidden = output.connected;
      status.textContent = output.connected ? 'Звук пойдёт на «' + output.selected.name + '» по Bluetooth.'
        : 'Скажи Станции Мини 3 Про «Алиса, включи Bluetooth» и подключи её в настройках Bluetooth на Mac.';
      const options = JSON.stringify(output.devices);
      if (select.dataset.devices !== options) {
        select.replaceChildren(...output.devices.map(d => new Option(d.name, d.uid)));
        select.dataset.devices = options;
        if (output.connected) select.value = output.selected.uid;
      }
      choice.hidden = output.devices.length === 0 || (output.connected && output.devices.length === 1);
    } catch (error) {
      this.connected = false;
      choice.hidden = true;
      status.textContent = error.message;
    }
  }
};

// Yandex delivers each queued response when a participant opens or addresses the skill.
class SkillPlayback {
  static tail = Promise.resolve();
  constructor({autoLaunch = false} = {}) {
    this.autoLaunch = autoLaunch;
  }
  static command(fn) {
    const next = SkillPlayback.tail.then(fn);
    SkillPlayback.tail = next.catch(() => {});
    return next;
  }
  stop() {
    const id = this.current;
    this.current = null;
    if (id) SkillPlayback.command(() => api('skill/stop', {id}));
  }
  release() {
    if(this.current) fetch('/api/skill/stop',{method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:this.current}),keepalive:true}).catch(()=>{});
  }
  async play(url) {
    this.stop();
    const id = questUUID();
    const keys = url.split('/').pop().split('+');
    this.current = id;
    try {
      let result = await SkillPlayback.command(() => this.current === id ? api('skill/queue',{id,keys,auto_launch:this.autoLaunch}):null);
      while(this.current===id && result?.status==='queued'){
        await new Promise(resolve=>setTimeout(resolve,700));
        if(this.current!==id)return;
        result=await api('skill/status/'+id);
      }
      if(this.current===id&&result?.status!=='delivered')throw Error(result?.error || 'Передача сцены остановлена.');
    } catch(error) {
      if(this.current===id)this.stop();
      throw error;
    } finally {
      if(this.current===id)this.current=null;
    }
  }
}

function nativeVoiceBeats(beats) {
  const result = [];
  let group = [];
  function flush(){
    if(!group.length)return;
    const keys=group.map(b=>b.kind==='pause'?'pause:'+b.duration_ms:b.id);
    result.push({...group[0],kind:'speech',recording_ready:true,
      speaker:'Передача через навык',url:'/skill/'+keys.join('+'),
      clipIds:group.filter(b=>b.kind==='clip').map(b=>b.id)});
    group=[];
  }
  for(const b of beats){
    const alice=b.id.startsWith('alice_');
    if(alice||b.kind==='clip'||['herald_opening','chancellery_reply','chancellery_sample_reply','informant_butterfly','informant_complaint_parcel','informant_workshop_full','informant_trade_documents','informant_trade_hide','informant_trade_repeat'].includes(b.id)||b.kind==='pause'){
      group.push(b);
    }else if(b.kind==='wait'){
      flush();result.push(b);
    }else if(b.kind==='speech'||b.recording_ready===false){
      flush();const id='read:'+b.id;result.push({...b,id,kind:'wait',event:id,text:'прочитайте реплику: '+b.text});
    }
  }
  flush();
  return result;
}
