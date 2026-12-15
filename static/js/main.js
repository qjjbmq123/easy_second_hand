/* C 端逻辑：商品浏览 / 发布 / 聊天 / 订单 / 个人中心 / 收藏 / 推荐 */
var G_STATUS = { 0: '草稿', 1: '待AI预审', 2: '待人工审核', 3: '已上架', 4: '已售出', 5: '已下架' };
var O_STATUS = { 0: '待付款', 1: '待发货', 2: '待收货', 3: '已完成', 4: '申请退款', 5: '已关闭' };
var WO_STATUS = { 0: '待处理', 1: '处理中', 2: '已结案' };
var HOT_KEYWORDS = ['手机', '笔记本', '相机', '扫地机器人', '平板', '电竞椅', 'iPhone', 'ThinkPad'];

var state = { cat: null, topCat: null, allCats: [], page: 1, keyword: '', detail: null,
              chatTo: null, chatToName: '', editGoodsId: null, galImages: [], galIndex: 0,
              recPage: 1, recLoading: false, recHasMore: false, shopUserId: null,
              carSlides: [], carIndex: 0, carTimer: null, lbScale: 1, payOrderId: null, orderMap: {},
              dnd: false, unreadCount: 0 };

$(function () {
  var u = API.user();
  if (u && u.role > 0) { location.href = '/admin'; return; }
  renderUserArea();
  loadCategories();
  loadRecommend();
  loadCarousel();
  loadAds();
  initNotify();
  loadVersion();
  loadRegions();
  $('#addr-prov').on('change', function () { renderCitySelect(); });
  $('#addr-city').on('change', function () { renderDistrictSelect(); });
  renderSearchPanel();
  $('#detail-img').on('dblclick', openLightbox);
  $(document).on('keydown', function (e) { if (e.key === 'Escape') closeLightbox(); });
  $('#img-lightbox').on('wheel', function (e) {
    e.preventDefault();
    var delta = (e.originalEvent && e.originalEvent.deltaY) || 0;
    state.lbScale = Math.min(6, Math.max(1, state.lbScale + (delta > 0 ? -0.2 : 0.2)));
    $('#img-lightbox-img').css('transform', 'scale(' + state.lbScale + ')');
  });
  if (API.token()) { loadQuota(); loadProfile(); }
  $(window).on('scroll', function () {
    var st = $(this).scrollTop();
    if (st > 400) $('#back-top').show(); else $('#back-top').hide();
    if ($('#view-home').is(':visible') && st + $(window).height() >= $(document).height() - 80) {
      loadMoreRecommend();
    }
  });
});
function backTop() { $('html,body').animate({ scrollTop: 0 }, 300); }
function renderAdList(ads) {
  if (!ads.length) return '<div class="ad-empty">广告位</div>';
  return ads.map(function (a) {
    var img = '<img src="' + API.esc(a.image) + '" alt="' + API.esc(a.title || '广告') + '">';
    return a.link
      ? '<a class="ad-item" href="' + API.esc(a.link) + '" target="_blank" rel="noopener">' + img + '</a>'
      : '<div class="ad-item">' + img + '</div>';
  }).join('');
}
function loadVersion() {
  API.get('/version/current').then(function (res) {
    if (res.code === 0) { $('#footer-version').text(res.data.current || '-'); applyFeatures(res.data.features || {}); }
  });
}
function applyFeatures(f) {
  window.FEAT = f || {};
  $('.pf-item[data-pf=merchant]').toggle(!!window.FEAT.merchant);
  $('.pf-item[data-pf=favorites]').toggle(!!window.FEAT.favorite);
  $('#fav-btn').toggle(!!window.FEAT.favorite);
  $('#btn-estimate, #btn-gen, #btn-aiask, #btn-aireply').toggle(!!window.FEAT.ai);
  $('.pf-item[data-pf=ai]').toggle(!!window.FEAT.account_ai);
  $('#rec-cats-wrap, #rec-wrap').toggle(!!window.FEAT.recommend);
  if (!window.FEAT.params) $('#params-card').hide();
  $('#ad-side, #ad-side-right').toggle(!!window.FEAT.ad);
  if (!window.FEAT.notify) $('#msg-dot').hide();
  $('.app-footer').toggle(!!window.FEAT.version);
}
function updateToLatest() {
  var u = API.user();
  if (!u || u.role !== 2) {
    // 非管理员：同步到管理员设置的当前版本
    API.get('/version/current').then(function (res) {
      if (res.code === 0) {
        var cur = res.data.current || '-';
        applyFeatures(res.data.features || {});
        toast('已同步到管理员设置版本 ' + cur, 'ok');
        setTimeout(function () { location.reload(); }, 800);
      }
    });
    return;
  }
  if (!confirm('确认更新到最新版本？')) return;
  API.post('/admin/version/update').then(function (res) {
    if (res.code === 0) { toast('已更新：' + res.data.current, 'ok'); loadVersion(); }
    else toast(res.msg, 'err');
  });
}
function initNotify() {
  state.dnd = localStorage.getItem('esh_dnd') === '1';
  $('#dnd-btn').text(state.dnd ? '🔕 勿扰开' : '🔔 音效开');
  loadUnread();
  setInterval(function () {
    if (!API.token()) return;
    API.get('/chat/unread').then(function (res) {
      if (res.code !== 0) return;
      var n = res.data.unread || 0;
      if (n > state.unreadCount && !state.dnd) playNotifySound();
      state.unreadCount = n;
      updateMsgDot();
    });
  }, 8000);
}
function loadUnread() {
  if (!API.token()) { updateMsgDot(); return; }
  API.get('/chat/unread').then(function (res) {
    if (res.code !== 0) return;
    state.unreadCount = res.data.unread || 0;
    updateMsgDot();
  });
}
function updateMsgDot() {
  $('#msg-dot').toggleClass('hidden', state.unreadCount <= 0);
}
function toggleDnd() {
  state.dnd = !state.dnd;
  localStorage.setItem('esh_dnd', state.dnd ? '1' : '0');
  $('#dnd-btn').text(state.dnd ? '🔕 勿扰开' : '🔔 音效开');
  toast(state.dnd ? '已开启勿扰模式，消息将静音' : '已关闭勿扰模式', 'info');
}
function playNotifySound() {
  try {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    window._audioCtx = window._audioCtx || new AC();
    var ctx = window._audioCtx, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = 'sine'; o.frequency.value = 880;
    o.connect(g); g.connect(ctx.destination);
    g.gain.setValueAtTime(0.2, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);
    o.start(); o.stop(ctx.currentTime + 0.4);
  } catch (e) {}
}
function loadAds() {
  API.get('/ads').then(function (res) {
    if (res.code !== 0) return;
    var ads = res.data || [];
    var left = [], right = [];
    ads.forEach(function (a, i) { (i % 2 === 0 ? left : right).push(a); });
    $('#ad-side').html(renderAdList(left));
    $('#ad-side-right').html(renderAdList(right));
  });
}
function openLightbox() {
  var src = $('#detail-img').attr('src');
  if (!src) return;
  state.lbScale = 1;
  $('#img-lightbox-img').attr('src', src).css('transform', 'scale(1)');
  $('#img-lightbox').removeClass('hidden');
}
function closeLightbox() {
  state.lbScale = 1;
  $('#img-lightbox').addClass('hidden');
  $('#img-lightbox-img').attr('src', '').css('transform', 'scale(1)');
}
function openPay(id) {
  var o = state.orderMap[id];
  if (!o) { toast('订单不存在', 'err'); return; }
  state.payOrderId = id;
  $('#pay-amount').text(o.pay_price.toFixed(2));
  $('#pay-amount2').text(o.pay_price.toFixed(2));
  $('#pay-order-no').text(o.order_no);
  $('#pay-goods').text(o.goods_title || ('#' + o.goods_id));
  $('#pay-modal').removeClass('hidden');
}
function closePay() {
  $('#pay-modal').addClass('hidden');
  state.payOrderId = null;
}
function confirmPay() {
  if (!state.payOrderId) return;
  API.put('/order/status/' + state.payOrderId, { status: 1 }).then(function (res) {
    if (res.code === 0) { toast('支付成功', 'ok'); closePay(); loadOrders(); loadMyGoods(); }
    else toast(res.msg, 'err');
  });
}

