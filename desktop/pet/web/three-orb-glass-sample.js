// One explicitly requested material swatch inside the original rails.
// It has no task identity/receipt, never calls the Host, and X dismisses it.
(()=>{
  setTimeout(()=>{
    const rail=document.getElementById('task-briefs');
    if(!rail||rail.children.length)return;
    const item=document.createElement('article');item.className='pet-brief';
    item.dataset.contentOnly='true';item.dataset.fixed='true';
    item.setAttribute('aria-label','玻璃材质样例，非任务');
    const main=document.createElement('div');main.className='pet-brief-main';
    const text=document.createElement('span');text.className='pet-brief-summary';
    text.textContent='材质样例：轻盈的玻璃，清晰的文字。';
    const close=document.createElement('button');close.className='pet-brief-x';
    close.textContent='×';close.setAttribute('aria-label','关闭材质样例');
    close.onclick=e=>{if(e.isTrusted){item.remove();if(!rail.children.length)rail.hidden=true;}};
    main.append(text);item.append(main,close);rail.append(item);
    rail.dataset.variableCards='true';rail.hidden=false;
  },900);
})();
