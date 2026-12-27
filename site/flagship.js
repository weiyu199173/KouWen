'use strict';
(() => {
  const root = document.querySelector('.demo');
  if (!root) return;
  const scenes = {
    voice: {phase:'listening',workspace:'虚构工作台 · 今日计划',app:'项目备忘',appStatus:'示意窗口',docKicker:'TODAY · 09:15',docTitle:'今天要做的事',docSub:'这是一份虚构工作计划。',rows:['整理资料','补全草稿','下午检查进度'],tags:['候选','未执行','待确认'],selected:[0],summary:'只显示模拟理解结果，未操作任何实际应用。',state:'模拟聆听',pose:'listening',poseLabel:'LISTEN / 聆听',alt:'聆听姿态',command:'“叩问，帮我整理今天的事情。”',response:'我听到了。先把这三项放到同一段工作中，再确认要处理哪一项。',footer:'识别请求 · 等待用户决定'},
    desktop: {phase:'thinking',workspace:'虚构工作台 · 资料整理',app:'资料列表',appStatus:'两处示意应用',docKicker:'DESKTOP · SHARED CONTEXT',docTitle:'把所指的条目整理出来',docSub:'模拟窗口；指向记录 A-017 后，准备交给另一处草稿。',rows:['A-017 · 星桥示例','B-025 · 远川示例','本地草稿 · 待写入'],tags:['当前所指','未选择','待执行'],selected:[0],summary:'定位为示意；未点击、未复制、未跨应用写入。',state:'模拟理解',pose:'focused',poseLabel:'THINK / 思考',alt:'专注姿态',command:'“把我指的这条放到草稿里。”',response:'我找到 A-017，准备把编号放入草稿。实际操作依照你交代的目标与范围。',footer:'已定位模拟目标 · 尚未执行'},
    change: {phase:'paused',workspace:'虚构工作台 · 已改口',app:'资料列表',appStatus:'原计划暂停（示意）',docKicker:'INTERRUPT · NEW INTENT',docTitle:'等等，换成下面那条',docSub:'改口后替换候选与计划，不把旧目标当作新目标。',rows:['A-017 · 原目标','B-025 · 新目标','草稿 · 不执行旧指令'],tags:['作废','重新核对','未写入'],selected:[1],summary:'旧计划作废，示意指针移动不代表真实点击。',state:'模拟暂停与复核',pose:'confused',poseLabel:'HOLD / 暂停',alt:'疑惑复核姿态',command:'“等等，不是这条，换下面那条。”',response:'刚才的候选已作废。现在重新核对 B-025，原先的指令不会直接继续执行。',footer:'新候选 · 旧计划已暂停（示意）'},
    guide: {phase:'thinking',workspace:'虚构工作台 · 屏幕讲解',app:'示例说明页',appStatus:'本地虚构标记',docKicker:'GUIDE · EXPLAIN',docTitle:'从关键位置讲起',docSub:'圈注仅为网页中的示意图形，不绘制在真实屏幕上。',rows:['第一步 · 找到入口','第二步 · 理解选项','第三步 · 确认范围'],tags:['提示','正在讲解','不执行'],selected:[1],summary:'讲解与标记可以是只读指导，不等于自动输入。',state:'模拟讲解',pose:'focused',poseLabel:'GUIDE / 指示',alt:'专注指示姿态',command:'“这一步不太懂，你指给我看。”',response:'这里是关键选项。我先指出它的位置和含义，你可以自己继续；我不会替你点击。',footer:'模拟讲解 · 不执行输入'},
    work: {phase:'thinking',workspace:'虚构工作台 · 自主任务',app:'DSH 协作示意',appStatus:'概念任务队列',docKicker:'WORK · CONCURRENT',docTitle:'委托复杂工作',docSub:'叩问保留独立身份，合适的任务可交给工作台及工具。',rows:['收集示例资料','生成报告草稿','保持前台交谈'],tags:['模拟进行中','模拟待复核','独立交互'],selected:[0,1],summary:'本页没有连接 DSH、模型或子智能体，没有发出任务。',state:'模拟后台规划',pose:'focused',poseLabel:'PLAN / 规划',alt:'专注规划姿态',command:'“把这些资料整理成一份报告。我还想问另一个问题。”',response:'让后台任务继续进行，前台对话仍可开展。工作台追踪各项结果；你可以纠正、停止或查看详情。',footer:'虚构队列 · 无真实委托'},
    remember: {phase:'idle',workspace:'虚构工作台 · 长期陪伴',app:'记忆与任务示意',appStatus:'不存储个人信息',docKicker:'TOMORROW · CONTINUITY',docTitle:'下次，还接得上',docSub:'明确的用户记忆与主动检查是两类事项。',rows:['明确记忆 · 中文简报偏好','明天 09:30 · 检查公开变化','更新后 · 有结果才通知'],tags:['可修改','模拟定时','未安排'],selected:[0],summary:'本页不保存记忆、不创建定时任务、监控或通知。',state:'模拟待命',pose:'focused',poseLabel:'IDLE / 待命',alt:'待命姿态',command:'“记住我的报告风格，明天再帮我检查更新。”',response:'记住明确交代的偏好，在你约定的时间和范围内继续关注。这里仅是概念演示，不创建真实长期任务。',footer:'虚构记忆及任务 · 不存储、不执行'}
  };
  const keys={workspace:'demo-workspace',app:'demo-app',appStatus:'demo-app-status',docKicker:'demo-doc-kicker',docTitle:'demo-doc-title',docSub:'demo-doc-sub',summary:'demo-summary',state:'demo-state',poseLabel:'demo-pose-label',command:'demo-command',response:'demo-response',footer:'demo-state-footer'};
  const fields=Object.fromEntries(Object.entries(keys).map(([key,id])=>[key,document.getElementById(id)]));
  const buttons=Array.from(document.querySelectorAll('.scene-nav button')), pose=document.getElementById('demo-pose'), stop=document.getElementById('demo-stop'), reset=document.getElementById('demo-reset');
  if(Object.values(fields).some(field=>!field)||!pose||!stop||!reset)return;
  function select(name){
    const scene=scenes[name];if(!scene)return;root.dataset.scene=name;
    for(const [key,field] of Object.entries(fields))field.textContent=scene[key];
    for(let i=0;i<3;i++){document.getElementById('demo-row-'+i).textContent=scene.rows[i];document.getElementById('demo-tag-'+i).textContent=scene.tags[i];document.getElementById('mock-row-'+i).classList.toggle('selected',scene.selected.includes(i));}
    pose.src='assets/black-hole-'+scene.pose+'.png';pose.alt=scene.alt;document.body.dataset.phase=scene.phase;
    for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.scene===name));stop.disabled=false;
  }
  for(const button of buttons)button.addEventListener('click',()=>select(button.dataset.scene));
  stop.addEventListener('click',()=>{
    root.dataset.scene='stopped';fields.state.textContent='网页演示已停止';fields.poseLabel.textContent='STOP / 停止';
    fields.response.textContent='已停止当前网页情景。没有启动真实任务或设备；你可以重新选择情景。';
    fields.summary.textContent='仅停止网页情景，无真实输入资源需要释放。';fields.footer.textContent='网页演示停止 · 没有真实任务';
    document.body.dataset.phase='stopping';for(const button of buttons)button.setAttribute('aria-pressed','false');stop.disabled=true;
  });
  reset.addEventListener('click',()=>select('voice'));select('voice');
})();