function needLogin() {
  if (!API.token()) { location.href = '/login'; return false; }
  return true;
}

function showView(name) {
  if (name !== 'home' && name !== 'category' && name !== 'shop' && !needLogin()) return;
  if (!$('#view-' + name).length) name = 'home';
  $('.view').addClass('hidden');
  $('#view-' + name).removeClass('hidden');
  $('.topbar nav a').removeClass('active');
  $('.topbar nav a[data-view=' + name + ']').addClass('active');
  if (name === 'orders') loadOrders(1);
  if (name === 'messages') loadContacts();
  if (name === 'profile') { loadProfile(); loadAddresses(); loadQuota(); loadMyGoods(); loadMyWorkorders(); loadFavorites(); showPf('info'); }
  if (name === 'publish') fillCatOptions();
  if (name === 'home') { loadRecommend(); loadCarousel(); }
  if (name === 'category') { loadCategories(); loadGoods(1); }
  if (name === 'shop') loadShop();
}

function renderUserArea() {
  var u = API.user();
  if (u) {
    $('#user-area').html('<span>' + API.esc(u.nickname || u.username) + '</span>' +
      '<a href="javascript:void(0)" onclick="doLogout()" class="muted">退出</a>');
  } else {
    $('#user-area').html('<a href="/login" class="btn sm primary">登录 / 注册</a>');
  }
}
function doLogout() { API.logout(); location.href = '/login'; }

/* ---------- 搜索面板 ---------- */
function getHistory() { try { return JSON.parse(localStorage.getItem('esh_hist') || '[]'); } catch (e) { return []; } }
function setHistory(h) { localStorage.setItem('esh_hist', JSON.stringify(h)); }
function addHistory(kw) {
  kw = (kw || '').trim(); if (!kw) return;
  var h = getHistory().filter(function (x) { return x !== kw; });
  h.unshift(kw); setHistory(h.slice(0, 10));
}
function renderSearchPanel() {
  var hist = getHistory();
  $('#sp-history').html(hist.length ? hist.map(function (k) {
    return '<span class="sp-tag" onclick="pickSearch(\'' + String(k).replace(/'/g, "\\'") + '\')">' + API.esc(k) + '</span>';
  }).join('') : '<span class="muted" style="font-size:12px;">暂无历史</span>');
  $('#sp-history-wrap').toggle(hist.length > 0);
  $('#sp-hot').html(HOT_KEYWORDS.map(function (k) {
    return '<span class="sp-tag" onclick="pickSearch(\'' + k + '\')">' + k + '</span>';
  }).join(''));
}
function showSearchPanel() { renderSearchPanel(); $('#search-panel').removeClass('hidden'); }
function hideSearchPanel() { setTimeout(function () { $('#search-panel').addClass('hidden'); }, 250); }
function pickSearch(k) { $('#kw').val(k); $('#search-panel').addClass('hidden'); doSearch(); }
function clearHistory() { localStorage.removeItem('esh_hist'); renderSearchPanel(); }

/* ---------- 首页 & 分类 ---------- */
function loadCategories() {
  API.get('/category/list').then(function (res) {
    if (res.code !== 0) return;
    state.allCats = res.data || [];
    renderCatTabs();
    renderKindChips();
  });
}
function renderCatTabs() {
  var html = '<a href="javascript:void(0)" class="cat-tab ' + (state.topCat ? '' : 'active') + '" onclick="pickTopCat(null)">全部</a>';
  state.allCats.forEach(function (c) {
    if (c.parent_id === 0) {
      html += '<a href="javascript:void(0)" class="cat-tab ' + (state.topCat === c.id ? 'active' : '') + '" onclick="pickTopCat(' + c.id + ')">' + API.esc(c.name) + '</a>';
    }
  });
  $('#cat-tabs').html(html);
}
function renderKindChips() {
  if (!state.topCat) { $('#kind-chips').hide(); return; }
  var chips = state.allCats.filter(function (s) { return s.parent_id === state.topCat; });
  if (!chips.length) { $('#kind-chips').hide(); return; }
  var html = '<a href="javascript:void(0)" class="chip ' + (state.cat ? '' : 'active') + '" onclick="pickCat(null)">全部</a>';
  chips.forEach(function (s) {
    html += '<a href="javascript:void(0)" class="chip ' + (state.cat === s.id ? 'active' : '') + '" onclick="pickCat(' + s.id + ')">' + API.esc(s.name) + '</a>';
  });
  $('#kind-chips-inner').html(html);
  $('#kind-chips').show();
}
function pickTopCat(id) {
  state.topCat = id; state.cat = null;
  renderCatTabs(); renderKindChips(); loadGoods(1);
  showView('category');
}
function pickCat(id) { state.cat = id; renderKindChips(); loadGoods(1); }

function loadGoods(page) {
  state.page = page || 1;
  var params = { page: state.page, page_size: 12 };
  if (state.cat) params.category_id = state.cat;
  else if (state.topCat) params.category_id = state.topCat;
  if (state.keyword) params.keyword = state.keyword;
  var fmin = $('#f-min').val(), fmax = $('#f-max').val();
  if (fmin) params.min_price = fmin;
  if (fmax) params.max_price = fmax;
  var fs = $('#f-ship').val(); if (fs !== '' && fs != null) params.free_shipping = fs;
  var cl = $('#f-cond').val(); if (cl !== '' && cl != null) params.condition_level = cl;
  var so = $('#f-sort').val(); if (so && so !== 'default') params.sort = so;
  API.get('/goods/list', params).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    renderGoods(res.data.list || []);
    renderPager('#home-pager', res.data.total, res.data.page, res.data.page_size, loadGoods);
  });
}
function renderGoods(list) {
  var html = '';
  list.forEach(function (g) {
    html += goodsCardHtml(g);
  });
  $('#goods-grid').html(html || '<p class="muted">暂无商品</p>');
}
function maskName(name) {
  name = name || '';
  var chars = Array.from(name);
  var n = chars.length;
  if (n <= 1) return name;
  if (n === 2) return chars[0] + '*';
  return chars[0] + '*'.repeat(n - 2) + chars[n - 1];
}
function goodsCardHtml(g) {
  var ship = (g.free_shipping == 1)
    ? '<span class="ship-tag ship-yes">包邮</span>'
    : '<span class="ship-tag ship-no">不包邮</span>';
  return '<div class="goods-card" onclick="showDetail(' + g.id + ')">' +
    '<img src="' + API.esc(g.cover || '/static/img/avatar.svg') + '" alt="">' +
    '<div class="body">' +
    '<div class="title">' + API.esc(g.title || '未命名') + '</div>' +
    '<div class="price-row"><span class="price">¥' + g.price + '</span>' + ship + '</div>' +
    '<div class="meta">' + API.esc(g.condition_desc || '') + '</div>' +
    '<div class="seller-row"><img src="' + API.esc(g.seller_avatar || '/static/img/avatar.svg') + '">' +
    '<span>' + API.esc(maskName(g.seller_nickname)) + '</span></div>' +
    '</div></div>';
}
function renderPager(sel, total, page, ps, fn) {
  var pages = Math.max(1, Math.ceil(total / ps));
  $(sel).html('<button ' + (page <= 1 ? 'disabled' : '') + ' onclick="' + fn.name + '(' + (page - 1) + ')">上一页</button>' +
    '<span class="muted">' + page + ' / ' + pages + '（共 ' + total + ' 件）</span>' +
    '<button ' + (page >= pages ? 'disabled' : '') + ' onclick="' + fn.name + '(' + (page + 1) + ')">下一页</button>');
}
function doSearch() {
  state.keyword = $('#kw').val().trim();
  if (state.keyword) addHistory(state.keyword);
  state.topCat = null; state.cat = null;
  renderCatTabs(); renderKindChips();
  showView('category'); loadGoods(1);
}

