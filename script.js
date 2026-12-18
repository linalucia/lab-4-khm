const $ = id => document.getElementById(id);
const number = id => Number($(id).value);
const make = (tag, cls, text) => { const el = document.createElement(tag); if (cls) el.className = cls; if (text !== undefined) el.textContent = text; return el; };
// Клієнт надсилає команду HTTP POST; усю логіку обробляє Python.
async function send(command, fullResult = false) {
  $('request').textContent = JSON.stringify(command, null, 2);
  const response = await fetch('/api/command', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(command)});
  const result = await response.json();
  $('response').textContent = JSON.stringify(result, null, 2);
  if (!response.ok || !result.success) throw new Error(result.message);
  return fullResult ? result : result.message;
}
function status(message, error = false) { $('status').textContent = message; $('status').classList.toggle('error', error); }
function options(select, message) {
  const current = select.value; select.replaceChildren();
  for (const line of message.split('\n').filter(Boolean)) {
    const [id] = line.split('. '); const option = make('option','',line); option.value = id; select.append(option);
  }
  if ([...select.options].some(option => option.value === current)) select.value = current;
}
function highlight(container, value) { for(const card of $(container).querySelectorAll('button')) { const active = card.dataset.id === value; card.classList.toggle('active',active); card.setAttribute('aria-pressed',String(active)); } }
async function sessions() {
  const message = await send({action:'list_sessions'}); options($('session'),message); $('sessions').replaceChildren();
  for (const option of $('session').options) {
    const [title,time,hall,price] = option.textContent.replace(/^\d+\. /,'').split(' | ');
    const space = /інтерстеллар/i.test(title); const button = make('button','session-card'); button.type='button'; button.dataset.id=option.value;
    const poster = make('span','poster'+(space?' space':''),space?'SPACE':'PANDORA'); poster.setAttribute('aria-hidden','true');
    const info = make('span','session-info'); info.append(make('strong','',title),make('small','',`${time} · ${hall}`),make('b','',price)); button.append(poster,info);
    button.addEventListener('click',()=>run(async()=>{ $('session').value=option.value; highlight('sessions',option.value); await seats(); })); $('sessions').append(button);
  }
  highlight('sessions',$('session').value);
}
async function food() {
  const message = await send({action:'list_food'}); options($('item'),message); $('food').replaceChildren();
  for(const option of $('item').options) {
    const [name,price] = option.textContent.replace(/^\d+\. /,'').split(' - '); const button=make('button','food-card'); button.type='button'; button.dataset.id=option.value;
    const icon = /кола/i.test(name)?'🥤':/начос/i.test(name)?'🧀':'🍿'; const info=make('span'); info.append(make('strong','',name),make('small','',price)); button.append(make('span','emoji',icon),info);
    button.addEventListener('click',()=>{ $('item').value=option.value; highlight('food',option.value); }); $('food').append(button);
  }
  highlight('food',$('item').value);
}
function selectedSeat() { for(const seat of $('seats').querySelectorAll('button')) { const active=!seat.classList.contains('occupied') && Number(seat.dataset.row)===number('row') && Number(seat.dataset.seat)===number('seat'); seat.classList.toggle('selected',active); seat.setAttribute('aria-pressed',String(active)); } }
async function seats() {
  const message=await send({action:'show_seats',session:number('session')}); const lines=message.split('\n'); $('hallName').textContent=lines[0]; $('seats').replaceChildren();
  let maxRow=1,maxSeat=1;
  for(const line of lines) {
    const match=line.match(/^Ряд (\d+):\s*(.*)$/); if(!match) continue;
    const row=Number(match[1]), values=match[2].trim().split(/\s+/); maxRow=Math.max(maxRow,row); maxSeat=Math.max(maxSeat,values.length);
    const rowEl=make('div','seat-row'+(values.length<=3?' vip':'')); rowEl.append(make('span','row-num',String(row)));
    values.forEach((value,index)=>{ const n=index+1, occupied=value==='X'; const button=make('button','seat'+(occupied?' occupied':''),occupied?'×':String(n)); button.type='button'; button.dataset.row=row; button.dataset.seat=n; button.disabled=occupied; button.setAttribute('aria-label',`Ряд ${row}, місце ${n}${occupied?', зайняте':''}`); button.addEventListener('click',()=>{ $('row').value=row; $('seat').value=n; selectedSeat(); }); rowEl.append(button); });
    $('seats').append(rowEl);
  }
  $('row').max=maxRow; $('seat').max=maxSeat; if(number('row')>maxRow) $('row').value=1; if(number('seat')>maxSeat) $('seat').value=1; selectedSeat();
}
let hasItems=false;
function renderOrder(message) {
  const lines=message.split('\n').filter(Boolean); $('order').replaceChildren();
  const total=lines.find(line=>line.startsWith('ЗАГАЛЬНА СУМА:')); $('total').textContent=total?total.replace('ЗАГАЛЬНА СУМА:','').trim():'—';
  const items=lines.filter(line=>!line.startsWith('ЗАМОВЛЕННЯ:')&&!line.startsWith('ЗАГАЛЬНА СУМА:'));
  hasItems=items.length>0;
  $('checkout').disabled=busy || !hasItems;
  if(!items.length) $('order').append(make('div','empty','Тут з’являться твої квитки та смаколики.'));
  for(const line of items) {
    const ticket=line.startsWith('Квиток:'); const match=line.match(/(\d+\s*грн)\s*$/); const price=match?match[1]:''; const body=match?line.slice(0,match.index).replace(/[\s,=]+$/,''):line;
    const item=make('div','order-line'); const info=make('div'); if(ticket){const parts=body.replace(/^Квиток:\s*/,'').split(', '); info.append(make('strong','',parts.shift()),make('small','',parts.join(' · ')));}else{info.append(make('strong','',body));}
    item.append(make('span','item-icon',ticket?'🎟️':/кола/i.test(body)?'🥤':/начос/i.test(body)?'🧀':'🍿'),info,make('b','',price)); $('order').append(item);
  }
}
async function order() { renderOrder(await send({action:'show_order'})); }
let busy=false;
async function run(task) {
  if(busy)return; busy=true;
  const controls=[...document.querySelectorAll('button,input,select')]; controls.forEach(c=>c.disabled=true);
  try{await task();}catch(error){status(error.message,true);}finally{document.querySelectorAll('button,input,select').forEach(c=>c.disabled=c.classList.contains('occupied') || (c.id==='checkout' && !hasItems));busy=false;}
}
$('refreshSessions').addEventListener('click',()=>run(async()=>{await sessions();await seats();}));
$('showSeats').addEventListener('click',()=>run(seats)); $('session').addEventListener('change',()=>run(async()=>{highlight('sessions',$('session').value);await seats();}));
$('item').addEventListener('change',()=>highlight('food',$('item').value)); $('row').addEventListener('input',selectedSeat); $('seat').addEventListener('input',selectedSeat);
$('checkout').addEventListener('click',()=>run(async()=>{
  const result=await send({action:'checkout'},true);
  renderOrder(result.current_order);
  $('quantity').value=1;
  const available=$('seats').querySelector('button.seat:not(.occupied)');
  if(available){ $('row').value=available.dataset.row; $('seat').value=available.dataset.seat; selectedSeat(); }
  status(result.message);
}));
$('booking').addEventListener('submit',event=>{event.preventDefault();run(async()=>{const message=await send({action:'book_ticket',session:number('session'),row:number('row'),seat:number('seat')});status(message);await seats();await order();});});
$('foodForm').addEventListener('submit',event=>{event.preventDefault();run(async()=>{const message=await send({action:'add_food',item:number('item'),quantity:number('quantity')});status(message);await order();});});
run(async()=>{await sessions();await food();await seats();await order();});
