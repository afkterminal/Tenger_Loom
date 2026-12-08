let token, active = null, busy = false;
const $ = id => document.getElementById(id);
async function api(path, body) {
  const response = await fetch('/api/' + path, {method: body ? 'POST' : 'GET', headers: {'X-Local-Token': token, 'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : undefined});
  const data = await response.json();
  if (!response.ok) throw Error(data.error || response.statusText);
  return data;
}
function status(text) { $('status').textContent = text; }
function message(role, content) {
  const article = document.createElement('article');
  const name = document.createElement('strong'); name.textContent = role === 'user' ? 'You' : 'Assistant';
  const text = document.createElement('div'); text.textContent = content;
  article.append(name, text); $('messages').append(article); article.scrollIntoView({block:'end'});
}
async function state() {
  const s = await api('state'); $('chats').replaceChildren();
  for (const chat of s.chats) {
    const button = document.createElement('button'); button.textContent = chat.title;
    button.onclick = async () => { if (busy) return; try { active = chat.id; $('messages').replaceChildren(); for (const m of await api('messages/' + active)) message(m.role, m.content); } catch(e) { status(e.message); } };
    $('chats').append(button);
  }
  $('system').value = s.settings.system; $('memory').value = s.settings.memory; $('data').textContent = s.data_dir;
  return s;
}
async function models(preferred) {
  const list = await api('models'); const prior = preferred || $('model').value;
  $('model').replaceChildren();
  for (const m of list.models.filter(m => !m.name.toLowerCase().includes('cloud') && !m.remote_host)) { const o = document.createElement('option'); o.value = m.name; o.textContent = m.name; $('model').append(o); }
  if ([...$('model').options].some(o => o.value === prior)) $('model').value = prior;
  status($('model').options.length ? 'Ready · local models available' : 'No local models. Run ollama pull qwen3:4b-instruct-2507-q4_K_M, then refresh.');
}
$('form').onsubmit = async event => {
  event.preventDefault(); if (busy || !$('input').value.trim()) return;
  busy = true; $('send').disabled = true;
  const content = $('input').value; status('Generating locally…');
  try {
    const r = await api('chat', {chat:active,content,model:$('model').value,rag:$('rag').checked});
    if (!active) $('messages').replaceChildren();
    active = r.chat; message('user', content); message('assistant', r.answer); $('input').value = '';
    if (r.sources.length) message('assistant', 'Retrieved excerpts (relevance is not proof):\n' + r.sources.map((s,i) => `[S${i+1}] ${s.source}\n${s.content}`).join('\n\n'));
    status(`${r.seconds}s · ${r.tokens_per_second ?? 'n/a'} tokens/s · ${r.history_messages_used}/${r.history_messages_stored} prior messages in context · ${r.done_reason || 'complete'}`);
    await state();
  } catch(e) { status(e.message); }
  finally { busy = false; $('send').disabled = false; }
};
$('new').onclick = () => { if (!busy) { active = null; $('messages').replaceChildren(); status('New conversation'); } };
$('refresh').onclick = () => models().catch(e => status(e.message));
$('save').onclick = () => api('settings',{system:$('system').value,memory:$('memory').value}).then(() => status('Prompt and memory saved.')).catch(e=>status(e.message));
$('index').onclick = () => api('reindex',{}).then(() => status('Knowledge base reindexed.')).catch(e=>status(e.message));
$('delete').onclick = async () => { if (!active || busy || !confirm('Delete this conversation? Backups and exports are separate.')) return; try { await api('delete',{chat:active}); active=null; $('messages').replaceChildren(); await state(); } catch(e) { status(e.message); } };
$('export').onclick = async () => { if (!active) return; try { const data = await api('messages/' + active); const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})); const a=document.createElement('a'); a.href=url; a.download='conversation.json'; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000); } catch(e) { status(e.message); } };
(async () => { token = (await api('session')).token; const s=await state(); await models(s.config.model); })().catch(e=>status(e.message + ' — Start Ollama, then refresh models.'));