function loadRecommend() {
  state.recPage = 1; state.recHasMore = false; state.recLoading = false;
  $('#rec-more').html('');
  fetchRecPage(1);
}
function fetchRecPage(page) {
  if (state.recLoading) return;
  state.recLoading = true;
  var logged = !!API.token();
  var url = logged ? '/goods/recommend' : '/goods/list';
  var params = { page: page, page_size: 8 };
  if (!logged) params.sort = 'newest';
  API.get(url, params).then(function (res) {
    state.recLoading = false;
    if (res.code !== 0) return;
    var d = res.data || {};
    var list = d.goods || d.list || [];
    if (page === 1) {
      $('#rec-title').text(logged ? '为你推荐' : '最新上架');
      if (logged) renderRecCats(d.categories || []);
      else $('#rec-cats').html('');
      $('#rec-grid').html(list.map(goodsCardHtml).join('') || '<p class="muted">暂无商品</p>');
    } else {
      $('#rec-grid').append(list.map(goodsCardHtml).join(''));
    }
    state.recPage = page;
    var total = d.total || 0;
    state.recHasMore = (d.has_more !== undefined && d.has_more !== null) ? d.has_more : (total > page * 8);
    $('#rec-more').html(state.recHasMore
      ? '<p style="text-align:center;margin-top:12px;"><button class="btn" onclick="loadMoreRecommend()">加载更多</button></p>'
      : '<p class="muted" style="text-align:center;margin-top:12px;">已加载全部商品</p>');
    maybeAutoFill();
  });
}
function maybeAutoFill() {
  if (!state.recHasMore || state.recLoading) return;
  if ($(document).height() <= $(window).height() + 40) {
    setTimeout(loadMoreRecommend, 120);
  }
}
function loadMoreRecommend() {
  if (!state.recHasMore || state.recLoading) return;
  fetchRecPage(state.recPage + 1);
}
function renderRecCats(cats) {
  $('#rec-cats').html(cats.length ? cats.map(function (c) {
    return '<span class="chip" onclick="pickTopCat(' + c.id + ')">' + API.esc(c.name) + '</span>';
  }).join('') : '');
}

/* ---------- 首页轮播 ---------- */
function loadCarousel() {
  API.get('/goods/list', { page_size: 6, sort: 'views' }).then(function (res) {
    if (res.code !== 0 || !res.data.list || !res.data.list.length) { $('#carousel-wrap').hide(); return; }
    state.carSlides = res.data.list;
    state.carIndex = 0;
    $('#carousel-wrap').show();
    renderCarousel();
    startCarTimer();
  });
}
function renderCarousel() {
  var n = state.carSlides.length;
  if (!n) return;
  $('#carousel').html(state.carSlides.map(function (g) {
    return '<div class="car-slide" onclick="showDetail(' + g.id + ')">' +
      '<div class="car-body">' +
      '<div class="car-img"><img src="' + API.esc(g.cover || '/static/img/avatar.svg') + '"></div>' +
      '<div class="car-info">' +
      '<div class="car-title">' + API.esc(g.title || '') + '</div>' +
      '<div class="car-price">¥' + g.price + '</div>' +
      '<div class="car-meta">' + API.esc((g.condition_desc || '') + ' · ' + (g.trade_type === 0 ? '邮寄' : '自提') + ' · 浏览 ' + (g.view_count || 0)) + '</div>' +
      '<div class="car-desc">' + API.esc((g.description || '').slice(0, 100)) + '</div>' +
      '</div></div></div>';
  }).join(''));
  $('#carousel').css('transform', 'translateX(-' + (state.carIndex * 100) + '%)');
  $('#car-dots').html(state.carSlides.map(function (_, i) {
    return '<span class="dot ' + (i === state.carIndex ? 'active' : '') + '" onclick="carGo(' + i + ')"></span>';
  }).join(''));
}
function carGo(i) {
  var n = state.carSlides.length;
  if (!n) return;
  state.carIndex = (i + n) % n;
  renderCarousel();
  startCarTimer();
}
function carMove(d) { carGo(state.carIndex + d); }
function startCarTimer() {
  if (state.carTimer) { clearInterval(state.carTimer); state.carTimer = null; }
  if (state.carSlides.length > 1) {
    state.carTimer = setInterval(function () { carMove(1); }, 4000);
  }
}


/* ---------- 详情 & 图库 ---------- */
function showDetail(id) {
  if (!needLogin()) return;
  API.get('/goods/detail/' + id).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    state.detail = res.data;
    var g = state.detail;
    $('#detail-title').text(g.title || '未命名');
    $('#detail-price').text('¥' + g.price);
    $('#detail-meta').text((g.condition_desc || '') + ' · ' + (g.trade_type === 0 ? '邮寄' : '自提') + ' · 浏览 ' + (g.view_count || 0) + ' 次');
    var brandTxt = [];
    if (g.brand) brandTxt.push('品牌：' + g.brand);
    if (g.model) brandTxt.push('型号：' + g.model);
    $('#detail-brand').text(brandTxt.join('　'));
    $('#detail-cat').text(g.category_path ? ('分类：' + g.category_path) : '');
    $('#detail-desc').text(g.description || '');
    var params = (window.FEAT && window.FEAT.params === false) ? [] : (g.params || []);
    if (params.length) {
      $('#detail-params').html(params.map(function (p) {
        return '<tr><td>' + API.esc(p.name) + '</td><td>' + API.esc(p.value) + '</td></tr>';
      }).join(''));
      $('#params-card').show();
    } else {
      $('#detail-params').html('');
      $('#params-card').hide();
    }
    var s = g.seller || {};
    $('#detail-seller-card').html('<img src="' + API.esc(s.avatar || '/static/img/avatar.svg') + '">' +
      '<div class="grow"><div class="name">' + API.esc(s.nickname || '未知卖家') + '</div>' +
      '<div class="muted" style="font-size:12px;">' + (s.create_time ? ('注册于 ' + s.create_time.slice(0, 10)) : '') + '</div></div>' +
      '<button class="btn sm primary" onclick="openShop(' + s.id + ')">进入店铺</button>');
    state.galImages = (g.attachments || []).filter(function (a) { return a.attach_type === 0; }).map(function (a) { return a.file_path; });
    if (!state.galImages.length) state.galImages = ['/static/img/avatar.svg'];
    state.galIndex = 0;
    renderGallery();
    updateFavBtn();
    $('#est-out').addClass('hidden');
    showView('detail');
    loadRelated(id);
  });
}
function renderGallery() {
  $('#detail-img').attr('src', state.galImages[state.galIndex]);
  var html = '';
  state.galImages.forEach(function (src, i) {
    html += '<img src="' + API.esc(src) + '" class="' + (i === state.galIndex ? 'active' : '') + '" onclick="state.galIndex=' + i + ';renderGallery()">';
  });
  $('#detail-thumbs').html(html);
}
function galMove(d) {
  var n = state.galImages.length;
  state.galIndex = (state.galIndex + d + n) % n;
  renderGallery();
}
function updateFavBtn() {
  var fav = !!(state.detail && state.detail.is_favorited);
  $('#fav-btn').text(fav ? '已收藏' : '收藏').toggleClass('ok', fav);
}
function toggleFav() {
  if (!state.detail) return;
  var id = state.detail.id;
  var url = state.detail.is_favorited ? '/favorite/remove' : '/favorite/add';
  API.post(url, { goods_id: id }).then(function (res) {
    if (res.code === 0) {
      state.detail.is_favorited = res.data.is_favorited;
      updateFavBtn();
      toast(state.detail.is_favorited ? '已收藏' : '已取消收藏', 'ok');
    } else toast(res.msg, 'err');
  });
}
function reportGoods() {
  if (!state.detail) return;
  var $m = $('<div class="modal-overlay"></div>').appendTo('body');
  $m.append('<div class="card" style="width:420px;"><h3>举报商品</h3>' +
    '<p class="muted" style="font-size:12px;margin:6px 0;">举报「' + API.esc(state.detail.title || '') + '」</p>' +
    '<div class="form"><label>举报原因</label><textarea id="report-reason" placeholder="如：疑似违禁品 / 信息不实 / 引导线下交易"></textarea></div>' +
    '<div class="mt16"><button class="btn sm" onclick="$(\'.modal-overlay\').last().remove()">取消</button> ' +
    '<button class="btn sm danger" onclick="submitReport(' + state.detail.id + ')">提交举报</button></div></div>');
}
function submitReport(goodsId) {
  var reason = $('#report-reason').val().trim();
  if (!reason) { toast('请填写举报原因', 'err'); return; }
  var fd = new FormData();
  fd.append('goods_id', goodsId);
  fd.append('description', reason);
  API.post('/workorder/submit', fd, { form: true }).then(function (res) {
    if (res.code === 0) { toast('举报已提交，客服将处理', 'ok'); $('.modal-overlay').last().remove(); }
    else toast(res.msg, 'err');
  });
}
function loadRelated(id) {
  API.get('/goods/related/' + id).then(function (res) {
    if (res.code !== 0) return;
    var list = res.data || [];
    if (!list.length) { $('#related-wrap').hide(); return; }
    $('#related-grid').html(list.map(goodsCardHtml).join(''));
    $('#related-wrap').show();
  });
}
function openShop(userId) {
  state.shopUserId = userId;
  showView('shop');
}
function loadShop() {
  if (!state.shopUserId) return;
  $('#shop-seller').html('<p class="muted">加载中…</p>');
  API.get('/shop/' + state.shopUserId).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var s = res.data.seller || {};
    $('#shop-seller').html(
      '<img src="' + API.esc(s.avatar || '/static/img/avatar.svg') + '">' +
      '<div class="grow"><div class="name" style="font-size:16px;">' + API.esc(s.shop_name || s.nickname || '卖家') +
      (s.merchant_status === 2 ? ' <span class="tag ok">官方认证</span>' : '') + '</div>' +
      '<div class="muted" style="font-size:12px;">' + (s.create_time ? ('注册于 ' + s.create_time.slice(0, 10)) : '') + '</div></div>');
    $('#shop-count').text(res.data.total || 0);
    var list = res.data.goods || [];
    $('#shop-grid').html(list.length ? list.map(goodsCardHtml).join('') : '<p class="muted">该卖家暂无在售商品</p>');
  }).fail(function () {
    $('#shop-seller').html('<p class="muted">店铺加载失败，请重启服务后刷新重试</p>');
  });
}
function aiEstimate() {
  if (!state.detail) return;
  var buf = '';
  var $out = $('#est-out').removeClass('hidden').text('AI 估价中…');
  API.sse({ ai_mode: 'estimate_price', user_input: state.detail.title || '', extra: { goods_id: state.detail.id } }, {
    onThinking: function (d) { $out.text('正在' + (d.step || '处理') + '…'); },
    onDelta: function (d) { buf += d.content || ''; },
    onDone: function () {
      try {
        var r = JSON.parse(buf);
        var html = '<b>参考区间：¥' + r.min_price + ' ~ ¥' + r.max_price + '</b>';
        var srcs = r.sources || [];
        if (srcs.length) {
          html += '<div style="margin-top:8px;font-size:13px;">';
          srcs.forEach(function (s) {
            html += '<div>' + API.esc(s.name) + '：' + (s.found ? ('¥' + s.min + ' ~ ¥' + s.max) : '暂无数据') + '</div>';
          });
          html += '</div>';
        }
        html += '<div class="text-danger" style="margin-top:8px;">' + API.esc(r.warning || '') + '</div>';
        $out.html(html);
      } catch (e) { $out.text('估价结果解析失败'); }
    },
    onError: function (d) { $out.text('估价失败：' + (d.msg || '') + (d.code === 50005 ? '（AI 配额已耗尽）' : '')); }
  });
}

