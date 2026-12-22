// Test-only in the disposable SDK child, never a product gateway.
'use strict';
const fs=require('node:fs');
const net=require('node:net');
const dns=require('node:dns');
const trace=process.env.XK_FIXTURE_TRACE;
if(!trace) throw Error('missing test trace');
const report=obj=>fs.appendFileSync(trace,JSON.stringify(obj)+'\n');
const deny=()=>{report({attempt:'socket-or-dns'});throw Error('network forbidden')};
net.Socket.prototype.connect=deny;
dns.lookup=deny;dns.promises.lookup=deny;
const official='https://api.deepseek.com', listed='/models', files='/anthropic/v1/files', msgs='/anthropic/v1/messages';
const tag='SYNTHETIC-PERMISSION-MARKER';
const imageId='file_synthetic_in_memory';
globalThis.fetch=async(resource,init={})=>{
 const req=resource instanceof Request?resource:undefined;
 const u=new URL(req?req.url:resource), method=(init.method||req?.method||'GET').toUpperCase();
 const hdr=new Headers(init.headers??req?.headers); const p=u.pathname;
 if(u.origin!==official||u.username||u.password||u.search||u.hash||![[listed,'GET'],[files,'POST'],[msgs,'POST']].some(([path,m])=>m===method&&p===path)){
    report({attempt:'unexpected-fixture-request'});throw Error('unexpected fixture request')}
 const common={method,path:p,headerNames:[...hdr.keys()],key:hdr.get('x-api-key')==='offline-fixture',redirect:init.redirect??req?.redirect??null};
 if(p===listed){
   report({...common,hasBody:init.body!=null||req?.body!=null});
   return Response.json({data:[{id:'deepseek-flash',name:'Fixture Flash',object:'model',owned_by:'fixture',context_window:65536,max_output_tokens:2048,input_modalities:['text','image'],output_modalities:['text'],api_capabilities:{anthropic_messages:{system_prompt_update:'in-history'}}}]});
 }
 if(p===files){
   const f=init.body?.get('file');if(!f||typeof f.arrayBuffer!=='function')throw Error('missing synthetic file');
   const b=Buffer.from(await f.arrayBuffer());
   report({...common,hasPixels:b.length>0,sampleBytes:b.length,sampleSha:require('node:crypto').createHash('sha256').update(b).digest('hex')});
   return Response.json({type:'file',id:imageId,mime_type:f.type,size_bytes:b.length,
      created_at:'2026-01-01T00:00:00Z',filename:'dsh-synthetic.webp'});
 }
 const body=JSON.parse(init.body), entries=body.messages?.flatMap(m=>m.content)??[];
 report({...common,textKinds:entries.filter(e=>e.type==='text').map(e=>e.text.includes(tag)?'goal':(e.text.includes('Normalized copy') && e.text.includes('/attachments/v1/objects/') ? 'attachment-label-and-local-path' : 'other-text')),bodyKeys:Object.keys(body),blockKeys:entries.map(e=>Object.keys(e)),systemType:typeof body.system,systemBlocks:Array.isArray(body.system)?body.system.map(e=>Object.keys(e)):null,bodyBytes:Buffer.byteLength(init.body),goal:entries.some(e=>e.type==='text'&&e.text.includes(tag)),
    imageRef:entries.some(e=>e.type==='image'&&e.source?.file_id===imageId),
    userId:hdr.has('x-deepseek-harness-user-id'),sessionId:hdr.has('x-deepseek-harness-session-id'),
    optionalFields:['dsh_session_log','dsh_plugin_packages'].some(k=>Object.hasOwn(body,k)),tools:(body.tools??[]).length});
 const events=[{type:'message_start',message:{id:'fixture',model:'deepseek-flash',usage:{input_tokens:1,output_tokens:0}}},
 {type:'content_block_start',index:0,content_block:{type:'text',text:''}},
 {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'synthetic suggestion'}},
 {type:'content_block_stop',index:0},{type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:1}},
 {type:'message_stop'}];
 return new Response(events.map(e=>'event: '+e.type+'\ndata: '+JSON.stringify(e)+'\n\n').join(''),{headers:{'content-type':'text/event-stream'}})
};
report({guard:'in-memory-only'});
