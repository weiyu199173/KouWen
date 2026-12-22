'use strict';
const el = id => document.getElementById(id);
const fragment = location.hash.slice(1);
history.replaceState(null, '', location.pathname);
if (/^[\w-]{43}$/.test(fragment)) sessionStorage.setItem('local-session-key', fragment);
const key = sessionStorage.getItem('local-session-key');
const labels = {
  calculator:'计算器待授权', editor_draft:'编辑器待授权', approved:'授权通过', denied:'未开始即取消',
  opened:'已打开', target:'已定位', invoked:'已调用控件', submitted:'已提交', readback:'已读回',
  stop_requested:'已请求停止', late_callback:'停止期间收到回调', stopped:'确认停止',
  verified:'已核实', unverified:'结果未核实', unavailable:'不可用', start_failed:'启动失败',
  preview:'临时转写中', preview_discarded:'临时转写已丢弃', speech:'语音起点估计', untimed:'语音时钟不可用', decoded:'转写返回', empty:'空转写'
};
const phases = {idle:'暂无任务', pending:'待授权', acting:'执行中', stopping:'停止中', done:'完成',
                error:'失败', paused:'已停止', cancelled:'已取消', incomplete:'记录不完整'};
const live = el('live'), anchor = el('anchor');
const ctx = live.getContext('2d', {willReadFrequently:true});
let session = null, clock = null, lastSeq = -1, voiceCapture = null;
const validClock = (now = performance.now()) =>
  clock !== null && now >= clock.syncedAt && now - clock.syncedAt < 1500;

// The host samples during this request, not necessarily at its midpoint.
// Widen for the local timer resolutions; this is not a microphone-error bound.
function clockSample(nowUs, before, after) {
  if (!Number.isSafeInteger(nowUs) || nowUs < 0 ||
      !Number.isFinite(before) || !Number.isFinite(after) ||
      after < before || after - before > 200) throw Error();
  const host = nowUs / 1000;
  return {lower:host - after - 1, upper:host - before + 1, hostUs:nowUs, syncedAt:after};
}

function onsetBounds(e) {
  if (!validClock() || e.kind !== 'speech' || !Number.isSafeInteger(e.observedUs) ||
      !Number.isSafeInteger(e.receivedUs) || e.observedUs < 0 ||
      e.observedUs > e.receivedUs || e.receivedUs > clock.hostUs) return null;
  const stamp = e.observedUs / 1000;
  return {early:stamp - clock.upper, late:stamp - clock.lower};
}
const clear = canvas => { canvas.width = 1; canvas.height = 1; };

// A capture number identifies only the lifetime of one selected video track.
// No window titles, global pointer listeners or coordinates leave this page.
let captureNumber = 0;
// At most one outstanding browser compression across observation sessions.
let imageEncode = null;
const mode = el('mode');
const supportsSurface = typeof CaptureController === 'function' &&
  'oncapturedmousechange' in CaptureController.prototype;
if (supportsSurface) {
  mode.options[1].disabled = false;
  mode.options[1].textContent = '共享窗口（实验）';
}
mode.onchange = () => {
  el('guide').textContent = mode.value === 'surface'
    ? '在共享窗口内移动鼠标，停稳后两秒内说话。仅显示浏览器报告的原始坐标，部分系统可能没有事件。'
    : '在当前窗口预览图上移动鼠标，停稳后两秒内开始说话。只标记语音开始时的位置，不会点击原窗口。';
};

function resetAnchor(message) {
  clear(anchor);
  el('location').textContent = '等待指示';
  el('span').textContent = '';
  el('match').textContent = message;
  el('voice-decision').textContent = '';
}

function resetGeometry(s, video, gapReason = 'geometry') {
  // Even a resize that rounds to the same preview dimensions invalidates
  // all outstanding matches, including an in-flight image decode.
  s.generation++;
  s.width = video.videoWidth;
  s.height = video.videoHeight;
  s.geometrySince = performance.now();
  const coverage = s.coverage;
  if (coverage && (coverage.lastAt !== null || gapReason !== 'geometry')) {
    coverage.gapDetectedAt ??= s.geometrySince;
    coverage.gapReason = gapReason;
    showCoverage(s, s.geometrySince);
  }
  retireImageEncode(s);
  s.samples.length = s.points.length = 0;
  s.previous = s.anchorAt = s.voiceHint = s.latest = null;
  el('pointer').textContent = '等待指示';
  clear(live);
  resetAnchor('等待可对齐的语音段');
}

const scopeSelect = el('scope');
if (scopeSelect) scopeSelect.onchange = () => {
  el('start').textContent = scopeSelect.value === 'supervised' ? '授权整屏并启动语音操作' :
    scopeSelect.value === 'monitor' ? '选择整屏' : '选择窗口';
};
async function supervise(s, action) {
  const response = await fetch('/api/command', {
    method:'POST', headers:{'X-Xukong-Key':key,'Content-Type':'application/json'},
    keepalive:action==='stop', signal:AbortSignal.timeout(1500),
    body:JSON.stringify({kind:'supervised',action,owner:s.owner,
      revision:action==='start'?s.voiceRevision-1:s.voiceRevision})
  });
  // A stop ACK confirms the Host received the stop; it does not certify
  // microphone release or the final state of a task already submitted.
  return response.ok && (action !== 'stop' || (await response.json())?.ok === true);
}
async function beginVoice(s) {
  const r = await fetch('/api/state', {headers:{'X-Xukong-Key':key},signal:AbortSignal.timeout(1500)});
  const voice = r.ok && (await r.json()).voice;
  if (session !== s || !voice?.available || voice.active || !Number.isSafeInteger(voice.captureRevision))
    return false;
  s.owner = crypto.randomUUID().replaceAll('-','');
  s.voiceRevision = voice.captureRevision + 1;
  if (!await supervise(s,'start')) return false;
  if (session !== s) {
    await supervise(s,'stop');
    return false;
  }
  s.pulsing = true;
  return supervise(s,'pulse');
}