/* ---------- 购买 / 聊天 ---------- */
function chooseAddress(cb) {
  API.get('/user/address').then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var list = res.data || [];
    if (!list.length) { toast('请先到「个人中心」添加收货地址', 'err'); showView('profile'); return; }
    var opts = list.map(function (a) {
      return '<label style="display:block;margin:8px 0;"><input type="radio" name="addr-pick" value="' + a.id + '" ' + (a.is_default ? 'checked' : '') + '> ' +
        API.esc(a.receiver_name) + ' ' + API.esc(a.phone) + ' ' + API.esc(a.province || '') + API.esc(a.city || '') + API.esc(a.district || '') + API.esc(a.detail || '') + '</label>';
    }).join('');
    var $m = $('<div class="modal-overlay"></div>').appendTo('body');
    $m.append('<div class="card" style="width:420px;"><h3>选择收货地址</h3>' + opts +
      '<div class="mt16"><button class="btn sm" onclick="$(\'.modal-overlay\').last().remove()">取消</button> ' +
      '<button class="btn sm primary" onclick="var v=$(\'input[name=addr-pick]:checked\').val();$(\'.modal-overlay\').last().remove();window._addrCb(parseInt(v))">确认下单</button></div></div>');
    window._addrCb = cb;
  });
}
function buyNow() {
  if (!state.detail) return;
  chooseAddress(function (addrId) {
    API.post('/order/create', { goods_id: state.detail.id, address_id: addrId }).then(function (res) {
      if (res.code === 0) { toast('下单成功：' + res.data.order_no, 'ok'); showView('orders'); }
      else toast(res.msg || '下单失败', 'err');
    });
  });
}
function contactSeller() {
  if (!state.detail || !state.detail.seller) return;
  var s = state.detail.seller;
  openChat(s.id, s.nickname || '卖家', s.avatar);
}
function openChat(to, name, avatar) {
  state.chatTo = to; state.chatToName = name;
  $('#chat-title').text(name);
  $('#chat-avatar').attr('src', avatar || '/static/img/avatar.svg');
  showView('chat');
  loadChatHistory();
}
function loadContacts() {
  API.get('/chat/contacts').then(function (res) {
    if (res.code !== 0) return;
    var list = res.data || [];
    var html = '';
    list.forEach(function (c) {
      html += '<div class="contact-item" onclick="openChat(' + c.user_id + ',\'' + String(c.nickname).replace(/'/g, "\\'") + '\',\'' + API.esc(c.avatar || '') + '\')">' +
        '<img src="' + API.esc(c.avatar || '/static/img/avatar.svg') + '" alt="">' +
        '<div class="grow"><div class="name">' + API.esc(c.nickname) + '</div>' +
        '<div class="last">' + (c.from_me ? '我：' : '') + API.esc(c.last_msg || '') + '</div></div>' +
        (c.unread_count > 0 ? '<span class="badge">' + c.unread_count + '</span>' : '') +
        '<div class="time">' + String(c.last_time || '').slice(5, 16) + '</div></div>';
    });
    $('#contact-list').html(html || '<p class="muted">暂无聊天记录，去商品详情「联系卖家」开始聊天</p>');
  });
}
function loadChatHistory() {
  if (!state.chatTo) return;
  API.get('/chat/history', { other_user_id: state.chatTo }).then(function (res) {
    if (res.code !== 0) return;
    var me = (API.user() || {}).user_id;
    var html = '';
    (res.data.list || []).forEach(function (m) {
      var mine = m.from_uid === me;
      html += '<div class="msg ' + (mine ? 'me' : 'other') + '"><div class="bubble">' + API.esc(m.content) + '</div>' +
        (m.risk_flag ? '<div class="risk-note">⚠ 已标记风险：' + API.esc(m.risk_tags) + '</div>' : '') + '</div>';
    });
    $('#chat-msgs').html(html).scrollTop(99999);
    loadUnread();
  });
}
function sendMsg() {
  var txt = $('#chat-input').val().trim();
  if (!txt || !state.chatTo) return;
  API.post('/chat/send', { to_user_id: state.chatTo, msg_type: 0, content: txt }).then(function (res) {
    if (res.code === 0) {
      if (res.data.risk_flag) { toast('⚠ 消息可能涉及线下交易风险：' + res.data.risk_tags, 'err'); }
      $('#chat-input').val('');
      loadChatHistory();
    } else toast(res.msg, 'err');
  });
}
function aiAsk() { aiAssist('ask'); }
function aiReply() { aiAssist('reply'); }
function aiAssist(scene) {
  if (!state.chatTo) return;
  API.post('/chat/ai_assist', { scene: scene, user_input: $('#chat-input').val() }).then(function (res) {
    if (res.code === 0) { $('#chat-input').val(res.data.content); toast('AI 话术已填入输入框，确认后再发送', 'info'); }
    else toast(res.msg, 'err');
  });
}

/* ---------- 发布 ---------- */
function fillCatOptions(selected) {
  API.get('/category/list').then(function (res) {
    if (res.code !== 0) return;
    var cats = res.data || [];
    var html = '<option value="">请选择类目</option>';
    cats.forEach(function (c) {
      if (c.parent_id === 0) html += '<option value="' + c.id + '">' + API.esc(c.name) + '</option>';
    });
    $('#pub-cat').html(html);
    if (selected != null) $('#pub-cat').val(selected);
  });
}
function fillKindOptions(cid, selected) {
  cid = parseInt(cid, 10) || 0;
  if (!cid) { $('#pub-kind').html('<option value="">请先选类目</option>'); return; }
  API.get('/category/list').then(function (res) {
    if (res.code !== 0) return;
    var cats = res.data || [];
    var html = '<option value="">请选择种类</option>';
    cats.forEach(function (s) {
      if (parseInt(s.parent_id, 10) === cid) html += '<option value="' + s.id + '">' + API.esc(s.name) + '</option>';
    });
    $('#pub-kind').html(html);
    if (selected != null) $('#pub-kind').val(selected);
  });
}

var BRAND_CUSTOM = '__custom__';
function onCatChange() {
  fillKindOptions($('#pub-cat').val(), '');
  $('#pub-brand').html('<option value="">请先选种类</option>');
  $('#pub-model').html('<option value="">请先选品牌</option>');
  $('#pub-brand-custom,#pub-model-custom').addClass('hidden').val('');
}
function onKindChange() {
  fillBrandOptions($('#pub-kind').val(), '', '');
  $('#pub-model').html('<option value="">请先选品牌</option>');
  $('#pub-model-custom').addClass('hidden').val('');
}
function fillBrandOptions(cid, selectedBrand, selectedModel) {
  if (!cid) { $('#pub-brand').html('<option value="">请先选类目</option>'); return; }
  API.get('/category/brands', { category_id: cid }).then(function (res) {
    if (res.code !== 0) return;
    var brands = res.data || [];
    var html = '<option value="">选择品牌</option>';
    brands.forEach(function (b) { html += '<option value="' + API.esc(b) + '">' + API.esc(b) + '</option>'; });
    html += '<option value="' + BRAND_CUSTOM + '">其他（手动输入）</option>';
    $('#pub-brand').html(html);
    if (selectedBrand && brands.indexOf(selectedBrand) >= 0) {
      $('#pub-brand').val(selectedBrand); $('#pub-brand-custom').addClass('hidden').val('');
    } else if (selectedBrand) {
      $('#pub-brand').val(BRAND_CUSTOM); $('#pub-brand-custom').val(selectedBrand).removeClass('hidden');
    } else {
      $('#pub-brand-custom').addClass('hidden').val('');
    }
    fillModelOptions(cid, effectiveBrand(), selectedModel);
  });
}
function onBrandChange() {
  fillModelOptions($('#pub-kind').val(), effectiveBrand(), '');
  if ($('#pub-brand').val() === BRAND_CUSTOM) $('#pub-brand-custom').removeClass('hidden');
  else $('#pub-brand-custom').addClass('hidden');
}
function fillModelOptions(cid, brand, selected) {
  if (!cid || !brand || brand === BRAND_CUSTOM) {
    $('#pub-model').html('<option value="">选择型号</option>');
    if (selected) { $('#pub-model').val(BRAND_CUSTOM); $('#pub-model-custom').val(selected).removeClass('hidden'); }
    else $('#pub-model-custom').addClass('hidden').val('');
    return;
  }
  API.get('/category/models', { category_id: cid, brand: brand }).then(function (res) {
    if (res.code !== 0) return;
    var models = res.data || [];
    var html = '<option value="">选择型号</option>';
    models.forEach(function (m) { html += '<option value="' + API.esc(m) + '">' + API.esc(m) + '</option>'; });
    html += '<option value="' + BRAND_CUSTOM + '">其他（手动输入）</option>';
    $('#pub-model').html(html);
    if (selected && models.indexOf(selected) >= 0) {
      $('#pub-model').val(selected); $('#pub-model-custom').addClass('hidden').val('');
    } else if (selected) {
      $('#pub-model').val(BRAND_CUSTOM); $('#pub-model-custom').val(selected).removeClass('hidden');
    } else {
      $('#pub-model-custom').addClass('hidden').val('');
    }
  });
}
function onModelChange() {
  if ($('#pub-model').val() === BRAND_CUSTOM) $('#pub-model-custom').removeClass('hidden');
  else $('#pub-model-custom').addClass('hidden');
}
function effectiveBrand() {
  return $('#pub-brand').val() === BRAND_CUSTOM ? $('#pub-brand-custom').val().trim() : $('#pub-brand').val();
}
function effectiveModel() {
  return $('#pub-model').val() === BRAND_CUSTOM ? $('#pub-model-custom').val().trim() : $('#pub-model').val();
}

function buildForm() {
  var cat = $('#pub-cat').val(), kind = $('#pub-kind').val();
  var price = $('#pub-price').val(), desc = $('#pub-desc').val().trim();
  if (!cat) { toast('请选择类目', 'err'); return null; }
  if (!kind) { toast('请选择种类', 'err'); return null; }
  if (!price || parseFloat(price) <= 0) { toast('请输入有效价格', 'err'); return null; }
  if (!desc) { toast('请填写商品描述', 'err'); return null; }
  var fd = new FormData();
  fd.append('category_id', kind); fd.append('title', $('#pub-title').val());
  fd.append('price', price); fd.append('condition_desc', $('#pub-cond').val());
  fd.append('trade_type', $('#pub-trade').val()); fd.append('description', desc);
  fd.append('brand', effectiveBrand()); fd.append('model', effectiveModel());
  fd.append('free_shipping', $('#pub-ship').val()); fd.append('condition_level', $('#pub-condlevel').val());
  var imgs = $('#pub-images')[0].files, pdfs = $('#pub-pdfs')[0].files;
  for (var i = 0; i < imgs.length; i++) fd.append('images', imgs[i]);
  for (var j = 0; j < pdfs.length; j++) fd.append('pdf_files', pdfs[j]);
  return fd;
}
function newDraft() {
  state.editGoodsId = null;
  $('#pub-heading').text('发布闲置商品');
  $('#pub-cat').val(''); $('#pub-kind').html('<option value="">请先选类目</option>'); $('#pub-title').val(''); $('#pub-price').val('');
  $('#pub-cond').val(''); $('#pub-trade').val('0'); $('#pub-desc').val('');
  $('#pub-brand').html('<option value="">请先选种类</option>');
  $('#pub-model').html('<option value="">请先选品牌</option>');
  $('#pub-brand-custom,#pub-model-custom').val('').addClass('hidden');
  $('#pub-condlevel').val('0'); $('#pub-ship').val('0');
  $('#pub-images').val(''); $('#pub-pdfs').val('');
  $('#pub-ai').addClass('hidden');
  fillCatOptions();
  showView('publish');
}
function saveDraft() {
  if (!needLogin()) return;
  var fd = buildForm(); if (!fd) return;
  if (state.editGoodsId) {
    API.request('PUT', '/goods/draft/' + state.editGoodsId, fd, { form: true }).then(function (res) {
      if (res.code === 0) { toast('草稿已保存', 'ok'); }
      else { toast(res.msg, 'err'); }
    });
  } else {
    API.post('/goods/draft', fd, { form: true }).then(function (res) {
      if (res.code === 0) {
        state.editGoodsId = res.data.goods_id;
        $('#pub-heading').text('编辑草稿 #' + res.data.goods_id + '（可继续编辑，提交后才进入审核）');
        toast('草稿已保存', 'ok');
      } else { toast(res.msg, 'err'); }
    });
  }
}
function submitGoods() {
  var fd = buildForm(); if (!fd) return;
  var go = function (gid) {
    fd.append('goods_id', gid);
    API.post('/goods/submit', fd, { form: true }).then(function (res) {
      if (res.code === 0) {
        toast('已提交发布，等待审核', 'ok');
        state.editGoodsId = null; $('#pub-heading').text('发布闲置商品');
        $('#pub-title,#pub-desc,#pub-cond,#pub-price').val('');
        $('#pub-cat').val(''); $('#pub-kind').html('<option value="">请先选类目</option>'); $('#pub-trade').val('0'); $('#pub-condlevel').val('0'); $('#pub-ship').val('0');
        $('#pub-brand').html('<option value="">请先选种类</option>');
        $('#pub-model').html('<option value="">请先选品牌</option>');
        $('#pub-brand-custom,#pub-model-custom').val('').addClass('hidden');
        showView('home'); loadGoods(1);
      } else toast(res.msg, 'err');
    });
  };
  if (state.editGoodsId) { go(state.editGoodsId); }
  else {
    API.post('/goods/draft', fd, { form: true }).then(function (res) {
      if (res.code === 0) go(res.data.goods_id); else toast(res.msg, 'err');
    });
  }
}
function aiGenContent() {
  var desc = $('#pub-desc').val().trim();
  if (!desc) { toast('请先填写商品描述', 'err'); return; }
  var buf = '';
  var $out = $('#pub-ai').removeClass('hidden').text('AI 正在生成…');
  API.sse({ ai_mode: 'gen_content', user_input: desc }, {
    onDelta: function (d) { buf += d.content || ''; },
    onDone: function () {
      try {
        var r = JSON.parse(buf);
        if (r.title) $('#pub-title').val(r.title);
        if (r.description) $('#pub-desc').val(r.description);
        $out.text('已生成文案，可继续编辑后提交。');
      } catch (e) { $out.text('AI 输出解析失败，请重试'); }
    },
    onError: function (d) { $out.text('生成失败：' + (d.msg || '') + (d.code === 50005 ? '（AI 配额已耗尽）' : '')); }
  });
}
function editGoods(goodsId) {
  API.get('/goods/detail/' + goodsId).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var g = res.data;
    state.editGoodsId = g.id;
    showView('publish');
    $('#pub-heading').text('编辑草稿 #' + g.id + '（保存后仍为草稿，提交后才进入审核）');
    $('#pub-title').val(g.title || '');
    $('#pub-price').val(g.price);
    $('#pub-cond').val(g.condition_desc || '');
    $('#pub-trade').val(g.trade_type != null ? g.trade_type : 0);
    $('#pub-desc').val(g.description || '');
    $('#pub-brand-custom,#pub-model-custom').val('').addClass('hidden');
    $('#pub-condlevel').val(g.condition_level != null ? g.condition_level : 0);
    $('#pub-ship').val(g.free_shipping != null ? g.free_shipping : 0);
    $('#pub-images').val(''); $('#pub-pdfs').val('');
    $('#pub-ai').addClass('hidden');
    fillCatOptions(g.category_parent_id || 0);
    fillKindOptions(g.category_parent_id || 0, g.category_id);
    fillBrandOptions(g.category_id, g.brand || '', g.model || '');
  });
}

