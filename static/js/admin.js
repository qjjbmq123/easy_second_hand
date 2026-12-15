/* 运营控制台逻辑 */
var G_STATUS = { 0: '草稿', 1: '待AI预审', 2: '待人工审核', 3: '已上架', 4: '已售出', 5: '已下架' };
var WO_STATUS = { 0: '待处理', 1: '处理中', 2: '已结案' };
var ROLE = { 0: '普通用户', 1: '客服', 2: '管理员' };

$(function () {
  var u = API.user();
  if (!u || u.role < 1) { location.href = '/login'; return; }
  $('#user-area').html('<span>' + API.esc(u.nickname || u.username) + '（' + ROLE[u.role] + '）</span>' +
    '<a href="javascript:void(0)" onclick="API.logout();location.href=\'/login\'" class="muted">退出</a>');
  if (u.role < 2) { $('#menu-kb, #menu-system, #menu-version, #menu-merchant, #menu-users').hide(); }
  loadDash();
  loadRight();
  loadAdminRegions();
});

function switchPage(name) {
  $('.page').removeClass('active');
  $('#page-' + name).addClass('active');
  $('.sidebar .menu a').removeClass('active');
  $('.sidebar .menu a[data-page=' + name + ']').addClass('active');
  if (name === 'goods') loadGoodsAudit();
  if (name === 'wo') loadWorkorders();
  if (name === 'users') { loadUsers(); loadAdminAddresses(); }
  if (name === 'usage') loadUsage();
  if (name === 'kb') loadKb();
  if (name === 'system') loadSys();
  if (name === 'version') loadVersions();
  if (name === 'merchant') loadMerchants();
}
function toggleSidebar() { $('#sidebar').toggleClass('collapsed'); }
function toggleRight() { $('#right-panel').toggleClass('collapsed'); }

function stat(n, l) { return '<div class="stat"><div class="num">' + n + '</div><div class="lbl">' + l + '</div></div>'; }

function loadDash() {
  API.get('/admin/stats').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var d = res.data;
    $('#stats').html(
      stat(d.user_total, '注册用户') + stat(d.goods_on_shelf, '在售商品') +
      stat(d.goods_wait_audit, '待审核商品') + stat(d.order_total, '订单总数') +
      stat(d.workorder_open, '未结工单') + stat(d.kb_slice, '知识库切片') +
      stat(d.merchant_notify, '商户待办通知'));
    $('#ai-mode-note').text('当前 AI 模式：' + (d.ai_mode === 'real' ? '真实大模型' : '离线模拟（无密钥，演示可用）') + '。');
    API.get('/admin/version/list').then(function (r) {
      if (r.code === 0) $('#dash-version').text(r.data.current);
    });
  });
}

function loadRight() {
  API.get('/admin/system/config').then(function (res) {
    if (res.code !== 0) return;
    var ai = res.data.ai_runtime || {};
    var k = function (v) { return v ? '<span class="tag ok">已配置</span>' : '<span class="tag">未配置</span>'; };
    $('#right-ai').html(
      '<p class="muted">AI 模式：<b>' + (ai.ai_mode === 'real' ? '真实' : '模拟') + '</b></p>' +
      '<p class="muted">大模型：<b>' + API.esc(ai.llm_provider) + '</b></p>' +
      '<p class="muted">DashScope 模型：' + API.esc(ai.dashscope_model) + '</p>' +
      '<p class="muted">Ollama 模型：' + API.esc(ai.ollama_model) + '</p>' +
      '<p class="muted">DashScope Key：' + k(ai.dashscope_key_set) + '</p>' +
      '<p class="muted">Tavily Key：' + k(ai.tavily_key_set) + '</p>' +
      '<p class="muted">MinerU Token：' + k(ai.mineru_token_set) + '</p>');
  });
}