function isLiveTrack(track, display) {
  try {
    return track?.readyState === 'live' && track.enabled !== false && !track.muted &&
      track.getSettings().displaySurface === display;
  } catch {
    return false;
  }
}

// Frame callbacks need not run after a native size change or source loss.
// Check again before using existing evidence, not just when collecting it.
function syncSource(s) {
  if (!s || session !== s || !s.stream) return false;
  if (!isLiveTrack(s.track,s.display)) {
    stop('观察中断，已清空');
    return false;
  }
  const {video} = s;
  if (s.width !== video.videoWidth || s.height !== video.videoHeight) resetGeometry(s, video);
  return s.width > 0 && s.height > 0;
}

// Only a pixel sample with fresh browser presentation metadata is accepted.
// Times are monotonic and page-local, not native capture or wall-clock times.
const COVERAGE_INTERVAL_MS = 400; // Same tolerance as the local voice/frame matcher.
function sampleIsFresh(s, ts, now) {
  const c = s.coverage;
  return Number.isFinite(ts) && ts >= Math.max(s.started, s.geometrySince) &&
    ts <= now && now - ts <= COVERAGE_INTERVAL_MS &&
    (c.lastAt === null || ts > c.lastAt) &&
    (c.gapDetectedAt === null || ts >= c.gapDetectedAt);
}

function coverageUnknown(s, now) {
  const c = s.coverage;
  return !!c && (c.gapDetectedAt !== null ||
    now - (c.lastAt ?? s.started) > COVERAGE_INTERVAL_MS);
}

function showCoverage(s, now) {
  const c = s?.coverage;
  if (session !== s || !c) return;
  if (coverageUnknown(s, now)) c.gapDetectedAt ??= now;
  const sec = ms => (ms / 1000).toFixed(2);
  const status = c.gapDetectedAt !== null
    ? (c.gapReason === 'geometry' ? '采样缺口：画面几何可能已变化，等待新的参考帧。' :
      c.gapReason === 'sample' ? '采样缺口：读取画面失败，等待新的参考帧。' :
      '采样缺口：超过 400 ms 未获得有效样本。') + ' 不能判断期间有无事件。'
    : c.lastKind ?? '等待首帧，尚无采样依据。';
  const history = c.lastGap === null ? '' :
    ' 本轮已恢复的缺口 ' + c.gapCount + ' 段；最近未核实区间 ' +
    sec(c.lastGap[0]) + '–' + sec(c.lastGap[1]) + ' 秒（相对共享开始），未补查。';
  const out = el('coverage');
  if (out && out.textContent !== status + history) out.textContent = status + history;
}

function recordCoverage(s, ts, shown, kind, recovered) {
  const c = s.coverage;
  if (recovered) {
    c.lastGap = [(c.lastAt ?? s.started) - s.started, ts - s.started];
    c.gapCount++;
  }
  c.lastKind = c.lastAt === null ? '首帧已采样' :
    recovered ? '已恢复采样，不跨缺口判断有无变化' : kind;
  c.lastAt = ts;
  c.gapDetectedAt = c.gapReason = null;
  showCoverage(s, shown);
}

function positionText(p) {
  return p.surface ? '源窗口 (' + p.x + ', ' + p.y + ')' :
    '预览图 · 横向 ' + Math.floor(p.x*100) + '% · 纵向 ' + Math.floor(p.y*100) + '%';
}

function remember(s, position) {
  if (!validClock() || !syncSource(s)) return;
  const frame = s.samples.at(-1);
  if (!s.previous || !frame) return;
  const ts = performance.now();
  if (coverageUnknown(s, ts)) return;
  s.points.push({ts, position, imageRevision:frame.imageRevision});
  while (s.points.length > 512 || ts - s.points[0].ts > 10000) s.points.shift();
  el('pointer').textContent = position ? positionText(position) : '指针已离开';
  refreshVoiceHint(s);
}

function previewPoint(e) {
  const s = session;
  if (!s || s.surface || !e.isTrusted || e.pointerType !== 'mouse') return;
  const box = live.getBoundingClientRect();
  // object-fit:contain centers the actual picture inside a 16:9 canvas box.
  const scale = Math.min(box.width/live.width, box.height/live.height);
  const x = (e.clientX - box.left - box.width/2)/(scale*live.width) + .5;
  const y = (e.clientY - box.top - box.height/2)/(scale*live.height) + .5;
  remember(s, x >= 0 && x < 1 && y >= 0 && y < 1 ? {x,y} : null);
}
live.addEventListener('pointermove', previewPoint);
function leavePreview() {
  const s = session;
  if (s && !s.surface && s.points.at(-1)?.position) remember(s, null);
}
for (const kind of ['pointerleave','pointercancel']) live.addEventListener(kind, leavePreview);
for (const kind of ['blur','scroll','resize']) window.addEventListener(kind, leavePreview);