/* ---------- 订单 ---------- */
function loadOrders(page) {
  API.get('/order/list', { page: page || 1, page_size: 10 }).then(function (res) {
    if (res.code !== 0) return;
    var me = (API.user() || {}).user_id;
    state.orderMap = {};
    var html = '';
    (res.data.list || []).forEach(function (o) {
      state.orderMap[o.id] = o;
      var isBuyer = o.buyer_id === me, isSeller = o.seller_id === me;
      var btns = '';
      btns += '<button class="btn sm" onclick="showOrderDetail(' + o.id + ')">详情</button>';
      btns += '<button class="btn sm danger" onclick="complaintOrder(' + o.id + ')">投诉</button>';
      if (isBuyer && o.status === 0) btns += '<button class="btn sm ok" onclick="openPay(' + o.id + ')">付款</button> <button class="btn sm" onclick="orderAct(' + o.id + ',5)">取消订单</button>';
      if (isBuyer && o.status === 1) btns += '<button class="btn sm" onclick="orderAct(' + o.id + ',5)">取消订单</button>';
      if (isSeller && o.status === 1) btns += '<button class="btn sm primary" onclick="orderAct(' + o.id + ',2)">发货</button> <button class="btn sm danger" onclick="orderAct(' + o.id + ',4)">退款</button>';
      if (isBuyer && o.status === 2) btns += '<button class="btn sm ok" onclick="orderAct(' + o.id + ',3)">确认收货</button> <button class="btn sm danger" onclick="orderAct(' + o.id + ',4)">申请退款</button>';
      if (isSeller && o.status === 2) btns += '<button class="btn sm danger" onclick="orderAct(' + o.id + ',4)">退款</button>';
      if (o.status === 4) btns += '<span class="tag warn">' + (o.after_sale_type === 'warranty' ? '保修中' : '退款中') + '</span> <button class="btn sm ok" onclick="orderAct(' + o.id + ',5)">完成售后</button> <button class="btn sm" onclick="orderAct(' + o.id + ',2)">撤销售后</button>';
      html += '<tr><td>' + API.esc(o.order_no) + '</td><td>#' + o.goods_id + '</td><td>¥' + o.pay_price + '</td>' +
        '<td>' + (O_STATUS[o.status] || o.status) + (o.status === 4 && o.refund_reason ? '<div class="muted" style="font-size:11px;">' + API.esc(o.refund_reason) + '</div>' : '') + '</td>' +
        '<td>' + (isBuyer ? '买家' : '卖家') + '</td><td>' + btns + '</td></tr>';
    });
    $('#order-body').html(html || '<tr><td colspan="6" class="muted">暂无订单</td></tr>');
  });
}
function orderAct(id, status) {
  if (status === 4) { openAfterSale(id); return; }
  if (status === 5) {
    if (!confirm('确认关闭该订单吗？关闭后商品将重新上架。')) return;
  }
  API.put('/order/status/' + id, { status: status }).then(function (res) {
    if (res.code === 0) { toast('操作成功', 'ok'); loadOrders(); loadMyGoods(); } else toast(res.msg, 'err');
  });
}
function openAfterSale(orderId) {
  var $m = $('<div class="modal-overlay"></div>').appendTo('body');
  $m.append('<div class="card" style="width:420px;"><h3>申请售后</h3>' +
    '<div class="form"><label>售后类型</label>' +
    '<select id="as-type"><option value="refund">退款</option><option value="warranty">保修</option></select>' +
    '<label>原因说明</label><textarea id="as-reason" placeholder="请描述售后原因"></textarea></div>' +
    '<div class="mt16"><button class="btn sm" onclick="$(\'.modal-overlay\').last().remove()">取消</button> ' +
    '<button class="btn sm danger" onclick="submitAfterSale(' + orderId + ')">提交申请</button></div></div>');
}
function submitAfterSale(orderId) {
  var type = $('#as-type').val();
  var reason = $('#as-reason').val().trim();
  if (!reason) { toast('请填写售后原因', 'err'); return; }
  API.post('/order/refund/apply', { order_id: orderId, refund_reason: reason, after_sale_type: type }).then(function (res) {
    if (res.code === 0) { toast('售后申请已提交', 'ok'); $('.modal-overlay').last().remove(); loadOrders(); }
    else toast(res.msg, 'err');
  });
}
function showOrderDetail(id) {
  API.get('/order/detail/' + id).then(function (res) {
    if (res.code !== 0) { toast(res.msg, 'err'); return; }
    var o = res.data;
    var me = (API.user() || {}).user_id;
    var addr = o.address || {}, g = o.goods || {};
    var isBuyer = o.buyer_id === me;
    var html = '<h3>订单详情</h3>' +
      '<p class="muted" style="font-size:12px;margin:4px 0 10px;">订单号：' + API.esc(o.order_no) + '</p>' +
      '<div class="order-detail-grid">' +
      '<span>商品</span><span>' + API.esc(g.title || o.goods_title || '') + '</span>' +
      '<span>金额</span><span>¥' + o.pay_price + '</span>' +
      '<span>状态</span><span>' + (O_STATUS[o.status] || o.status) + '</span>' +
      '<span>买家</span><span>' + API.esc((o.buyer || {}).nickname || '') + '</span>' +
      '<span>卖家</span><span>' + API.esc((o.seller || {}).shop_name || (o.seller || {}).nickname || '') + '</span>' +
      '<span>收货地址</span><span>' + API.esc(addr.receiver_name || '') + ' ' + API.esc(addr.phone || '') + ' ' +
        API.esc(addr.province || '') + API.esc(addr.city || '') + API.esc(addr.district || '') + API.esc(addr.detail || '') + '</span>' +
      (o.refund_reason ? '<span>售后类型</span><span>' + (o.after_sale_type === 'warranty' ? '保修' : '退款') + '</span><span>原因</span><span>' + API.esc(o.refund_reason) + '</span>' : '') +
      '</div>';
    var btns = '<button class="btn sm" onclick="$(\'.modal-overlay\').last().remove()">关闭</button>';
    if (isBuyer && (o.status === 2 || o.status === 3)) btns += '<button class="btn sm danger" onclick="$(\'.modal-overlay\').last().remove();orderAct(' + o.id + ',4)">申请售后</button>';
    if (o.status === 4) btns += '<button class="btn sm ok" onclick="$(\'.modal-overlay\').last().remove();orderAct(' + o.id + ',5)">完成售后</button> <button class="btn sm" onclick="$(\'.modal-overlay\').last().remove();orderAct(' + o.id + ',2)">撤销售后</button>';
    btns += '<button class="btn sm danger" onclick="complaintOrder(' + o.id + ')">投诉</button>';
    var $m = $('<div class="modal-overlay"></div>').appendTo('body');
    $m.append('<div class="card" style="width:520px;">' + html +
      '<div class="mt16" style="display:flex;gap:10px;flex-wrap:wrap;">' + btns + '</div></div>');
  });
}
function complaintOrder(orderId) {
  var reason = prompt('请输入投诉原因：', '对方存在违规或纠纷行为');
  if (reason === null || !reason.trim()) return;
  var fd = new FormData();
  fd.append('order_id', orderId);
  fd.append('description', reason.trim());
  API.post('/workorder/submit', fd, { form: true }).then(function (res) {
    if (res.code === 0) { toast('投诉已提交，客服将处理', 'ok'); }
    else toast(res.msg, 'err');
  });
}
function loadMerchant() {
  API.get('/merchant/status').then(function (res) {
    if (res.code !== 0) return;
    var s = res.data || {};
    var labels = ['未入驻', '审核中', '已认证'];
    $('#m-status').text(labels[s.merchant_status] || '未入驻');
    $('#m-shopname').text(s.shop_name || '-');
    var st = s.apply_status_label || '';
    if (st) {
      $('#m-apply-status').text('申请进度：' + st).show().css('color', s.ai_verdict === 'reject' ? '#dc2626' : '#b45309');
    } else {
      $('#m-apply-status').hide();
    }
    $('#merchant-form').toggleClass('hidden', s.merchant_status === 2);
    $('#appeal-form').toggleClass('hidden', s.apply_status !== 2);
    if (s.merchant_status === 1) { $('#m-shop').val(s.shop_name).prop('disabled', true); }
    else { $('#m-shop').prop('disabled', false); }
  });
}
function applyMerchant() {
  var name = $('#m-shop').val().trim();
  if (!name) { toast('请填写店铺名称', 'err'); return; }
  var files = $('#m-materials')[0].files;
  if (!files.length) { toast('请上传入驻佐证材料', 'err'); return; }
  var fd = new FormData();
  fd.append('shop_name', name);
  for (var i = 0; i < files.length; i++) fd.append('materials', files[i]);
  API.post('/merchant/apply', fd, { form: true }).then(function (res) {
    if (res.code === 0) { toast('已提交，AI 初审后将转管理员确认或人工复核', 'ok'); loadMerchant(); }
    else toast(res.msg, 'err');
  });
}
function appealMerchant() {
  var reason = $('#m-appeal-reason').val().trim();
  if (!reason) { toast('请填写申诉理由', 'err'); return; }
  API.post('/merchant/appeal', { reason: reason }).then(function (res) {
    if (res.code === 0) { toast('申诉已提交，等待管理员核对', 'ok'); loadMerchant(); }
    else toast(res.msg, 'err');
  });
}

