'use strict';

const {panel, base, group, loggedIn} = document.body.dataset;
const el = id => document.getElementById(id);
let csrf = '';
let version = '';
let stream = null;
let groupUser = '';
let moduleSaving = false;
const moduleRows = new Map();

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

const icons = {
  edit: 'M12 20h9 M16 4l4 4 M4 20l1-5L17 3a2.8 2.8 0 0 1 4 4L9 19z',
  save: 'M4 12l5 5L20 6',
  cancel: 'M6 6l12 12 M18 6L6 18',
  success: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zm-4-10 3 3 5-6',
  warning: 'M12 3 2.7 19a1 1 0 0 0 .9 1.5h16.8a1 1 0 0 0 .9-1.5L12 3z M12 9v5 M12 17h.01',
};

function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.8');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  svg.setAttribute('aria-hidden', 'true');
  svg.classList.add('icon');
  const path = document.createElementNS(ns, 'path');
  path.setAttribute('d', icons[name]);
  svg.append(path);
  return svg;
}

function iconButton(name, label, fn) {
  const button = action('', fn);
  button.className = 'icon-button';
  button.title = label;
  button.setAttribute('aria-label', label);
  button.append(icon(name));
  return button;
}

function checkbox(label, checked, locked, save) {
  const control = make('input');
  control.type = 'checkbox';
  control.checked = checked;
  control.disabled = locked;
  control.setAttribute('aria-label', label);
  control.addEventListener('change', async () => {
    const chosen = control.checked;
    control.disabled = true;
    try {
      control.checked = await save(chosen);
    } catch (error) {
      control.checked = !chosen;
      notice(error.message);
    } finally {
      if (control.isConnected) control.disabled = locked;
    }
  });
  return control;
}

function groupCacheKey(qq) {
  return /^[1-9][0-9]{0,15}$/.test(qq || '') ? 'hoshino-manageable-groups:' + qq : '';
}

function storedGroups(qq) {
  const key = groupCacheKey(qq);
  if (!key) return [];
  try {
    const rows = JSON.parse(localStorage.getItem(key) || '[]');
    return Array.isArray(rows) ? rows.filter(row => row && typeof row.name === 'string'
      && /^[1-9][0-9]{0,15}$/.test(row.id)).slice(0, 250) : [];
  } catch (_) {
    return [];
  }
}

function rememberGroups(qq, rows, replace) {
  const key = groupCacheKey(qq);
  if (!key) return;
  const choices = new Map((replace ? [] : storedGroups(qq)).map(row => [row.id, row]));
  for (const {id, name} of rows) {
    if (/^[1-9][0-9]{0,15}$/.test(id)) choices.set(id, {id, name});
  }
  try {
    localStorage.setItem(key, JSON.stringify([...choices.values()].slice(0, 250)));
  } catch (_) {
    // Group IDs can still be entered by hand when browser storage is unavailable.
  }
  showGroupSuggestions(qq);
}

function showGroupSuggestions(qq) {
  el('known-groups')?.replaceChildren(...storedGroups(qq).map(row => {
    const option = make('option');
    option.value = row.id;
    option.label = row.name;
    return option;
  }));
}