function mark(image, point) {
  const c = anchor.getContext('2d');
  c.drawImage(image, 0, 0);
  if (!point || point.surface) return;
  c.beginPath();
  c.arc(point.x*image.width, point.y*image.height, Math.max(4, image.width*.024), 0, 2*Math.PI);
  c.strokeStyle = '#10111d';
  c.lineWidth = 5;
  c.stroke();
  c.strokeStyle = '#93edce';
  c.lineWidth = 2;
  c.stroke();
}

// A stop ACK does not certify device release. While this exact takeover
// remains selected, briefly read the existing Host voice snapshot.
const TAKEOVER_RELEASE_MS = 2500;
let takeoverVoice = null;
async function checkTakeoverRelease() {
  const pending = takeoverVoice;
  if (!pending) return;
  const finish = text => {
    if (takeoverVoice !== pending || session || captureNumber !== pending.number) return;
    takeoverVoice = null;
    el('takeover-receipt').textContent = text;
  };
  const unknown = '宿主已接收停止请求；麦克风关闭未确认，请在桌宠或系统核对。任务结果另行核对。';
  const remaining = pending.until - performance.now();
  if (remaining <= 0) return finish(unknown);
  try {
    const response = await fetch('/api/state', {headers:{'X-Xukong-Key':key},
                                              signal:AbortSignal.timeout(Math.ceil(Math.min(remaining, 700)))});
    const voice = response.ok && (await response.json()).voice;
    if (!voice || voice.available !== true || performance.now() >= pending.until ||
        !Number.isSafeInteger(voice.captureRevision)) return finish(unknown);
    const step = voice.captureRevision - pending.voiceRevision;
    // Stop may advance the control revision once; worker teardown advances
    // it once more. A newer capture's closed state is never this receipt.
    if ((step === 1 || step === 2) && voice.active === false &&
        voice.stage === 'off' && voice.hint === '麦克风已关闭。')
      return finish('宿主确认本次麦克风已关闭；任务结果请在桌宠核对。');
    if ((step === 0 || step === 1) && voice.active === false && voice.stage === 'releasing')
      return; // still draining; the next ordinary poll may find its receipt
    return finish(unknown);
  } catch {
    finish(unknown);
  }
}

function stop(reason, manual=false) {
  orderDemo?.stopSharing?.(manual);
  const old = session;
  showCoverage(old, performance.now());
  session = null;
  if (scopeSelect) scopeSelect.disabled = false;
  if (old?.owner) {
    const receipt = el('takeover-receipt');
    const visible = () => !session && captureNumber === old.number;
    const accepted = '宿主已接收停止请求；等待本次麦克风关闭确认。任务结果请在桌宠核对。';
    const unknown = '宿主未确认停止请求；请在桌宠接管并核对麦克风和任务状态。';
    if (manual && receipt) receipt.textContent = '停止请求已发出，等待宿主确认。';
    const feedback = ok => {
      if (!visible()) return;
      if (manual && receipt) {
        receipt.textContent = ok ? accepted : unknown;
        if (ok) takeoverVoice = {number:old.number, voiceRevision:old.voiceRevision,
                                 until:performance.now() + TAKEOVER_RELEASE_MS};
      }
      else if (!ok) el('status').textContent = '画面已清空，请在桌宠核对关麦与任务状态';
    };
    supervise(old,'stop').then(feedback, () => feedback(false));
  }
  const coverage = el('coverage');
  if (coverage) coverage.textContent = old?.coverage?.gapDetectedAt != null
    ? '观察已结束；未核实的末段不能按零事件结算。' : '未在采样';
  if (old) {
    retireImageEncode(old);
    old.samples.length = old.points.length = 0;
    old.previous = old.voiceHint = old.latest = old.anchorAt = null;
    if (old.controller) old.controller.oncapturedmousechange = null;
  }
  live.classList.remove('pointing');
  mode.disabled = false;
  el('pointer').textContent = '未记录指针';
  if (old?.stream) {
    old.stream.getTracks().forEach(t => t.stop());
    old.video.onresize = null;
    if (old.track) old.track.onended = old.track.onmute = null;
    old.video.srcObject = null;
  }
  clear(live);
  resetAnchor('等待可对齐的语音段');
  el('stats').textContent = '无保留画面';
  el('status').textContent = reason;
  el('stop').disabled = true;
  el('start').disabled = !validClock();
}

function retireImageEncode(s) {
  s.pendingImage = null; // Metadata only; pixels are already in the live canvas.
  s.imageAnchor = s.previous = null;
  if (imageEncode?.owner === s) imageEncode.owner = null;
}

function discardImage(s, revision) {
  for (const f of s.samples) {
    if (f.imageRevision === revision && !f.blob) f.discarded = true;
  }
}

function imageStats(s) {
  const frame = s.samples.at(-1);
  const state = frame?.blob ? ' · 最新画面 ' + Math.ceil(frame.blob.size / 1024) + ' KB' :
    frame?.discarded ? ' · 最新画面未保留' : ' · 最新画面待压缩';
  el('stats').textContent = '采样 ' + s.count + ' 帧 · 关键帧 ' + s.keys + state;
}