/* ---------- 个人中心 ---------- */
function showPf(name) {
  $('.pf-menu .pf-item').removeClass('active');
  $('.pf-menu .pf-item[data-pf=' + name + ']').addClass('active');
  $('.pf-panel').addClass('hidden');
  $('#pf-' + name).removeClass('hidden');
  if (name === 'account') renderAccounts();
  if (name === 'ai') loadAiConfig();
  if (name === 'merchant') loadMerchant();
}
function loadProfile() {
  API.get('/user/info').then(function (res) {
    if (res.code !== 0) return;
    var u = res.data;
    $('#pf-nickname').val(u.nickname || '');
    $('#pf-acct-nickname').val(u.nickname || '');
    $('#pf-gender').val(u.gender != null ? u.gender : 0);
    $('#pf-birthday').val(u.birthday || '');
    $('#pf-email').val(u.email || '');
    $('#pf-phone').val(u.phone || '');
    $('#pf-user-brief').html(
      '<img src="' + API.esc(u.avatar || '/static/img/avatar.svg') + '">' +
      '<div><div class="name">' + API.esc(u.nickname || u.username) + '</div>' +
      '<div class="muted" style="font-size:12px;">@' + API.esc(u.username) + '</div></div>');
  });
}
function _refreshLocalNick(nick) {
  var u = API.user();
  if (u) { u.nickname = nick; localStorage.setItem('esh_user', JSON.stringify(u)); renderUserArea(); }
}
function saveProfile() {
  var email = $('#pf-email').val().trim();
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { toast('邮箱格式不正确', 'err'); return; }
  var payload = {
    nickname: $('#pf-nickname').val().trim(),
    gender: parseInt($('#pf-gender').val(), 10) || 0,
    birthday: $('#pf-birthday').val(),
    email: email,
    phone: $('#pf-phone').val().trim()
  };
  API.put('/user/info', payload).then(function (res) {
    if (res.code === 0) { toast('已保存', 'ok'); _refreshLocalNick(payload.nickname); loadProfile(); }
    else toast(res.msg, 'err');
  });
}
function saveProfileAcct() {
  var nick = $('#pf-acct-nickname').val().trim();
  API.put('/user/info', { nickname: nick }).then(function (res) {
    if (res.code === 0) { toast('昵称已保存', 'ok'); _refreshLocalNick(nick); loadProfile(); }
    else toast(res.msg, 'err');
  });
}
function changePassword() {
  var old = $('#pf-old-pwd').val(), n1 = $('#pf-new-pwd').val(), n2 = $('#pf-new-pwd2').val();
  if (!old || !n1 || !n2) { toast('请填写完整', 'err'); return; }
  if (n1.length < 6) { toast('新密码至少 6 位', 'err'); return; }
  if (n1 !== n2) { toast('两次输入的新密码不一致', 'err'); return; }
  API.post('/user/password', { old_password: old, new_password: n1 }).then(function (res) {
    if (res.code === 0) { toast('密码已修改', 'ok'); $('#pf-old-pwd,#pf-new-pwd,#pf-new-pwd2').val(''); }
    else toast(res.msg, 'err');
  });
}
function syncCurrentAccount(cb) {
  if (!API.token()) { cb && cb(); return; }
  API.get('/user/info').then(function (res) {
    if (res.code === 0) {
      API.saveAccountWithToken(res.data.username, API.token(), res.data);
    }
    cb && cb();
  });
}
function renderAccounts() {
  syncCurrentAccount(function () {
    var accounts = API.getAccounts();
    var cur = (API.user() || {}).username;
    var html = '';
    accounts.forEach(function (a) {
      var isCur = a.username === cur;
      html += '<div class="acct-item"><span>' + API.esc(a.username) +
        (isCur ? ' <span class="tag blue">当前</span>' : '') + '</span>' +
        (isCur ? '' : '<button class="btn sm primary" onclick="switchAccount(\'' + String(a.username).replace(/'/g, "\\'") + '\')">切换</button>') +
        '</div>';
    });
    $('#pf-accounts').html(html || '<p class="muted">暂无已保存账号，登录多个账号后可在此快速切换</p>');
  });
}
function switchAccount(username) {
  if (!confirm('切换到账号「' + username + '」？')) return;
  API.switchAccount(username);
  toast('已切换，正在刷新…', 'ok');
  setTimeout(function () { location.reload(); }, 400);
}
function loadQuota() {
  API.get('/user/quota').then(function (res) {
    if (res.code === 0) { $('#quota-gen').text(res.data.gen_content_count); $('#quota-est').text(res.data.estimate_count); }
  });
}
function loadAiConfig() {
  API.get('/user/ai_config').then(function (res) {
    if (res.code !== 0) return;
    var c = res.data || {};
    $('#ai-provider').val(c.provider || 'dashscope');
    $('#ai-model').val(c.model || '');
    $('#ai-apikey').val('');
    $('#ai-baseurl').val(c.base_url || '');
    $('#ai-apikey').attr('placeholder', c.api_key_set ? '已设置 Key（留空不修改）' : 'sk-...（Ollama 可留空）');
    $('#ai-config-status').text(c.configured
      ? ('已配置 · 服务商 ' + (c.provider || '-') + ' · 模型 ' + (c.model || '-') + (c.api_key_set ? ' · 已设 Key' : ''))
      : '未配置，将使用系统默认');
  });
}
function saveAiConfig() {
  var body = {
    provider: $('#ai-provider').val(),
    model: $('#ai-model').val().trim(),
    api_key: $('#ai-apikey').val().trim(),
    base_url: $('#ai-baseurl').val().trim()
  };
  if (!body.model) { toast('请填写模型名称', 'err'); return; }
  API.put('/user/ai_config', body).then(function (res) {
    if (res.code === 0) { toast('AI 配置已保存', 'ok'); loadAiConfig(); }
    else toast(res.msg, 'err');
  });
}
function clearAiConfig() {
  if (!confirm('确认清除本账号的 AI 配置？')) return;
  API.del('/user/ai_config').then(function (res) {
    if (res.code === 0) { toast('已清除', 'ok'); loadAiConfig(); }
    else toast(res.msg, 'err');
  });
}
var REGIONS = [];
function loadRegions() {
  $.getJSON('/static/data/regions.json').then(function (data) {
    REGIONS = data || [];
    renderProvinceSelect();
  });
}
function renderProvinceSelect(selected) {
  var html = '<option value="">请选择省份</option>';
  REGIONS.forEach(function (p) {
    html += '<option value="' + API.esc(p.name) + '">' + API.esc(p.name) + '</option>';
  });
  $('#addr-prov').html(html);
  if (selected) $('#addr-prov').val(selected);
  renderCitySelect();
}
function renderCitySelect(selected) {
  var prov = $('#addr-prov').val();
  var p = REGIONS.find(function (x) { return x.name === prov; });
  var cities = (p && p.children) || [];
  var html = '<option value="">请选择市/县</option>';
  cities.forEach(function (c) { html += '<option value="' + API.esc(c.name) + '">' + API.esc(c.name) + '</option>'; });
  $('#addr-city').html(html);
  if (selected) $('#addr-city').val(selected);
  renderDistrictSelect();
}
function renderDistrictSelect(selected) {
  var prov = $('#addr-prov').val();
  var city = $('#addr-city').val();
  var p = REGIONS.find(function (x) { return x.name === prov; });
  var c = p && (p.children || []).find(function (x) { return x.name === city; });
  var dists = (c && c.children) || [];
  var html = '<option value="">请选择区/镇</option>';
  dists.forEach(function (d) { html += '<option value="' + API.esc(d.name) + '">' + API.esc(d.name) + '</option>'; });
  $('#addr-district').html(html);
  if (selected) $('#addr-district').val(selected);
}
function loadAddresses() {
  API.get('/user/address').then(function (res) {
    if (res.code !== 0) return;
    var html = '';
    (res.data || []).forEach(function (a) {
      html += '<div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--border);padding:8px 0;">' +
        '<span>' + API.esc(a.receiver_name) + ' ' + API.esc(a.phone) + ' ' + API.esc(a.province || '') + API.esc(a.city || '') + API.esc(a.district || '') + API.esc(a.detail || '') + (a.is_default ? ' <span class="tag blue">默认</span>' : '') + '</span>' +
        '<button class="btn sm" onclick="delAddress(' + a.id + ')">删除</button></div>';
    });
    $('#addr-list').html(html || '<p class="muted">暂无地址</p>');
  });
}
function addAddress() {
  var name = $('#addr-name').val().trim(), phone = $('#addr-phone').val().trim();
  var prov = $('#addr-prov').val(), city = $('#addr-city').val(), dist = $('#addr-district').val();
  var detail = $('#addr-detail').val().trim();
  if (!name || !phone) { toast('请填写收货人和电话', 'err'); return; }
  if (!prov || !city || !dist) { toast('请选择省/市/区', 'err'); return; }
  API.post('/user/address', {
    receiver_name: name, phone: phone,
    province: prov, city: city, district: dist, detail: detail
  }).then(function (res) {
    if (res.code === 0) { toast('已添加', 'ok'); $('#addr-name,#addr-phone,#addr-detail').val(''); $('#addr-prov').val(''); renderCitySelect(); loadAddresses(); }
    else toast(res.msg, 'err');
  });
}
function delAddress(id) { API.del('/user/address/' + id).then(function (r) { loadAddresses(); }); }

function loadMyGoods() {
  API.get('/goods/mine', { page_size: 50 }).then(function (res) {
    if (res.code !== 0) return;
    var html = '';
    (res.data.list || []).forEach(function (g) {
      var act = '';
      if (g.status === 0) act = '<button class="btn sm" onclick="editGoods(' + g.id + ')">编辑</button>';
      if (g.status === 3) act = '<button class="btn sm" onclick="offShelf(' + g.id + ')">下架</button>';
      if (g.ai_risk_tag) act += ' <span class="tag risk">' + API.esc(g.ai_risk_tag) + '</span>';
      html += '<tr><td><a href="javascript:void(0)" onclick="showDetail(' + g.id + ')">' + API.esc(g.title || '未命名') + '</a></td>' +
        '<td>¥' + g.price + '</td><td>' + (G_STATUS[g.status] || g.status) + '</td><td>' + act + '</td></tr>';
    });
    $('#my-goods-body').html(html || '<tr><td colspan="4" class="muted">暂无商品</td></tr>');
  });
}
function offShelf(id) {
  API.put('/goods/off_shelf/' + id).then(function (res) {
    if (res.code === 0) { toast('已下架', 'ok'); loadMyGoods(); } else toast(res.msg, 'err');
  });
}
function loadFavorites() {
  API.get('/favorite/list').then(function (res) {
    if (res.code !== 0) return;
    var html = '';
    (res.data.list || []).forEach(function (g) {
      var ship = (g.free_shipping == 1) ? '<span class="ship-tag ship-yes">包邮</span>' : '<span class="ship-tag ship-no">不包邮</span>';
      html += '<div class="goods-card" onclick="showDetail(' + g.id + ')">' +
        '<img src="' + API.esc(g.cover || '/static/img/avatar.svg') + '">' +
        '<div class="body"><div class="title">' + API.esc(g.title || '未命名') + '</div>' +
        '<div class="price-row"><span class="price">¥' + g.price + '</span>' + ship + '</div>' +
        '<div class="meta">' + API.esc(g.condition_desc || '') + '</div>' +
        '<div class="seller-row"><img src="' + API.esc(g.seller_avatar || '/static/img/avatar.svg') + '">' +
        '<span>' + API.esc(maskName(g.seller_nickname)) + '</span>' +
        '<button class="btn sm" style="margin-left:auto;" onclick="event.stopPropagation();unfav(' + g.id + ')">取消收藏</button></div>' +
        '</div></div>';
    });
    $('#fav-grid').html(html || '<p class="muted">暂无收藏</p>');
  });
}
function unfav(id) {
  API.post('/favorite/remove', { goods_id: id }).then(function (res) {
    if (res.code === 0) { toast('已取消收藏', 'ok'); loadFavorites(); } else toast(res.msg, 'err');
  });
}
function loadMyWorkorders() {
  API.get('/workorder/my').then(function (res) {
    if (res.code !== 0) return;
    var html = '';
    (res.data.list || []).forEach(function (w) {
      html += '<tr><td>' + w.id + '</td><td>' + API.esc(w.description).substring(0, 30) + '</td><td>' + (WO_STATUS[w.status] || w.status) + '</td><td>' + API.esc(w.close_result || '') + '</td></tr>';
    });
    $('#my-wo-body').html(html || '<tr><td colspan="4" class="muted">暂无工单</td></tr>');
  });
}
function submitWorkorder() {
  var desc = $('#wo-desc').val().trim();
  if (!desc) { toast('请填写纠纷描述', 'err'); return; }
  var fd = new FormData();
  fd.append('description', desc);
  if ($('#wo-order').val()) fd.append('order_id', $('#wo-order').val());
  var files = $('#wo-files')[0].files;
  for (var i = 0; i < files.length; i++) fd.append('attach_files', files[i]);
  API.post('/workorder/submit', fd, { form: true }).then(function (res) {
    if (res.code === 0) { toast('工单已提交', 'ok'); $('#wo-desc,#wo-order').val(''); loadMyWorkorders(); }
    else toast(res.msg, 'err');
  });
}
