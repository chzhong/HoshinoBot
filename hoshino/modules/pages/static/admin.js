'use strict';

const {panel, base, group, loggedIn} = document.body.dataset;
const el = id => document.getElementById(id);
let csrf = '';
let version = '';
let stream = null;

function notice(text, id = 'notice') {
  const node = el(id);
  node.textContent = text;
  node.hidden = !text;
}

async function api(path, body) {
  const options = {cache: 'no-store'};
  if (body !== undefined) {
    options.method = 'POST';
    options.headers = {'Content-Type': 'application/json', 'X-CSRF-Token': csrf};
    options.body = JSON.stringify(body);
  }
  const response = await fetch(base + '/api/' + path, options);
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && loggedIn === 'yes') window.location.reload();
    throw new Error(result.error || '请求失败。');
  }
  return result;
}

function on(id, event, action) {
  const node = el(id);
  if (node) node.addEventListener(event, async e => {
    e.preventDefault();
    try { await action(e); }
    catch (error) { notice(error.message); }
  });
}

function make(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function action(text, fn, disabled = false) {
  const button = make('button', text);
  button.type = 'button';
  button.disabled = disabled;
  button.addEventListener('click', async () => {
    button.disabled = true;
    try { await fn(); }
    catch (error) { notice(error.message); }
    finally { button.disabled = disabled; }
  });
  return button;
}

on('login', 'submit', async e => {
  const fields = Object.fromEntries(new FormData(e.currentTarget));
  await api('login/code', fields);
  el('verify').hidden = false;
  el('verify').elements.code.focus();
  notice('已发送验证码，请查看 QQ 私聊。');
});
on('verify', 'submit', async e => {
  const fields = Object.fromEntries(new FormData(e.currentTarget));
  window.location.assign((await api('login/verify', fields)).next);
});
on('logout', 'click', async () => {
  await api('logout', {});
  window.location.assign(base);
});

async function loadChoices() {
  const result = await api('groups');
  const list = el('group-links');
  list.replaceChildren();
  list.hidden = !result.groups.length;
  for (const row of result.groups) {
    const link = make('a', row.name + '（' + row.id + '）');
    link.href = base + '/' + encodeURIComponent(row.id);
    const item = make('li');
    item.append(link);
    list.append(item);
  }
  if (result.manual) notice('无法快速列出可管理群，请输入群号跳转。');
  else if (!result.groups.length) notice('当前没有可管理的群。');
}

async function loadServices() {
  if (group === 'all') {
    el('group-services').hidden = true;
    await loadChoices();
    return;
  }
  const path = encodeURIComponent(group) + '/services';
  const {services} = await api(path);
  el('services').replaceChildren(...services.map(service => {
    const row = make('li');
    row.append(make('span', service.name + (service.hidden ? '（隐藏）' : '')));
    row.append(action(service.enabled ? '已启用 · 禁用' : '已禁用 · 启用', async () => {
      await api(path, {name: service.name, enabled: !service.enabled});
      await loadServices();
      notice('已保存群服务状态。');
    }, !service.editable));
    if (!service.editable) row.lastChild.textContent = service.enabled ? '已启用 · 只读' : '已禁用 · 只读';
    return row;
  }));
}

on('go-group', 'submit', e => {
  const gid = e.currentTarget.elements.gid.value.trim();
  window.location.assign(base + '/' + encodeURIComponent(gid));
});
on('find-groups', 'click', loadChoices);

async function loadModules() {
  try {
    const result = await api('modules');
    version = result.version;
    el('module-status').textContent = result.pending ? '插件配置已保存，待重启生效。' : '运行中的模块列表与保存的配置一致。';
    el('restart').disabled = !result.restart_supported;
    const modules = new Map(result.modules.map(row => [row.name, row]));
    for (const name of result.active) {
      if (!modules.has(name)) modules.set(name, {name, label: '', enabled: false, valid: false});
    }
    el('modules').replaceChildren(...[...modules.values()].sort((a, b) => a.name.localeCompare(b.name)).map(row => {
      const tr = make('tr');
      const outcome = result.startup[row.name];
      const status = !result.active.includes(row.name) ? '未加载'
        : outcome?.failed?.length || outcome?.unavailable ? '加载异常' : '已加载';
      const name = make('td', row.name + (row.valid ? '' : '（无有效入口）'));
      const label = make('td');
      const input = make('input');
      input.value = row.label;
      input.placeholder = row.name;
      input.maxLength = 80;
      input.disabled = !row.valid;
      input.setAttribute('aria-label', row.name + ' 的显示名');
      const save = changes => api('modules', {version, name: row.name, changes});
      const labelButton = action('保存名称', async () => {
        await save({label: input.value});
        await loadModules();
        notice('显示名已保存。');
      }, !row.valid);
      label.append(input, labelButton);
      const enabled = make('td');
      enabled.append(action(row.enabled ? '已启用 · 停用' : '已停用 · 启用', async () => {
        await save({enabled: !row.enabled});
        await loadModules();
      }, !row.valid || (row.protected && row.enabled)));
      if (row.protected) enabled.append(make('small', ' 后台依赖'));
      const running = make('td', status);
      if (outcome?.failed?.length) running.title = outcome.failed.join('、');
      tr.append(name, label, running, enabled);
      return tr;
    }));
    el('organize').disabled = false;
  } catch (error) {
    el('module-status').textContent = error.message;
    el('organize').disabled = true;
  }
}

let preview = null;
on('refresh-modules', 'click', loadModules);
on('organize', 'click', async () => {
  preview = await api('modules/organize/preview', {});
  const {removed_enabled, added_disabled, order_conflicts, protected_missing, diff} = preview;
  el('preview-info').textContent = [
    removed_enabled.length ? '移除的启用项：' + removed_enabled.join('、') : '',
    added_disabled.length ? '补入的停用项：' + added_disabled.join('、') : '',
    order_conflicts.length ? '阻止保存，加载顺序变化：' + order_conflicts.join('、') : '',
    protected_missing.length ? '阻止保存，缺少受保护项：' + protected_missing.join('、') : '',
  ].filter(Boolean).join('。') || '不改变任何有效插件的启用状态。';
  el('diff').textContent = diff || '没有变化。';
  el('apply-organize').disabled = !diff || !!order_conflicts.length || !!protected_missing.length;
  el('preview').hidden = false;
});
on('cancel-organize', 'click', () => { el('preview').hidden = true; preview = null; });
on('apply-organize', 'click', async () => {
  if (!preview) return;
  try {
    await api('modules/organize', {version: preview.version, inventory: preview.inventory});
    el('preview').hidden = true;
    await loadModules();
    notice('整理结果已保存。');
  } finally {
    preview = null;
    el('apply-organize').disabled = true;
  }
});

const marker = 'hoshino-restart-deadline';
const logCursor = 'hoshino-log-cursor';
async function pollRestart() {
  const deadline = Number(sessionStorage.getItem(marker));
  if (!deadline) return;
  try {
    const reply = await fetch(base + '/api/restart/status', {cache: 'no-store'});
    if (reply.ok) {
      const status = await reply.json();
      if (status.state !== 'restarting') {
        const result = {
          complete: 'HoshinoBot 已重启。',
          plugins_failed: 'HoshinoBot 已重启，' + status.failed_count + ' 个模块加载异常。',
          configuration_mismatch: 'HoshinoBot 已重启，但启动配置与预期不同。',
        }[status.state];
        const qq = status.qq_connected === false ? ' QQ 尚未重连。' : '';
        notice(result + qq + ' 请重新登录。', 'restart-status');
        sessionStorage.removeItem(marker);
        if (loggedIn === 'yes') {
          for (const section of document.querySelectorAll('section')) section.hidden = true;
          const link = make('a', '重新登录');
          link.href = base;
          el('restart-status').append(' ', link);
        }
        return;
      }
    }
  } catch (_) {
    // The listening socket is unavailable briefly while the process is replaced.
  }
  if (Date.now() >= deadline) {
    sessionStorage.removeItem(marker);
    notice('未能确认重启结果。可刷新后台或查看容器日志。', 'restart-status');
    return;
  }
  notice('正在等待 HoshinoBot 重启…', 'restart-status');
  window.setTimeout(pollRestart, 1500);
}

on('restart', 'click', async e => {
  if (!window.confirm('现在重启 HoshinoBot？当前登录会话将失效。')) return;
  const button = e.currentTarget;
  button.disabled = true;
  try {
    const result = await api('restart', {});
    stream?.close();
    sessionStorage.setItem(marker, String(Date.now() + result.expires_in * 1000));
    await pollRestart();
  } catch (error) {
    button.disabled = false;
    throw error;
  }
});

on('watch-logs', 'click', () => {
  const button = el('watch-logs');
  if (stream) {
    stream.close();
    stream = null;
    button.textContent = '查看实时日志';
    return;
  }
  const output = el('logs');
  output.hidden = false;
  const cursor = sessionStorage.getItem(logCursor);
  stream = new EventSource(base + '/api/logs' + (cursor ? '?after=' + encodeURIComponent(cursor) : ''));
  button.textContent = '暂停实时日志';
  stream.onmessage = event => {
    const {text, reset} = JSON.parse(event.data);
    const follow = output.scrollHeight - output.scrollTop - output.clientHeight < 60;
    output.textContent = ((reset ? '较早日志已轮转。\n' : output.textContent) + text).slice(-200000);
    if (follow) output.scrollTop = output.scrollHeight;
    if (event.lastEventId) sessionStorage.setItem(logCursor, event.lastEventId);
  };
  const stop = text => {
    stream?.close();
    stream = null;
    button.textContent = '查看实时日志';
    notice(text);
  };
  stream.addEventListener('signed-out', () => stop('会话已失效，重新登录后可续看日志。'));
  stream.addEventListener('log-error', () => stop('无法读取应用日志。'));
  stream.onerror = async () => {
    try { await api('session'); }
    catch (_) { stop('会话已失效或服务已断开，重新登录后可续看日志。'); }
  };
});

if (panel === 'instance') pollRestart();
if (loggedIn === 'yes') api('session').then(result => {
  csrf = result.csrf;
  return panel === 'group' ? loadServices() : loadModules();
}).catch(error => notice(error.message));