function imageAfterRevocation(s, f) {
  return (s.surface ? f.ts : f.shown) > (s.evidenceAfter ?? -Infinity);
}

function samePixels(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

function encodeNewest(s, pixels) {
  if (imageEncode || !s?.pendingImage || !syncSource(s)) return;
  const frame = s.pendingImage;
  if (!frame) return; // syncSource may have reset the geometry.
  s.pendingImage = null;
  const now = performance.now();
  if (!validClock(now) || coverageUnknown(s, now) || frame !== s.samples.at(-1) ||
      !imageAfterRevocation(s, frame) || now - frame.shown > COVERAGE_INTERVAL_MS) {
    discardImage(s, frame.imageRevision);
    return imageStats(s);
  }
  // Keep exactly one RGBA comparison buffer per share, for this encode.
  // When draining after a callback, the latest accepted draw is still live.
  try { s.previous = pixels ?? ctx.getImageData(0, 0, live.width, live.height).data; }
  catch { return stop('无法读取待压缩画面，已停止'); }
  s.imageAnchor = frame;
  const job = imageEncode = {owner:s, generation:s.generation, source:frame.encodedFrom};
  function finish(blob) {
    if (imageEncode !== job) return;
    imageEncode = null;
    const owner = job.owner;
    job.owner = null;
    if (syncSource(owner) && owner.generation === job.generation) {
      const doneAt = performance.now();
      const matching = owner.samples.filter(f => !f.discarded && f.encodedFrom === job.source &&
        doneAt - f.ts <= 10000 && imageAfterRevocation(owner, f));
      if (matching.length && validClock(doneAt)) {
        if (!blob) return stop('压缩失败，已停止');
        for (const f of matching) f.blob = blob;
        refreshVoiceHint(owner);
        imageStats(owner);
      }
    }
    encodeNewest(session);
  }
  // HTML toBlob snapshots the bitmap at invocation, before asynchronous
  // serialization. The pending frame is always the last draw on this canvas.
  try { live.toBlob(finish, 'image/webp', .78); }
  catch { finish(null); }
}

function sample(s, now, metadata) {
  if (s !== session) return;
  const {video} = s;
  if (!validClock()) return stop('观察中断，已清空');
  const ready = syncSource(s);
  if (s !== session) return;
  video.requestVideoFrameCallback((t, m) => sample(s, t, m));
  const ts = metadata?.presentationTime;
  if (!ready || (s.samples.length && now - s.last < 180) ||
      !sampleIsFresh(s, ts, performance.now())) {
    showCoverage(s, performance.now());
    return;
  }
  const generation = s.generation;
  const scale = Math.min(1, 640 / video.videoWidth, 360 / video.videoHeight);
  const w = Math.max(1, Math.round(video.videoWidth * scale));
  const h = Math.max(1, Math.round(video.videoHeight * scale));
  if (w !== live.width || h !== live.height) {
    live.width = w; live.height = h; s.imageAnchor = s.previous = null;
  }
  const previousFrame = s.samples.at(-1);
  const anchor = s.imageAnchor;
  let shown, pixels, before;
  try {
    // The previous accepted draw is still on the live canvas. Compare it
    // transiently if it is not already the single retained RGBA buffer.
    if (previousFrame && !previousFrame.discarded) {
      before = anchor && previousFrame.encodedFrom === anchor.encodedFrom
        ? s.previous : ctx.getImageData(0, 0, w, h).data;
    }
    ctx.drawImage(video, 0, 0, w, h);
    shown = performance.now();
    pixels = ctx.getImageData(0, 0, w, h).data;
  } catch {
    // Do not let a partial draw be pointed to as the last valid image.
    if (syncSource(s) && generation === s.generation) resetGeometry(s, video, 'sample');
    return;
  }
  const sampled = performance.now();
  if (!syncSource(s) || generation !== s.generation) return;
  if (!sampleIsFresh(s, ts, sampled)) return resetGeometry(s, video, 'cadence');
  s.last = now;
  // Compare only within one uninterrupted sampling interval. A recovered
  // frame is a new reference revision even if its pixels match the old one.
  const c = s.coverage;
  const recovered = c.gapDetectedAt !== null || ts - (c.lastAt ?? s.started) > COVERAGE_INTERVAL_MS;
  const baseline = recovered || !before || !previousFrame || previousFrame.discarded ||
    !imageAfterRevocation(s, previousFrame);
  const changed = baseline || !samePixels(before, pixels);
  before = null;
  // An A→B→A return must get a fresh observation revision. It can reuse
  // only this session's exact encoding bytes, not the previous timestamps.
  const freshAnchor = !baseline && changed && anchor && s.samples.includes(anchor) &&
    sampled - anchor.ts <= 10000 && imageAfterRevocation(s, anchor) &&
    (anchor.blob || (imageEncode?.owner === s && imageEncode.source === anchor.encodedFrom)) &&
    samePixels(s.previous, pixels);
  const reference = changed ? (freshAnchor ? anchor : null) : previousFrame;
  // The live canvas already shows this frame. Register it before encoding so
  // a pending image is a gap in evidence, not permission to fall back to A.
  const imageRevision = changed ? ++s.imageRevision : previousFrame.imageRevision;
  const frame = {ts, shown, imageRevision, encodedFrom:reference?.encodedFrom ?? imageRevision,
    blob:reference?.blob ?? null};
  s.samples.push(frame);
  recordCoverage(s, ts, sampled, baseline ? '已采样新参考帧' :
    changed ? '采样检测到变化' : '新采样未检出变化', recovered);
  while (s.samples.length > 64 || ts - s.samples[0].ts > 10000) s.samples.shift();
  ++s.count;
  if (changed) ++s.keys;
  if (s.imageAnchor && !s.samples.includes(s.imageAnchor)) s.imageAnchor = s.previous = null;
  if (s.pendingImage && s.pendingImage.imageRevision !== imageRevision)
    discardImage(s, s.pendingImage.imageRevision);
  // An exact repeat can share its in-flight revision. Anything else replaces
  // the queued metadata; its predecessor remains an explicit evidence gap.
  const alreadyEncoding = imageEncode?.owner === s && imageEncode.source === frame.encodedFrom;
  s.pendingImage = !frame.blob && !alreadyEncoding ? frame : null;
  refreshVoiceHint(s);
  imageStats(s);
  encodeNewest(s, pixels);
}

el('start').onclick = async e => {
  if (!e.isTrusted || !validClock() || session) return;
  const s = session = {video:document.createElement('video'), last:-Infinity, count:0, keys:0, samples:[],
    number:++captureNumber, generation:0, imageRevision:0, points:[], surface:mode.value === 'surface'};
  takeoverVoice = null;
  const priorReceipt = el('takeover-receipt');
  if (priorReceipt) priorReceipt.textContent = '';
  s.supervised = scopeSelect?.value === 'supervised';
  s.display = s.supervised || scopeSelect?.value === 'monitor' ? 'monitor' : 'window';
  if (scopeSelect) scopeSelect.disabled = true;
  mode.disabled = true;
  el('start').disabled = true;
  el('stop').disabled = false;
  el('status').textContent = s.display === 'monitor' ? '请选择一块完整屏幕，切窗无需再次授权' : '请选择单个窗口，整屏和标签页会被拒绝';
  try {
    if (s.surface) {
      if (!supportsSurface) return stop('浏览器无法提供源窗口坐标');
      s.controller = new CaptureController();
      s.controller.oncapturedmousechange = event => {
        if (!event.isTrusted) return;
        const {surfaceX:x, surfaceY:y} = event;
        const valid = Number.isInteger(x) && Number.isInteger(y) && x >= 0 && y >= 0;
        remember(s, valid ? {x, y, surface:true} : null);
      };
    }
    const stream = await navigator.mediaDevices.getDisplayMedia({
      ...(s.controller ? {controller:s.controller} : {}),
      video:{displaySurface:s.display, frameRate:{ideal:5}}, audio:false,
      monitorTypeSurfaces:s.display==='monitor'?'include':'exclude', surfaceSwitching:'exclude', selfBrowserSurface:'exclude'
    });
    if (session !== s) return stream.getTracks().forEach(t => t.stop());
    s.stream = stream;
    s.started = performance.now();
    s.track = stream.getVideoTracks()[0];
    if (!isLiveTrack(s.track,s.display)) return stop(s.display==='monitor'?'未选择完整屏幕，已停止':'仅支持可用的单个窗口，已停止');
    const revoke = () => { if (session === s) stop('共享已中断，已清空'); };
    s.track.onended = s.track.onmute = revoke;
    s.coverage = {lastAt:null, lastKind:null, gapDetectedAt:null, gapReason:null, gapCount:0, lastGap:null};
    showCoverage(s, performance.now());
    s.video.onresize = () => {
      const generation = s.generation;
      syncSource(s);
      // This event may be queued across a size round trip. Even if the
      // current dimensions match, we did not observe the whole transition.
      if (session === s && s.generation === generation) resetGeometry(s, s.video);
    };
    s.video.muted = true;
    s.video.srcObject = stream;
    s.video.requestVideoFrameCallback((t,m) => sample(s,t,m));
    await s.video.play();
    if (s !== session) return;
    if (!isLiveTrack(s.track,s.display)) return stop('观察中断，已清空');
    if (s.supervised) {
      const ok = await beginVoice(s);
      if (session !== s) return;
      if (!ok) return stop('请先配置本机语音并关闭已有录音');
    }
    live.classList.toggle('pointing', !s.surface);
    el('status').textContent = (s.supervised?'整屏监督中 · 请留意操作，Esc 接管 · ':'正在观察 · 共享 ') + s.number + ' · 仅本页内存';
  } catch {
    if (session === s) stop('未获得可用的窗口画面');
  }
};
el('stop').onclick = () => stop('本页共享已停止，画面已清空。', true);
window.addEventListener('keydown', e => {
  if (session && e.key === 'Escape') stop('本页共享已停止，画面已清空。', true);
});
window.addEventListener('pagehide', () => stop(session?.stream ? '本页共享已停止' : '本页未共享屏幕'));

// Describe evidence changes, never infer a selected control from stillness.
function spanEvidence(s, event, onset, observed, candidate, point, latestOnset = onset) {
  if (!Number.isSafeInteger(event.lastVoicedUs) || event.lastVoicedUs <= event.observedUs ||
      event.lastVoicedUs > event.receivedUs) return null;
  const duration = (event.lastVoicedUs - event.observedUs) / 1000;
  // Count changes that could have fallen anywhere in the uncertain interval.
  const end = latestOnset + duration;
  const notes = [];
  let last = observed(candidate), gap = false, changed = false, pendingFrame = false, droppedFrame = false;
  for (const frame of s.samples) {
    const t = observed(frame);
    if (t <= onset || t > end) continue;
    gap ||= t - last > 400;
    last = t;
    if (frame.blob) changed ||= frame.imageRevision !== candidate.imageRevision || frame.blob !== candidate.blob;
    else if (frame.discarded) droppedFrame = true;
    else pendingFrame = true;
  }
  if (gap || end - last > 400) notes.push('画面采样有缺口');
  if (pendingFrame) notes.push('画面尚未就绪');
  if (droppedFrame) notes.push('有采样未保留');
  if (changed) notes.push('画面有变化');
  if (!point) notes.push('起点缺少指针');
  else if (s.points.some(p => p.ts > onset && p.ts <= end &&
           (!p.position || p.position.x !== point.x || p.position.y !== point.y))) {
    notes.push('指针移动或离开');
  }
  return {duration, notes};
}

function formatSpan(span) {
  if (!span) return '仅有起点，无法核对句中变化';
  const {duration, notes} = span;
  return '首尾有声帧相隔约 ' + Math.round(duration) + ' ms · ' +
    (notes.length ? notes.join('、') + '，请核对目标' : '采样中未见变化，目标未确认');
}

const clarifyVoice = '画面或指向无法连续核对，请重新指示。';
function samePosition(a,b) {
  return a && b && a.x === b.x && a.y === b.y;
}

// Link a local decision only to this mic opening, never to an earlier turn.
function observeVoiceCapture(data) {
  const c = data.voiceCapture;
  const next = c && Number.isSafeInteger(c.revision) && c.revision > 0 &&
    Number.isSafeInteger(c.afterSeq) && c.afterSeq >= 0 &&
    Number.isSafeInteger(c.openedUs) && c.openedUs >= 0 && c.openedUs <= clock?.hostUs ? c : null;
  if (next?.revision !== voiceCapture?.revision || next?.afterSeq !== voiceCapture?.afterSeq ||
      next?.openedUs !== voiceCapture?.openedUs) {
    voiceCapture = next;
    if (session) {
      session.lastVoiceRevision = session.lastVoiceTerminal = session.lastVoiceDiscard = session.lastPreviewRevision = 0;
      retireVoiceHint(session, '录音范围已变化，已清空语音参考，请重新指示。', true);
    }
  }
}

function voicePoint(s, event, bounds, observed, frame) {
  if (!voiceCapture || event.seq <= voiceCapture.afterSeq || !bounds ||
      event.observedUs <= voiceCapture.openedUs || !validClock()) return null;
  // Neither an uncertain opening/onset order nor a pointer arriving during that
  // uncertain onset can supply evidence. Never use a post-onset point as a fallback.
  const floor = Math.max(s.evidenceAfter ?? -Infinity, voiceCapture.openedUs/1000 - clock.lower);
  const sample = s.points.findLast(p => p.ts < bounds.early);
  const lastPoint = s.points.findLast(p => p.ts <= bounds.late);
  if (!sample?.position || sample !== lastPoint || sample.ts <= floor || observed(frame) <= floor ||
      sample.imageRevision !== frame.imageRevision || bounds.late - sample.ts > 2000) return null;
  return sample;
}

// This can only render a local hint over the user's own selected preview.
// Never treat frame similarity, a browser pointer or this hint as permission.
function refreshVoiceHint(s) {
  if (!s?.voiceHint || !syncSource(s)) return;
  const h = s.voiceHint;
  if (!h || h.cue !== 'select') return;
  const now = performance.now();
  if (!voiceCapture || voiceCapture.revision !== h.captureRevision ||
      !h.frame || s.surface || !validClock() || !document.hasFocus() || document.visibilityState !== 'visible' ||
      now < h.latestOnset || now - h.onset >= 10000 || coverageUnknown(s, now) ||
      !s.samples.includes(h.frame) || !s.points.includes(h.pointer) ||
      !s.samples.at(-1)?.blob || now - s.samples.at(-1).shown > 400 ||
      s.points.some(p => p.ts > h.onset && (p.ts <= h.end || p.ts >= h.finalAt) &&
        (p.imageRevision !== h.frame.imageRevision || !samePosition(p.position,h.pointer.position)))) {
    h.evidenceLost = true;
  } else if (!h.evidenceLost) {
    let last = h.frame.shown;
    for (const f of s.samples) {
      if (f.shown <= last) continue;
      if (!f.blob || f.shown - last > 400 || f.imageRevision !== h.frame.imageRevision) {
        h.evidenceLost = true;
        break;
      }
      last = f.shown;
    }
  }
  const message = h.evidenceLost ? clarifyVoice : !h.painted ? '等待参考画面，未执行。' :
    '只读建议：请核对语音当时的历史标记。未确认控件，未执行。';
  const out = el('voice-decision');
  if (out.textContent !== message) out.textContent = message;
}

function retireVoiceHint(s,message,show=false) {
  s.voiceHint = s.latest = s.anchorAt = null; // Revokes in-flight bitmap paint as well.
  resetAnchor('等待可对齐的语音段');
  if (show) el('voice-decision').textContent = message;
}

function terminalVoiceHint(event) {
  const s = session;
  if (!syncSource(s) || !Number.isSafeInteger(event.revision) || event.revision < 1) return;
  if (!voiceCapture || event.seq <= voiceCapture.afterSeq || !validClock() ||
      !Number.isSafeInteger(event.receivedUs) ||
      event.receivedUs < voiceCapture.openedUs || event.receivedUs > clock.hostUs) return;
  s.lastVoiceTerminal = Math.max(s.lastVoiceTerminal ?? 0, event.revision);
  const h = s.voiceHint;
  if (!h || h.done || h.captureRevision !== voiceCapture.revision ||
      h.revision !== event.revision || event.seq <= h.seq ||
      !Number.isSafeInteger(event.seq) || !Number.isSafeInteger(event.receivedUs) ||
      event.receivedUs < h.receivedUs || !validClock()) return;
  h.done = true;
  h.finalAt = performance.now();
  const cue = event.kind === 'decoded' ? event.orderCue : null;
  if (cue === 'select') {
    h.cue = cue;
    refreshVoiceHint(s);
  } else if (cue === 'cancel' || cue === 'reject' || cue === 'clarify' || cue === 'unknown') {
    s.evidenceAfter = performance.now();
    retireVoiceHint(s, cue === 'cancel' ? '已取消本次画面核对。' :
      cue === 'reject' ? '已排除原指向，请重新指示。' : '指向不明确，请指示一处再说。', true);
  } else {
    // Wakes and unrelated speech are diagnostic only.
    el('voice-decision').textContent = '';
  }
}

async function align(event, bounds) {
  const s = session;
  if (!syncSource(s) || !Number.isSafeInteger(event.revision) || event.revision < 1 ||
      !Number.isSafeInteger(event.receivedUs) ||
      event.revision <= Math.max(s.lastVoiceRevision ?? 0, s.lastVoiceTerminal ?? 0, s.lastVoiceDiscard ?? 0) ||
      event.revision < (s.lastPreviewRevision ?? 0) ||
      (voiceCapture && event.seq <= voiceCapture.afterSeq)) return;
  s.lastVoiceRevision = event.revision;
  s.latest = event.seq;
  s.anchorAt = null;
  resetAnchor('正在对齐');
  const generation = s.generation;
  const hint = s.voiceHint = {seq:event.seq, revision:event.revision,
    receivedUs:event.receivedUs, onset:bounds?.early, latestOnset:bounds?.late,
    captureRevision:voiceCapture?.revision, frame:null, pointer:null, painted:false};
  el('voice-decision').textContent = '等待整句识别，未执行。';
  const observed = f => s.surface ? f.ts : f.shown;
  const candidate = bounds && voiceCapture && event.observedUs > voiceCapture.openedUs &&
    bounds.early > s.geometrySince &&
    s.samples.findLast(f => observed(f) <= bounds.early);
  const latest = bounds && s.samples.findLast(f => observed(f) <= bounds.late);
  const age = candidate && bounds.late - observed(candidate);
  if (!candidate || !latest || age > 400 || !validClock() ||
      latest.imageRevision !== candidate.imageRevision || latest.blob !== candidate.blob) {
    el('match').textContent = '没有可信的邻近画面';
    return;
  }
  if (!candidate.blob) {
    el('match').textContent = candidate.discarded ? '语音起点的画面未保留，请重新指示' :
      '语音起点的画面尚未就绪，请重新指示';
    return;
  }
  const sample = voicePoint(s, event, bounds, observed, candidate);
  const point = sample?.position ?? null;
  const evidence = spanEvidence(s, event, bounds.early, observed, candidate, point, bounds.late);
  const span = formatSpan(evidence);
  if (evidence && !evidence.notes.length && point && !point.surface &&
      bounds.late + evidence.duration <= performance.now() &&
      Number.isSafeInteger(candidate.imageRevision) && candidate.imageRevision > 0) {
    hint.end = bounds.late + evidence.duration;
    hint.frame = candidate;
    hint.pointer = sample;
  }
  const image = await createImageBitmap(candidate.blob);
  try {
    if (!syncSource(s) || s.latest !== event.seq || generation !== s.generation || !validClock()) return;
    s.anchorAt = performance.now();
    anchor.width = image.width; anchor.height = image.height;
    // The marker diagnoses the onset, not a verified target or an input permit.
    mark(image, point);
    el('span').textContent = span;
    el('location').textContent = '共享 ' + s.number + ' · ' +
      (point ? positionText(point) : '无可用指针');
    el('match').textContent = '语句 ' + event.revision + ' · 画面约早 ' +
      Math.floor(bounds.early - observed(candidate)) + '–' + Math.ceil(age) + ' ms';
    if (s.voiceHint === hint) {
      hint.painted = true;
      refreshVoiceHint(s);
    }
  } finally {
    image.close();
  }
}

const orderDemo = typeof createOrderDemo === 'function' ?
  createOrderDemo(key, validClock) : null;

function render(data) {
  observeVoiceCapture(data);
  el('summary').textContent = '回放 ' + phases[data.projection] + ' · 已淘汰 ' + data.dropped + ' 条';
  const rows = [];
  const missed = lastSeq >= 0 && data.dropped > lastSeq;
  const ordered = data.events.every((e, i) => Number.isSafeInteger(e.seq) &&
    (!i || e.seq === data.events[i-1].seq + 1));
  if (missed || !ordered) {
    orderDemo?.disconnected();
    if (session) retireVoiceHint(session, '语音记录有缺口，请重新指示。', true);
  }
  for (const e of data.events) {
    const voice = e.source === 'voice';
    const fresh = Number.isSafeInteger(e.seq) && e.seq > lastSeq;
    const currentVoice = ordered && !missed && fresh && voice && voiceCapture &&
      e.seq > voiceCapture.afterSeq;
    const bounds = currentVoice ? onsetBounds(e) : null;
    // Advance the order fence one event at a time, before any final can prepare.
    // The order and shared-frame projections use that same event's clock proof.
    if (fresh) orderDemo?.consumeEvent(e, bounds);
    if (currentVoice && e.kind === 'preview' && session &&
        Number.isSafeInteger(e.revision) &&
        e.revision > Math.max(session.lastPreviewRevision ?? 0, session.lastVoiceRevision ?? 0)) {
      session.lastPreviewRevision = e.revision;
      retireVoiceHint(session,'临时转写中，等待整句识别。',true);
    }
    if (currentVoice && e.kind === 'preview_discarded' && session &&
        e.revision === session.lastPreviewRevision &&
        e.revision > (session.lastVoiceRevision ?? 0)) {
      session.lastVoiceDiscard = e.revision;
      session.evidenceAfter = performance.now();
      retireVoiceHint(session,'本次语音已丢弃，请重新指示。',true);
    }
    if (currentVoice && ['speech','untimed'].includes(e.kind)) {
      const active = session;
      const geometry = active?.generation;
      align(e, bounds).catch(() => {
        // A resize invalidates the old decode's failure as well as its result.
        if (active?.latest === e.seq && syncSource(active) && active.generation === geometry) {
          stop('画面解码失败，已清空');
        }
      });
    }
    if (currentVoice && ['decoded','empty'].includes(e.kind)) terminalVoiceHint(e);
    const row = document.createElement('tr');
    for (const value of [e.seq, (voice ? '语句 ' : '任务 ') + e.revision, labels[e.kind],
                         e.kind === 'untimed' ? '—' : (e.observedUs/1e6).toFixed(3)+' s',
                         (e.receivedUs/1e6).toFixed(3)+' s']) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    }
    rows.push(row);
    if (fresh) lastSeq = e.seq;
  }
  lastSeq = Math.max(0, lastSeq);
  el('events').replaceChildren(...rows.reverse());
}