/* 商品审核 */
function loadGoodsAudit(page) {
  var st = $('#goods-status').val();
  API.get('/admin/goods/list', { status: st || undefined, page: page || 1, page_size: 20 }).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data.list || []).forEach(function (g) {
      var risk = g.ai_risk_tag ? '<span class="tag risk">' + API.esc(g.ai_risk_tag) + '</span>' : '<span class="tag ok">无</span>';
      var act = '';
      if (g.status === 1 || g.status === 2) {
        act = '<button class="btn sm ok" onclick="auditGoods(' + g.id + ',\'PASS\')">通过</button> ' +
          '<button class="btn sm danger" onclick="auditGoods(' + g.id + ',\'REJECT\')">拒绝</button>';
      }
      html += '<tr><td>' + g.id + '</td><td>' + API.esc(g.title || '未命名') + '</td><td>¥' + g.price + '</td>' +
        '<td>' + (G_STATUS[g.status] || g.status) + '</td><td>' + risk + '</td><td>' + act + '</td></tr>';
    });
    $('#goods-audit-body').html(html || '<tr><td colspan="6" class="muted">暂无数据</td></tr>');
  });
}
function auditGoods(id, result) {
  var reason = '';
  if (result === 'REJECT') { reason = prompt('请输入拒绝原因：', ''); if (reason === null) return; }
  API.post('/admin/goods/audit/' + id, { audit_result: result, reject_reason: reason }).then(function (res) {
    if (res.code === 0) { toast('已' + (result === 'PASS' ? '通过' : '拒绝'), 'ok'); loadGoodsAudit(); loadDash(); }
    else toast(res.msg, 'err');
  });
}

/* 工单 */
function loadWorkorders(page) {
  var st = $('#wo-status').val();
  API.get('/admin/workorder/list', { status: st || undefined, page: page || 1, page_size: 20 }).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data.list || []).forEach(function (w) {
      var sum = w.ai_summary ? '<span class="tag blue">已生成</span>' : '<span class="tag">未生成</span>';
      var act = '';
      if (w.status !== 2) {
        act = '<button class="btn sm" onclick="woSummary(' + w.id + ')">AI 摘要</button> ' +
          '<button class="btn sm ok" onclick="woClose(' + w.id + ')">结案</button>';
      }
      html += '<tr><td>' + w.id + '</td><td>' + API.esc(w.user_nickname || '') + '</td>' +
        '<td>' + (w.goods_id ? '【商品#' + w.goods_id + '】' : '') + API.esc(w.description || '').substring(0, 40) + '</td>' +
        '<td>' + (WO_STATUS[w.status] || w.status) + '</td><td>' + sum + '</td><td>' + act + '</td></tr>';
    });
    $('#wo-body').html(html || '<tr><td colspan="6" class="muted">暂无工单</td></tr>');
  });
}
function woSummary(id) {
  API.post('/admin/workorder/summary/' + id).then(function (res) {
    if (res.code === 0) { alert(res.data.ai_summary); loadWorkorders(); }
    else toast(res.msg, 'err');
  });
}
function woClose(id) {
  var r = prompt('请输入结案处理结果：', '');
  if (r === null) return;
  API.post('/admin/workorder/close/' + id, { close_result: r }).then(function (res) {
    if (res.code === 0) { toast('已结案', 'ok'); loadWorkorders(); loadDash(); }
    else toast(res.msg, 'err');
  });
}

/* Agent 调试 */
function runAgent() {
  var input = $('#agent-input').val().trim();
  if (!input) { toast('请输入内容', 'err'); return; }
  var mode = $('#agent-mode').val();
  var $out = $('#agent-out');
  $out.append('<div class="role">👤 ' + API.esc(input) + '</div>');
  $out.append('<div class="step">⏳ 处理中…</div>');
  $out.scrollTop(99999);
  var buf = '';
  API.sse({ ai_mode: mode, user_input: input }, {
    onMeta: function (d) { $out.find('.step').last().text('会话 ' + (d.session_id || '')); $out.scrollTop(99999); },
    onThinking: function (d) { $out.append('<div class="step">' + API.esc(d.step || '') + '</div>'); $out.scrollTop(99999); },
    onTool: function (d) {
      var s = d.result ? JSON.stringify(d.result) : '';
      $out.append('<div class="tool">🔧 ' + API.esc(d.tool_name || '') + ' ' + API.esc(s).substring(0, 200) + '</div>');
      $out.scrollTop(99999);
    },
    onDelta: function (d) { buf += d.content || ''; },
    onDone: function () {
      $out.append('<div class="role ai">🤖 输出：</div><pre>' + API.esc(buf) + '</pre>');
      $out.scrollTop(99999);
    },
    onError: function (d) {
      $out.append('<div class="step" style="color:#f87171;">✖ ' + (d.msg || '错误') + '</div>');
      $out.scrollTop(99999);
    }
  });
}

