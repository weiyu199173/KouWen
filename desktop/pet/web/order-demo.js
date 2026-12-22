'use strict';

// Only this page's synthetic list is measurable. No access to the shared track.
function createOrderDemo(key, validClock) {
  const get = id => document.getElementById(id);
  const panel = get('demo'), list = get('orders'), result = get('candidate');
  let layout = 0, point = null, pending, expiry;
  let seenSeq=0;
  const publisher=typeof createOrderPreviewPublisher==='function' ?
    createOrderPreviewPublisher(key,()=>panel.open&&validClock()&&
      document.hasFocus()&&document.visibilityState==='visible',()=>seenSeq,
      ()=>discardScope('本页已撤下候选，'+moveAgain)) : null;

  // Host publishes only the six built-in IDs. A replacement dataset may
  // reuse geometry slots and still be valid for a page-local read.
  const builtInIds = ['A-017','B-025','C-031','D-048','E-052','F-063'];
  const originals = new WeakMap(Array.from(list.children, row =>
    [row, {slot:row.dataset.row, text:row.textContent}]));
  function sameBuiltin(row) {
    const initial = originals.get(row);
    const codes = row.textContent.match(/[A-Z]+-[0-9]+/g);
    return initial && initial.slot === row.dataset.row && initial.text === row.textContent &&
      codes?.length === 1 && codes[0] === builtInIds[Number(initial.slot)-1];
  }
  const pointLifetime = 10000;
  let waiting = null, terminalOnly = null, newestSpeech = 0;
  let previewRevision = 0, pendingPreviewRevision = null;
  let scopeSince = Infinity, lastProbeAt = null;
  const terminalMessage = cue => cue === 'cancel' ? '已取消试指，旧候选已清除' :
    cue === 'reject' ? '已排除原指向，'+moveAgain :
    cue === 'clarify' ? '不确定你指的是哪条，请只指向一条订单' : null;
  function cancel() {
    publisher?.invalidate();
    waiting = terminalOnly = pendingPreviewRevision = null;
    pending?.abort();
    pending = null;
    for (const row of list.children) row.classList.remove('hit');
  }
  const moveAgain = '请移到订单上重新指示';
  const layoutChanged = '订单布局或内容已变化，'+moveAgain;
  const hitChanged = '指向位置已被覆盖或订单已变动，'+moveAgain;
  const clockLost = '本机连接或时钟不可用，恢复后'+moveAgain;
  function clear(reason = moveAgain) {
    layout++;
    cancel();
    clearTimeout(expiry);
    point = null;
    const message = panel.open ? reason : '';
    if (result.textContent !== message) result.textContent = message;
  }

  function discardScope(reason) {
    scopeSince = performance.now();
    lastProbeAt = null;
    clear(reason);
  }

  function geometryChanged() {
    // Initial observer notifications and repeated layout events have no pointer
    // to invalidate. Keep any more specific reason already on screen.
    if (point || pending || terminalOnly) discardScope(layoutChanged);
  }

  function measure() {
    // The scrollport and the rows use viewport CSS pixels. Clip off-screen
    // parts before converting to fractions, including when CSS zoom changes.
    const box = list.getBoundingClientRect();
    const width = list.clientWidth * box.width / list.offsetWidth;
    const height = list.clientHeight * box.height / list.offsetHeight;
    if (!(width > 0 && height > 0)) return null;
    const rows = [];
    const clip = v => Math.min(1, Math.max(0, v));
    for (const row of list.children) {
      const style = getComputedStyle(row);
      if (row.hidden || style.visibility !== 'visible' || Number(style.opacity) === 0) continue;
      const r = row.getBoundingClientRect();
      const l = clip((r.left-box.left)/width), t = clip((r.top-box.top)/height);
      const right = clip((r.right-box.left)/width), b = clip((r.bottom-box.top)/height);
      if (l < right && t < b) rows.push([Number(row.dataset.row), l, t, right, b]);
    }
    return {left:box.left, top:box.top, width, height, rows};
  }
  function rowAt(x, y) {
    const target = document.elementFromPoint(x, y);
    return Array.from(list.children).find(row => row.contains(target)) ?? null;
  }

  function current(p) {
    return panel.open && document.visibilityState === 'visible' && document.hasFocus() && validClock() &&
      p === point && performance.now() - p.time < pointLifetime &&
      JSON.stringify(measure()) === p.geometry;
  }

  list.addEventListener('pointermove', e => {
    if (!panel.open || !e.isTrusted || e.pointerType !== 'mouse') return;
    if (!document.hasFocus() || document.visibilityState !== 'visible') return discardScope('观察页失去焦点，'+moveAgain);
    if (!validClock()) return clear(clockLost);
    clear();
    const box = measure();
    if (!box) return;
    const x = (e.clientX-box.left)/box.width, y = (e.clientY-box.top)/box.height;
    if (!(x >= 0 && x < 1 && y >= 0 && y < 1)) return;
    point = {time:performance.now(), geometry:JSON.stringify(box),
             clientX:e.clientX, clientY:e.clientY, row:rowAt(e.clientX, e.clientY),
             payload:{layout, x, y, rows:box.rows}};
    result.textContent = '按 P 核对，或保持指针不动并说话';
    expiry = setTimeout(() => clear('指向已超过 10 秒，'+moveAgain), pointLifetime);
  });
  async function probe(label) {
    cancel();
    const p = point;
    if (!validClock()) return clear(clockLost);
    if (!p) return; // Keep the last invalidation reason until a fresh pointer sample.
    if (!current(p)) return clear('指向或页面位置已失效，'+moveAgain);
    if (rowAt(p.clientX, p.clientY) !== p.row) return discardScope(hitChanged);
    lastProbeAt = performance.now();
    result.textContent = '正在核对…';
    const job = pending = new AbortController();
    const timer = setTimeout(() => {
      if (pending === job) clear('本机核对超时，'+moveAgain);
    }, 1500);
    try {
      const approved=publisher?.prepare(p.payload,job.signal);
      const shared=approved&&await approved;
      if (pending !== job) return;
      let data=shared?.data;
      if(!shared){
        const response = await fetch('/api/order-demo', {
          method:'POST', signal:job.signal,
          headers:{'Content-Type':'application/json', 'X-Xukong-Key':key},
          body:JSON.stringify(p.payload)
        });
        if (!response.ok) throw Error();
        data=await response.json();
      }
      if (pending !== job) return;
      if (!current(p) || data.layout !== layout) return clear('核对时的指向与当前页面不一致，'+moveAgain);
      const hits = Array.from(list.children).filter(row => data.ids.includes(Number(row.dataset.row)));
      const row = rowAt(p.clientX, p.clientY);
      // Geometry alone cannot tell whether a page-owned panel is now on top.
      // A changed hit also cannot promote the new row without a new sample.
      if (row !== p.row || (hits.length && !hits.includes(row))) return discardScope(hitChanged);
      if (shared && hits.length === 1) {
        if (sameBuiltin(hits[0])) {
          // The Host may already know about a correction the observer has not polled.
          // Do not paint this local hit on a stale prepare or rejected commit.
          const accepted = await shared.commit();
          if (pending !== job) return;
          if (!accepted) return clear('同步凭据已失效，'+moveAgain);
          const sourceCurrent=()=>current(p)&&rowAt(p.clientX,p.clientY)===p.row&&sameBuiltin(hits[0]);
          if (!sourceCurrent()) return discardScope(hitChanged);
          if (!shared.confirmSource(builtInIds[Number(hits[0].dataset.row)-1],sourceCurrent))
            return clear('同步凭据已失效，'+moveAgain);
        } else publisher.invalidate();
      }
      for (const row of hits) row.classList.add('hit');
      const names = hits.map(row => row.textContent.trim()).join('、');
      result.textContent = label + ' · ' + (hits.length === 1 ? '候选：' + names + '（指向位置只命中这一行，未确认）' :
        hits.length ? '指向位置有多个候选，请重新指示：' + names : '未命中订单，请重新指示');
    } catch {
      if (pending === job) clear('未取得本机核对结果，'+moveAgain);
    } finally {
      clearTimeout(timer);
      if (pending === job) pending = null;
    }
  }
  function preview(event) {
    if (!panel.open || !Number.isSafeInteger(event.revision) ||
        event.revision <= Math.max(newestSpeech, previewRevision)) return;
    previewRevision = event.revision;
    // Preserve the original sample and expiry for endpoint validation only.
    // Do not allow an earlier response or final to re-paint the row.
    cancel();
    if (point) {
      pendingPreviewRevision = event.revision;
      result.textContent = '临时转写中，等待整句识别';
    }
  }
  function discardPreview(event) {
    if (!panel.open || event.kind !== 'preview_discarded' || pendingPreviewRevision === null ||
        event.revision !== pendingPreviewRevision) return;
    discardScope('本次指令过长，已丢弃，'+moveAgain);
  }
  function speech(event, bounds) {
    if (!panel.open || !Number.isSafeInteger(event.revision) || event.revision <= newestSpeech || event.revision < previewRevision) return;
    newestSpeech = event.revision;
    terminalOnly = null;
    const timed = validClock() && bounds && Number.isFinite(bounds.early) &&
      Number.isFinite(bounds.late) && bounds.early <= bounds.late &&
      event.kind === 'speech' && Number.isSafeInteger(event.observedUs) &&
      Number.isSafeInteger(event.lastVoicedUs) && Number.isSafeInteger(event.receivedUs) &&
      event.observedUs < event.lastVoicedUs && event.lastVoicedUs <= event.receivedUs;
    if (!point) {
      // A fresh wake may clear the old pointer before the next sentence.
      // Retain no target: allow only its contiguous, timed terminal cue.
      if (timed && document.visibilityState === 'visible' && document.hasFocus() &&
          lastProbeAt !== null && bounds.early > Math.max(lastProbeAt, scopeSince) &&
          bounds.late - lastProbeAt < pointLifetime && Number.isSafeInteger(event.seq)) {
        terminalOnly = {revision: event.revision, seq: event.seq};
      }
      return;
    }
    if (!timed || bounds.early <= point.time || bounds.late - point.time > 2000)
      return clear('语音时刻与这次指向无法核对，'+moveAgain);
    cancel();
    waiting = event.revision;
    result.textContent = '等待整句识别，未确认目标';
  }
  function final(event) {
    if (!panel.open) return;
    const message = event.kind === 'decoded' ? terminalMessage(event.orderCue) : null;
    if (!point && terminalOnly && terminalOnly.revision === event.revision) {
      const previous = terminalOnly;
      terminalOnly = null;
      if (message && event.kind === 'decoded' && event.seq === previous.seq + 1 &&
          validClock() && document.visibilityState === 'visible' && document.hasFocus() &&
          lastProbeAt !== null && performance.now() - lastProbeAt < pointLifetime) {
        lastProbeAt = null;
        clear(message);
      }
      return;
    }
    if (!point || waiting === null || waiting !== event.revision) return;
    waiting = null;
    if (message) {
      lastProbeAt = null;
      return clear(message);
    }
    if (event.orderCue === 'unknown') return clear('指代不明确，'+moveAgain);
    if (event.kind !== 'decoded' || event.orderCue !== 'select')
      return clear('请在明确唤醒后重新指向订单并说「选这条」');
    probe('语句 ' + event.revision);
  }
  window.addEventListener('keydown', e => {
    if (panel.open && e.isTrusted && !e.repeat && !e.ctrlKey && !e.metaKey &&
        !e.altKey && !e.shiftKey && e.code === 'KeyP') probe('手动核对');
  });
  for (const kind of ['pointerleave', 'pointercancel']) list.addEventListener(kind, () => clear('指针已离开或中断，'+moveAgain));
  for (const kind of ['scroll','resize']) window.addEventListener(kind, geometryChanged, true);
  function stopSharing(discardDraft=false){publisher?.disable(true,discardDraft===true);}
  function observeScope(scope,started,plan,draftAvailable){
    publisher?.enableDraft(draftAvailable);
    if(publisher?.observeScope(scope,started))discardScope('本机已停止同步，'+moveAgain);
    publisher?.observePlan(plan,started);
  }
  for (const kind of ['blur','pagehide']) window.addEventListener(kind, () => {
    stopSharing();discardScope('观察页失去焦点，'+moveAgain);
  }, true);
  document.addEventListener('visibilitychange', () => {
    if(document.visibilityState!=='visible')stopSharing();
    discardScope('观察页可见状态已变化，'+moveAgain);
  });
  panel.ontoggle = () => {
    if(!panel.open)stopSharing();
    discardScope(validClock() ? moveAgain : clockLost);
  };
  get('reorder').onclick = () => { discardScope(layoutChanged); list.prepend(list.children[1]); };
  get('cards').onclick = e => {
    discardScope(layoutChanged);
    e.currentTarget.setAttribute('aria-pressed', String(list.classList.toggle('cards')));
  };
  new MutationObserver(geometryChanged).observe(list, {
    childList:true, subtree:true, characterData:true,
    attributes:true, attributeFilter:['data-row', 'hidden', 'style']
  });
  const resize = new ResizeObserver(geometryChanged);
  resize.observe(list);
  for (const row of list.children) resize.observe(row);
  function consumeEvent(e, bounds) {
    if (!Number.isSafeInteger(e.seq) || e.seq <= seenSeq) return;
    // A final can start a prepare here. Never acknowledge later events in the same poll batch.
    seenSeq = e.seq;
    if (e.source !== 'voice') return;
    if (e.kind === 'preview') preview(e);
    else if (e.kind === 'preview_discarded') discardPreview(e);
    else if (e.kind === 'speech' || e.kind === 'untimed') speech(e, bounds);
    else if (e.kind === 'decoded' || e.kind === 'empty') final(e);
  }
  return {consumeEvent, preview, discardPreview, speech, final, stopSharing, observeScope,
    clockChanged: () => {stopSharing();discardScope('本机时钟已重新校准，'+moveAgain);},
    disconnected: () => {stopSharing();discardScope(clockLost);}};
}