async function poll() {
  const before = performance.now();
  try {
    const r = await fetch('/api/timeline', {headers:{'X-Xukong-Key':key}, signal:AbortSignal.timeout(1200)});
    if (!r.ok) throw Error();
    const data = await r.json();
    const after = performance.now();
    const next = clockSample(data.nowUs, before, after);
    if (!validClock(after) || next.hostUs < clock.hostUs ||
        next.lower > clock.upper || next.upper < clock.lower) {
      orderDemo?.clockChanged();
      if (session) stop('时钟失去同步，已清空');
    }
    // Do not shrink this request's bracket using an older sample. A jump
    // resets evidence; overlapping brackets do not prove zero drift.
    clock = next;
    observeVoiceCapture(data); // A mute changes scope even if no event was appended.
    if (session?.stream) {
      const watched = session;
      syncSource(watched);
      showCoverage(watched, after);
    }
    const active = session;
    if (active?.pulsing) {
      const ok = await supervise(active,'pulse');
      if (active !== session) return;
      if (!ok) return stop('监督会话已结束，已清空画面');
    }
    orderDemo?.observeScope?.(data.orderPreviewScope,before,data.orderPlanFixture,data.orderDraftAvailable);
    if (session?.stream && after - Math.max(session.started, session.last) > 10000) stop('画面长时间未更新，已停止');
    // Expire old samples even when the captured window stops producing frames.
    const samples = session?.samples;
    while (samples?.length && after - samples[0].ts > 10000) samples.shift();
    if (session?.imageAnchor && !samples.includes(session.imageAnchor))
      session.imageAnchor = session.previous = null;
    const points = session?.points;
    if (points?.length) {
      if (after - points.at(-1).ts > 2000) el('pointer').textContent = '等待指示';
      while (points.length && after - points[0].ts > 10000) points.shift();
    }
    if ((session?.anchorAt && after - session.anchorAt > 10000) ||
        (session?.voiceHint && after - session.voiceHint.onset > 10000)) {
      retireVoiceHint(session,'参考画面已过期，请重新指示。',true);
    } else {
      refreshVoiceHint(session);
    }
    el('connection').textContent = '本机已连接';
    el('start').disabled = !!session;
    if ((data.events.at(-1)?.seq ?? 0) !== lastSeq) render(data);
  } catch {
    orderDemo?.disconnected();
    clock = null;
    el('connection').textContent = '连接或时钟不可用';
    stop('观察已禁用');
  } finally {
    await checkTakeoverRelease();
    setTimeout(poll, el('order-plan-fixture')?.hidden === false ? 120 : 400);
  }
}
poll();