/* 用户管理 */
var adminUserPage = 1;
var adminAddrPage = 1;
function renderAdminPager(sel, total, page, ps, fn) {
  var pages = Math.max(1, Math.ceil(total / ps));
  $(sel).html('<button class="btn sm" ' + (page <= 1 ? 'disabled' : '') + ' onclick="' + fn + '(' + (page - 1) + ')">上一页</button>' +
    '<span class="muted">　' + page + ' / ' + pages + '（共 ' + total + ' 条）　</span>' +
    '<button class="btn sm" ' + (page >= pages ? 'disabled' : '') + ' onclick="' + fn + '(' + (page + 1) + ')">下一页</button>');
}
function loadUsers(page) {
  page = page || 1;
  adminUserPage = page;
  var kw = $('#user-search').val().trim();
  API.get('/admin/user/list', { page: page, page_size: 20, keyword: kw }).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data.list || []).forEach(function (u) {
      html += '<tr><td>' + u.id + '</td><td>' + API.esc(u.username) + '</td><td>' + API.esc(u.nickname) + '</td>' +
        '<td>' + API.esc(u.phone || '-') + '</td>' +
        '<td>' + (ROLE[u.role] || u.role) + '</td><td>' + u.create_time + '</td>' +
        '<td><select onchange="changeRole(' + u.id + ',this.value)">' +
        '<option value="0"' + (u.role === 0 ? ' selected' : '') + '>普通用户</option>' +
        '<option value="1"' + (u.role === 1 ? ' selected' : '') + '>客服</option>' +
        '<option value="2"' + (u.role === 2 ? ' selected' : '') + '>管理员</option></select></td>' +
        '<td>' + (u.reset_requested ? '<span class="tag warn">待重置</span> ' : '') +
        '<button class="btn sm" onclick="adminResetPassword(' + u.id + ')">重置密码</button> ' +
        '<button class="btn sm danger" onclick="adminDeleteUser(' + u.id + ')">注销</button></td></tr>';
    });
    $('#users-body').html(html || '<tr><td colspan="8" class="muted">暂无用户</td></tr>');
    renderAdminPager('#users-pager', res.data.total, res.data.page, res.data.page_size, 'loadUsers');
  });
}
function adminResetPassword(id) {
  if (!confirm('确认将该用户密码重置为 p123456？')) return;
  API.post('/admin/user/reset_password', { user_id: id }).then(function (res) {
    if (res.code === 0) { toast('密码已重置为 p123456', 'ok'); loadUsers(); }
    else toast(res.msg, 'err');
  });
}
function adminDeleteUser(id) {
  if (!confirm('确认注销该账号？注销后该用户将无法登录（历史数据保留）。')) return;
  API.post('/admin/user/delete', { user_id: id }).then(function (res) {
    if (res.code === 0) { toast('账号已注销', 'ok'); loadUsers(); }
    else toast(res.msg, 'err');
  });
}
function changeRole(id, role) {
  API.put('/admin/user/role/' + id, { role: parseInt(role) }).then(function (res) {
    if (res.code === 0) toast('已更新', 'ok'); else { toast(res.msg, 'err'); loadUsers(); }
  });
}

/* 用量日志 */
function loadUsage(page) {
  API.get('/admin/usage/log', { page: page || 1, page_size: 20 }).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data.list || []).forEach(function (l) {
      html += '<tr><td>' + l.id + '</td><td>' + l.user_id + '</td><td>' + API.esc(l.chain_name) + '</td>' +
        '<td>' + API.esc(l.model_name) + '</td><td>' + l.input_tokens + ' / ' + l.output_tokens + '</td>' +
        '<td>' + (l.status === 0 ? '<span class="tag ok">成功</span>' : '<span class="tag risk">失败</span>') + '</td>' +
        '<td>' + l.create_time + '</td></tr>';
    });
    $('#usage-body').html(html || '<tr><td colspan="7" class="muted">暂无日志</td></tr>');
  });
}