const loginQQ = panel === 'group' ? el('login')?.elements.qq : null;
if (loginQQ) {
  loginQQ.addEventListener('input', () => showGroupSuggestions(loginQQ.value.trim()));
  window.addEventListener('storage', () => showGroupSuggestions(loginQQ.value.trim()));
  showGroupSuggestions(loginQQ.value.trim());
  on('refresh-cached-groups', 'click', () => showGroupSuggestions(loginQQ.value.trim()));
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

async function loadChoices(refresh = false) {
  const result = await api(refresh ? 'groups?refresh=1' : 'groups');
  rememberGroups(groupUser, result.groups, !result.manual);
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
  if (!storedGroups(groupUser).some(row => row.id === group)) {
    rememberGroups(groupUser, [{id: group, name: group}], false);
  }
  el('services').replaceChildren(...services.map(service => {
    const row = make('li');
    const label = make('label');
    const control = checkbox(service.name, service.enabled, !service.editable, async enabled => {
      const result = await api(path, {name: service.name, enabled});
      notice('已保存群服务状态。');
      return result.enabled;
    });
    label.append(control, make('span', service.name + (service.hidden ? '（隐藏）' : '')));
    row.append(label);
    if (!service.editable) row.append(make('small', '只读'));
    return row;
  }));
}

on('go-group', 'submit', e => {
  const gid = e.currentTarget.elements.gid.value.trim();
  window.location.assign(base + '/' + encodeURIComponent(gid));
});
on('find-groups', 'click', () => loadChoices(true));

function updateModuleStatus(result) {
  version = result.version;
  el('module-status').textContent = result.pending ? '插件配置已保存，待重启生效。' : '运行中的模块列表与保存的配置一致。';
  el('restart').disabled = !result.restart_supported;
}

async function saveModule(name, changes) {
  if (moduleSaving) throw new Error('正在保存另一项插件设置，请稍后重试。');
  moduleSaving = true;
  try {
    const result = await api('modules', {version, name, changes});
    const updated = result.modules.find(row => row.name === name);
    const previous = moduleRows.get(name);
    if (updated && previous) previous.replaceWith(moduleRow(updated, result));
    updateModuleStatus(result);
    return updated;
  } finally {
    moduleSaving = false;
  }
}

function moduleStatus(row, result) {
  const state = make('td');
  const outcome = result.startup[row.name];
  let text, glyph;
  if (!row.valid) {
    text = row.directory_exists ? '无效：未检测到插件' : '无效：插件目录不存在';
    glyph = 'warning';
    state.className = 'status-invalid';
  } else if (result.active.includes(row.name)) {
    if (outcome?.failed?.length || outcome?.unavailable) {
      text = '加载异常，请检查日志';
      glyph = 'warning';
      state.className = 'status-error';
      if (outcome.failed?.length) state.title = outcome.failed.join('、');
    } else {
      text = '已加载';
      glyph = 'success';
      state.className = 'status-success';
    }
  }
  if (text) {
    const badge = make('span');
    badge.className = 'module-status-detail';
    badge.append(icon(glyph), make('span', text));
    state.append(badge);
  }
  return state;
}

function nameCell(row) {
  const cell = make('td');
  cell.className = 'module-name-cell';
  const view = make('span');
  view.className = 'module-name-view';
  const name = make('span', row.label);
  name.className = 'module-label';
  name.title = row.label;
  view.append(name);
  cell.append(view);
  if (!row.can_edit_name) return cell;

  const edit = iconButton('edit', '编辑 ' + row.name + ' 的名称', () => {
    const editor = make('span');
    editor.className = 'module-name-editor';
    const input = make('input');
    input.value = row.label;
    input.placeholder = row.name;
    input.maxLength = 80;
    input.setAttribute('aria-label', row.name + ' 的显示名');
    const close = () => {
      editor.remove();
      view.hidden = false;
      edit.focus();
    };
    const cancel = iconButton('cancel', '取消编辑', close);
    const confirm = iconButton('save', '保存名称', async () => {
      const label = input.value.trim();
      if (label === row.label) {
        close();
        return;
      }
      cancel.disabled = true;
      input.disabled = true;
      try {
        await saveModule(row.name, {label});
        notice('显示名已保存。');
        moduleRows.get(row.name)?.querySelector('.edit-name')?.focus();
      } finally {
        cancel.disabled = false;
        input.disabled = false;
      }
    });
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter' && !event.isComposing) confirm.click();
      if (event.key === 'Escape') cancel.click();
    });
    editor.append(input, confirm, cancel);
    view.hidden = true;
    cell.append(editor);
    input.focus();
  });
  edit.classList.add('edit-name');
  view.append(edit);
  return cell;
}

function moduleRow(row, result) {
  const tr = make('tr');
  const toggle = make('td');
  toggle.className = 'switch-cell';
  const locked = !row.valid || (row.protected && row.enabled);
  const control = checkbox('启用 ' + row.name, row.enabled, locked, async enabled => {
    const updated = await saveModule(row.name, {enabled});
    notice('已保存插件配置。');
    return updated.enabled;
  });
  if (row.protected) toggle.title = '必需模块，启用后不能从后台停用';
  toggle.append(control);
  tr.append(toggle, make('td', row.name), nameCell(row), moduleStatus(row, result));
  moduleRows.set(row.name, tr);
  return tr;
}

async function loadModules() {
  try {
    const result = await api('modules');
    updateModuleStatus(result);
    const modules = new Map(result.modules.map(row => [row.name, row]));
    for (const name of result.active) {
      if (!modules.has(name)) modules.set(name, {name, label: '', enabled: false, valid: false});
    }
    moduleRows.clear();
    el('modules').replaceChildren(...[...modules.values()].sort((a, b) => a.name.localeCompare(b.name))
      .map(row => moduleRow(row, result)));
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
  if (panel === 'group') {
    groupUser = result.qq;
    showGroupSuggestions(groupUser);
  }
  return panel === 'group' ? loadServices() : loadModules();
}).catch(error => notice(error.message));
