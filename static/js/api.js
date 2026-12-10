/* 通用封装：JWT、统一响应、XSS 转义、SSE、toast */

function escapeHtml(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}

function toast(msg, type) {
  type = type || 'info';
  var $t = $('#toast');
  if (!$t.length) { $t = $('<div id="toast"></div>').appendTo('body'); }
  var el = $('<div class="t ' + type + '"></div>').text(msg);
  $t.append(el);
  setTimeout(function () { el.fadeOut(300, function () { el.remove(); }); }, 3200);
}

var API = (function () {
  var BASE = '/api/v1';
  function token() { return localStorage.getItem('esh_token') || ''; }
  function user() { try { return JSON.parse(localStorage.getItem('esh_user') || 'null'); } catch (e) { return null; } }
  function logout() { localStorage.removeItem('esh_token'); localStorage.removeItem('esh_user'); }
  function loginSet(data) {
    localStorage.setItem('esh_token', data.token);
    localStorage.setItem('esh_user', JSON.stringify(data));
    saveAccount(data);
  }
  function saveAccountWithToken(username, tokenValue, userData) {
    var accounts = getAccounts();
    accounts = accounts.filter(function (a) { return a.username !== username; });
    accounts.unshift({ username: username, token: tokenValue, user: userData });
    localStorage.setItem('esh_accounts', JSON.stringify(accounts));
  }
  function saveAccount(data) {
    var username = data.username || data.nickname || ('user' + data.user_id);
    saveAccountWithToken(username, data.token, data);
  }
  function getAccounts() {
    try { return JSON.parse(localStorage.getItem('esh_accounts') || '[]'); } catch (e) { return []; }
  }
  function switchAccount(username) {
    var a = getAccounts().find(function (x) { return x.username === username; });
    if (a) {
      localStorage.setItem('esh_token', a.token);
      localStorage.setItem('esh_user', JSON.stringify(a.user));
    }
  }
  function request(method, url, data, opts) {
    opts = opts || {};
    var cfg = { url: BASE + url, method: method, data: data, dataType: 'json', headers: {} };
    if (token()) cfg.headers['Authorization'] = 'Bearer ' + token();
    if (opts.form) {
      cfg.contentType = false;
      cfg.processData = false;
    } else {
      cfg.contentType = 'application/json';
      if (data != null && method.toUpperCase() !== 'GET') cfg.data = JSON.stringify(data);
    }
    var d = $.ajax(cfg);
    return d.then(function (res) {
      if (res && res.code === 401) {
        logout();
        if (location.pathname !== '/login') location.href = '/login';
      }
      return res;
    }, function (xhr) {
      // 非 2xx：把后端返回的 {code, msg} 透传给调用方，统一走 toast 提示
      var body = (xhr && xhr.responseJSON) || { code: (xhr && xhr.status) || 500, msg: '请求失败，请稍后重试' };
      if (xhr.status === 401 || xhr.status === 403) {
        logout();
        if (location.pathname !== '/login') location.href = '/login';
      }
      return body;
    });
  }
  function get(url, data) { return request('GET', url, data); }
  function post(url, data, opts) { return request('POST', url, data, opts); }
  function put(url, data, opts) { return request('PUT', url, data, opts); }
  function del(url) { return request('DELETE', url, null); }
  function sse(params, cb) {
    var q = $.param({
      ai_mode: params.ai_mode, user_input: params.user_input || '',
      session_id: params.session_id || '', token: token(),
      extra_json: params.extra ? JSON.stringify(params.extra) : ''
    });
    var es = new EventSource(BASE + '/agent/stream?' + q);
    function on(name, fn) {
      es.addEventListener(name, function (e) {
        var d = {}; try { d = JSON.parse(e.data); } catch (err) { }
        fn(d);
      });
    }
    on('meta', cb.onMeta || function () { });
    on('thinking', cb.onThinking || function () { });
    on('tool_result', cb.onTool || function () { });
    on('delta', cb.onDelta || function () { });
    on('done', function () { cb.onDone && cb.onDone(); es.close(); });
    on('error', function (d) { cb.onError && cb.onError(d); es.close(); });
    es.onerror = function () {
      if (es.readyState === EventSource.CLOSED) { cb.onError && cb.onError({ msg: '连接中断，请重试' }); }
    };
    return es;
  }
  return { BASE: BASE, token: token, user: user, logout: logout, loginSet: loginSet,
    getAccounts: getAccounts, switchAccount: switchAccount, saveAccountWithToken: saveAccountWithToken,
    request: request, get: get, post: post, put: put, del: del, sse: sse, esc: escapeHtml };
})();
