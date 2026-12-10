/* Последовательная сцена: локальная речь → запись → ожидание действия. */
class QuestScenePlayer {
  constructor(audio, callbacks) {
    this.audio = audio;
    this.callbacks = callbacks;
    this.generation = 0;
    this.state = {status:'idle', beat:null, message:''};
    this.cancelPending = null;
    this.waiting = null;
  }
  update(status, beat, message) {
    this.state = {status, beat:beat?.id || null, message};
    this.callbacks.onChange(this.state);
  }
  stop(message='Сцена остановлена. Её можно воспроизвести заново.') {
    this.generation++;
    this.callbacks.output?.stop();
    this.audio.pause();
    const cancel = this.cancelPending;
    this.cancelPending = null;
    this.waiting = null;
    if(cancel)cancel();
    this.update('idle', null, message);
  }
  complete(event) {
    if(this.waiting?.event===event) {
      const resolve=this.waiting.resolve;
      this.waiting=null;
      this.cancelPending=null;
      resolve();
    }
  }
  runAfter(beats, event) {
    const index=beats.findIndex(beat=>beat.kind==='wait'&&beat.event===event);
    if(index>=0)return this.run(beats.slice(index+1));
  }
  async delay(beat) {
    const duration=beat.duration_ms;
    if(!Number.isFinite(duration)||duration<0)throw Error('Не задана длительность автоматической паузы.');
    this.update('pausing',beat,'Пауза '+(duration/1000)+' сек. Следующая запись начнётся автоматически.');
    await new Promise(resolve=>{
      const finish=()=>{clearTimeout(timer);if(this.cancelPending===finish)this.cancelPending=null;resolve();};
      const timer=setTimeout(finish,duration);
      this.cancelPending=finish;
    });
  }
  async media(beat, generation) {
    if(beat.kind==='clip'&&this.callbacks.allowClip&&!this.callbacks.allowClip(beat.id))throw Error('Сначала получите сведения об этом собеседнике.');
    if(beat.recording_ready===false||!beat.url)throw Error('Для этой новой реплики ещё нет записи. Текст остаётся на экране.');
    if (this.callbacks.output) {
      await this.callbacks.output.play(beat.url);
      if (generation === this.generation) {
        for(const id of beat.clipIds || (beat.kind === 'clip' ? [beat.id] : [])) await this.callbacks.onClip(id);
      }
      return;
    }
    this.audio.src=beat.url;
    let cleanup;
    const ended = new Promise((resolve,reject)=> {
      cleanup=()=>{this.audio.removeEventListener('ended',end);this.audio.removeEventListener('error',error);if(this.cancelPending===cancel)this.cancelPending=null;};
      const end=()=>{cleanup();resolve();};
      const error=()=>{cleanup();reject(Error('Запись не загрузилась. Текст остаётся на экране. Можно остановить сцену и попробовать снова.'));};
      const cancel=()=>{cleanup();resolve();};
      this.cancelPending=cancel;
      this.audio.addEventListener('ended',end);
      this.audio.addEventListener('error',error);
    });
    try { await Promise.all([this.audio.play(),ended]); }
    catch(error) { cleanup();if(generation!==this.generation)return;throw Error('Не удалось воспроизвести звук. Текст остаётся на экране; можно запустить сцену снова.'); }
    if(generation===this.generation && beat.kind==='clip')await this.callbacks.onClip(beat.id);
  }
  async run(beats) {
    this.stop('');
    const generation=this.generation;
    try {
      for(const beat of beats) {
        if(generation!==this.generation)return;
        if(beat.kind==='cue')continue;
        if(beat.kind==='pause') {
          await this.delay(beat);
        } else if(beat.kind==='wait') {
          if(this.callbacks.isDone(beat.event))continue;
          this.update('waiting',beat,'Теперь: '+beat.text+'. Нажми соответствующую кнопку действия ниже.');
          await new Promise(resolve=>{this.waiting={event:beat.event,resolve};this.cancelPending=resolve;});
        } else {
          this.update('playing',beat,'Сейчас: '+beat.speaker);
          await this.media(beat,generation);
        }
      }
      if(generation===this.generation)this.update('complete',null,'Сцена завершена. Переходи дальше, когда все готовы.');
    } catch(error) {
      if(generation===this.generation)this.update('error',null,error.message);
    }
  }
}
window.QuestScenePlayer=QuestScenePlayer;