/* 向量库 */
function loadKb() {
  API.get('/admin/kb/index/status').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var d = res.data;
    $('#kb-status').html(
      '<p>索引存在：<b>' + (d.index_exist ? '是' : '否') + '</b></p>' +
      '<p>切片总数：<b>' + d.slice_total + '</b></p>' +
      '<p>最近构建：' + API.esc(d.last_build_time || '') + '</p>' +
      '<p>检索后端：<b>' + API.esc(d.backend) + '</b></p>');
  });
}
function rebuildKb() {
  API.post('/admin/kb/rebuild_index').then(function (res) {
    if (res.code === 0) { toast('重建任务已提交：' + res.data.task_id, 'ok'); setTimeout(loadKb, 1500); setTimeout(loadDash, 2000); }
    else toast(res.msg, 'err');
  });
}

/* 系统配置 */
function loadSys() {
  API.get('/admin/system/config').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var d = res.data; delete d.ai_runtime;
    $('#sys-config').html('<pre style="white-space:pre-wrap;font-size:12px;">' + API.esc(JSON.stringify(d, null, 2)) + '</pre>');
  });
}
function testConn(t) {
  var $o = $('#conn-result').removeClass('hidden').text('正在测试 ' + t + ' …');
  API.post('/admin/system/test_conn', { test_target: t }).then(function (res) {
    if (res.code === 0) { $o.text((res.data.ok ? '✅ 连通正常' : '❌ 未连通') + '　' + (res.data.msg || '')); }
    else $o.text('测试失败：' + res.msg);
  });
}
function loadVersions() {
  API.get('/admin/version/list').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var cur = res.data.current, list = res.data.list || [];
    $('#ver-current').text(cur);
    var html = '';
    list.forEach(function (v) {
      var isCur = v.version === cur;
      html += '<tr><td>' + API.esc(v.version) + '</td><td>' + API.esc(v.note || '') + '</td>' +
        '<td>' + (isCur ? '<span class="tag ok">当前</span>' : '<span class="tag">历史</span>') + '</td>' +
        '<td>' + v.create_time + '</td>' +
        '<td>' + (isCur ? '' : '<button class="btn sm" onclick="rollbackVersion(\'' + API.esc(v.version) + '\')">回退</button>') + '</td></tr>';
    });
    $('#ver-body').html(html || '<tr><td colspan="5" class="muted">暂无版本</td></tr>');
    applyAdminFeatures(res.data.features || {});
  });
}
function applyAdminFeatures(f) {
  $('#menu-merchant').toggle(!!f.merchant);
  $('#menu-address').toggle(!!f.address3);
}
function rollbackVersion(version) {
  if (!confirm('确认回退到版本「' + version + '」？')) return;
  API.post('/admin/version/rollback', { version: version }).then(function (res) {
    if (res.code === 0) { toast('已回退到 ' + version, 'ok'); loadVersions(); }
    else toast(res.msg, 'err');
  });
}
var AREGIONS = [];
function loadAdminRegions() {
  $.getJSON('/static/data/regions.json').then(function (data) {
    AREGIONS = data || [];
    renderAeProvince();
  });
}
function renderAeProvince(selected) {
  var html = '<option value="">请选择省份</option>';
  AREGIONS.forEach(function (p) { html += '<option value="' + API.esc(p.name) + '">' + API.esc(p.name) + '</option>'; });
  $('#ae-prov').html(html);
  if (selected) $('#ae-prov').val(selected);
  renderAeCity();
}
function renderAeCity(selected) {
  var prov = $('#ae-prov').val();
  var p = AREGIONS.find(function (x) { return x.name === prov; });
  var cities = (p && p.children) || [];
  var html = '<option value="">请选择市/县</option>';
  cities.forEach(function (c) { html += '<option value="' + API.esc(c.name) + '">' + API.esc(c.name) + '</option>'; });
  $('#ae-city').html(html);
  if (selected) $('#ae-city').val(selected);
  renderAeDistrict();
}
function renderAeDistrict(selected) {
  var prov = $('#ae-prov').val(), city = $('#ae-city').val();
  var p = AREGIONS.find(function (x) { return x.name === prov; });
  var c = p && (p.children || []).find(function (x) { return x.name === city; });
  var dists = (c && c.children) || [];
  var html = '<option value="">请选择区/镇</option>';
  dists.forEach(function (d) { html += '<option value="' + API.esc(d.name) + '">' + API.esc(d.name) + '</option>'; });
  $('#ae-district').html(html);
  if (selected) $('#ae-district').val(selected);
}
function loadAdminAddresses(page) {
  page = page || 1;
  adminAddrPage = page;
  var kw = $('#addr-search').val().trim();
  API.get('/admin/address/list', { page: page, page_size: 20, keyword: kw }).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data.list || []).forEach(function (a) {
      html += '<tr><td>' + a.id + '</td><td>' + API.esc(a.username || '') + '(' + API.esc(a.nickname || '') + ')</td>' +
        '<td>' + API.esc(a.receiver_name) + '</td><td>' + API.esc(a.phone) + '</td>' +
        '<td>' + API.esc(a.province || '') + '/' + API.esc(a.city || '') + '/' + API.esc(a.district || '') + '</td>' +
        '<td>' + API.esc(a.detail || '') + '</td>' +
        '<td><button class="btn sm" onclick="editAdminAddress(' + a.id + ')">编辑</button></td></tr>';
    });
    $('#addr-admin-body').html(html || '<tr><td colspan="7" class="muted">暂无地址</td></tr>');
    renderAdminPager('#addr-pager', res.data.total, res.data.page, res.data.page_size, 'loadAdminAddresses');
  });
}
function editAdminAddress(id) {
  API.get('/admin/address/list', { page_size: 200 }).then(function (res) {
    var a = (res.data.list || []).find(function (x) { return x.id === id; });
    if (!a) return;
    window._aeId = id;
    $('#addr-edit-id').text('#' + id);
    $('#ae-name').val(a.receiver_name);
    $('#ae-phone').val(a.phone);
    $('#ae-detail').val(a.detail);
    renderAeProvince(a.province);
    renderAeCity(a.city);
    renderAeDistrict(a.district);
    $('#addr-edit-form').show();
  });
}
function saveAdminAddress() {
  var id = window._aeId;
  if (!id) return;
  var prov = $('#ae-prov').val(), city = $('#ae-city').val(), dist = $('#ae-district').val();
  if (!prov || !city || !dist) { toast('请选择省/市/区', 'err'); return; }
  API.put('/admin/address/' + id, {
    receiver_name: $('#ae-name').val(), phone: $('#ae-phone').val(),
    province: prov, city: city, district: dist, detail: $('#ae-detail').val()
  }).then(function (res) {
    if (res.code === 0) { toast('已保存', 'ok'); $('#addr-edit-form').hide(); loadAdminAddresses(); }
    else toast(res.msg, 'err');
  });
}
function loadMerchants() {
  API.get('/admin/merchant/list').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var html = '';
    (res.data || []).forEach(function (m) {
      var ai = m.ai_review || [];
      var red = ai.filter(function (x) { return x.risk !== 'normal'; }).length;
      var act = '<button class="btn sm" onclick="viewMerchant(' + m.user_id + ')">查看材料</button>';
      if (m.status === 0) act += ' <button class="btn sm ok" onclick="auditMerchant(' + m.user_id + ',\'approve\')">确认通过</button> <button class="btn sm danger" onclick="auditMerchant(' + m.user_id + ',\'reject\')">打回</button>';
      if (m.status === 1) act += ' <button class="btn sm ok" onclick="auditMerchant(' + m.user_id + ',\'approve\')">复核通过</button> <button class="btn sm danger" onclick="auditMerchant(' + m.user_id + ',\'reject\')">打回</button>';
      if (m.status === 3) act += ' <button class="btn sm ok" onclick="auditMerchant(' + m.user_id + ',\'verify_approve\')">申诉核对通过</button> <button class="btn sm danger" onclick="auditMerchant(' + m.user_id + ',\'verify_reject\')">申诉不通过</button>';
      if (m.status === 4) act += ' <button class="btn sm" onclick="auditMerchant(' + m.user_id + ',\'cancel\')">取消认证</button>';
      var badge = m.notify_admin ? ' <span class="tag risk">⚠新</span>' : '';
      html += '<tr><td>' + m.id + '</td><td>' + API.esc(m.username) + '</td><td>' + API.esc(m.nickname) + '</td>' +
        '<td>' + API.esc(m.shop_name || '') + '</td>' +
        '<td>' + API.esc(m.status_label || m.status) + badge + (red ? ' <span class="tag risk">' + red + ' 项标红</span>' : '') + '</td>' +
        '<td>' + (m.materials || []).length + ' 份' + (m.reject_reason ? '<div class="muted" style="font-size:11px;">' + API.esc(m.reject_reason) + '</div>' : '') + '</td>' +
        '<td>' + act + '</td></tr>';
    });
    $('#merchant-body').html(html || '<tr><td colspan="7" class="muted">暂无入驻申请</td></tr>');
  });
}
function viewMerchant(userId) {
  API.get('/admin/merchant/list').then(function (res) {
    var m = (res.data || []).find(function (x) { return x.user_id === userId; });
    if (!m) return;
    API.post('/admin/merchant/read', { user_id: userId });
    var mats = m.materials || [];
    var review = m.ai_review || [];
    var map = {};
    review.forEach(function (r) { map[r.file] = r; });
    var verdictTxt = { pass: 'AI 初审通过（无明显问题）', suspect: 'AI 初审发现疑似问题', reject: 'AI 初审发现明显漏洞' }[m.ai_verdict] || '';
    var html = '<h3>商户材料审核 · ' + API.esc(m.shop_name || '') + '</h3>' +
      '<p class="muted" style="font-size:12px;">用户：' + API.esc(m.username) + '　材料 ' + mats.length + ' 份　' + API.esc(verdictTxt) + '</p>' +
      (m.appeal_reason ? '<p class="muted" style="font-size:12px;">商户申诉理由：' + API.esc(m.appeal_reason) + '</p>' : '');
    mats.forEach(function (file) {
      var rv = map[file] || { risk: 'normal', reason: '' };
      var isRed = rv.risk !== 'normal';
      var isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(file);
      html += '<div style="border:1px solid ' + (isRed ? '#dc2626' : 'var(--border)') + ';border-radius:8px;padding:10px;margin:10px 0;' + (isRed ? 'background:#fef2f2;' : '') + '">' +
        (isRed ? '<div class="text-danger" style="font-weight:600;">⚠ ' + API.esc(rv.reason || '需人工复核') + '</div>' : '<div class="muted" style="font-size:12px;">AI 初审：正常</div>') +
        (isImg ? '<img src="' + API.esc(file) + '" style="max-width:100%;max-height:260px;border-radius:6px;margin-top:6px;">' : '<a href="' + API.esc(file) + '" target="_blank">查看 PDF 材料</a>') +
        '</div>';
    });
    var actBtns = '';
    if (m.status === 0) actBtns = '<button class="btn sm ok" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'approve\')">确认通过</button> <button class="btn sm danger" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'reject\')">打回</button>';
    if (m.status === 1) actBtns = '<button class="btn sm ok" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'approve\')">复核通过</button> <button class="btn sm danger" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'reject\')">打回</button>';
    if (m.status === 3) actBtns = '<button class="btn sm ok" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'verify_approve\')">申诉核对通过</button> <button class="btn sm danger" onclick="$(\'.modal-overlay\').last().remove();auditMerchant(' + m.user_id + ',\'verify_reject\')">申诉不通过</button>';
    html += '<div class="mt16"><button class="btn sm" onclick="$(\'.modal-overlay\').last().remove()">关闭</button> ' + actBtns + '</div>';
    var $m = $('<div class="modal-overlay"></div>').appendTo('body');
    $m.append('<div class="card" style="width:560px;max-height:82vh;overflow:auto;">' + html + '</div>');
  });
}
function auditMerchant(id, action) {
  if (action === 'reject' || action === 'verify_reject') {
    var reason = prompt(action === 'verify_reject' ? '请输入申诉核对不通过原因：' : '请输入打回原因：', '材料不完整或存疑');
    if (reason === null) return;
    API.post('/admin/merchant/audit', { user_id: id, action: action, reason: reason }).then(function (res) {
      if (res.code === 0) { toast('已处理', 'ok'); loadMerchants(); loadDash(); } else toast(res.msg, 'err');
    });
  } else {
    API.post('/admin/merchant/audit', { user_id: id, action: action }).then(function (res) {
      if (res.code === 0) { toast('已处理', 'ok'); loadMerchants(); loadDash(); } else toast(res.msg, 'err');
    });
  }
}
