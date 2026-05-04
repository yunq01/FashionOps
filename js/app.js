// ── Status configs ──────────────────────────────────────────────────────────
const DESIGN_STATUS = {
  draft:      { label:'草稿',     color:'bg-gray-100 text-gray-600' },
  in_pattern: { label:'进版单',   color:'bg-blue-100 text-blue-700' },
  reviewing:  { label:'审版中',   color:'bg-amber-100 text-amber-700' },
  approved:   { label:'审版通过', color:'bg-green-100 text-green-700' },
  production: { label:'生产中',   color:'bg-purple-100 text-purple-700' },
  done:       { label:'已完成',   color:'bg-slate-100 text-slate-600' },
};
const ORDER_STATUS = {
  pending:     { label:'待指派', color:'bg-gray-100 text-gray-600' },
  in_progress: { label:'进行中', color:'bg-blue-100 text-blue-700' },
  reviewing:   { label:'待审版', color:'bg-amber-100 text-amber-700' },
  confirmed:   { label:'已确认', color:'bg-green-100 text-green-700' },
  production:  { label:'已生产', color:'bg-purple-100 text-purple-700' },
};
const NODE_STATUS = {
  pending:     { label:'待开始', color:'bg-gray-100 text-gray-500',  dot:'bg-gray-400' },
  in_progress: { label:'进行中', color:'bg-blue-100 text-blue-700',  dot:'bg-blue-500' },
  done:        { label:'已完成', color:'bg-green-100 text-green-700',dot:'bg-green-500' },
  delayed:     { label:'已延误', color:'bg-red-100 text-red-700',    dot:'bg-red-500' },
};
const NODE_TYPES = { cutting:'剪版', pattern:'纸样', fitting:'打版', review:'审版', revision:'修版' };
const PRODUCTION_STATUS = {
  pending:       { label:'待安排', color:'bg-gray-100 text-gray-600' },
  in_production: { label:'生产中', color:'bg-blue-100 text-blue-700' },
  shipped:       { label:'已出货', color:'bg-indigo-100 text-indigo-700' },
  done:          { label:'已完成', color:'bg-green-100 text-green-700' },
};
const PRODUCTION_STAGES = ['备料','裁剪','缝制','后整','包装','出货'];
const CATEGORY_LIST = ['外套','上衣','裤装','裙装','连衣裙','内搭','配件'];
const SEASON_LIST   = ['2026SS','2026FW','2027SS','2027FW'];
const FILE_TYPES    = { pattern:'纸样', cad:'CAD', spec:'规格书', other:'其他' };
const ROLE_LABELS   = { designer:'设计师', pattern_maker:'版师', factory_manager:'跟单' };

// ── Helpers ─────────────────────────────────────────────────────────────────
function badge(cfg, status) {
  const c = cfg[status] || { label: status, color: 'bg-gray-100 text-gray-600' };
  return `<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${c.color}">${c.label}</span>`;
}
function avatar(user, sz = 'sm') {
  if (!user || !user.id) return '';
  const s = { xs:'w-6 h-6 text-xs', sm:'w-8 h-8 text-sm', md:'w-10 h-10 text-base' }[sz] || 'w-8 h-8 text-sm';
  const palette = ['bg-indigo-500','bg-purple-500','bg-pink-500','bg-blue-500','bg-teal-500','bg-amber-500'];
  const c = palette[user.id.charCodeAt(user.id.length - 1) % palette.length];
  return `<div class="${s} ${c} rounded-full flex items-center justify-center text-white font-semibold flex-shrink-0">${user.avatar || user.name[0]}</div>`;
}
function qs(param) { return new URLSearchParams(location.search).get(param); }
function goTo(page, params = {}) {
  const q = new URLSearchParams(params).toString();
  location.href = page + (q ? '?' + q : '');
}
function toast(msg, type = 'success') {
  const colors = { success:'bg-green-500', error:'bg-red-500', info:'bg-indigo-500', warn:'bg-amber-500' };
  const el = document.createElement('div');
  el.className = `fixed bottom-5 right-5 ${colors[type]||colors.info} text-white text-sm px-4 py-2.5 rounded-xl shadow-lg z-[9999] transition-all`;
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => { el.style.opacity='0'; setTimeout(()=>el.remove(),300); }, 2800);
}
function openModal(id)  { document.getElementById(id)?.classList.remove('hidden'); }
function closeModal(id) { document.getElementById(id)?.classList.add('hidden'); }
function nodeProgress(nodes) {
  if (!nodes.length) return 0;
  return Math.round(nodes.filter(n => n.status === 'done').length / nodes.length * 100);
}
function progressBar(pct, color = 'bg-indigo-500') {
  return `<div class="w-full bg-gray-100 rounded-full h-1.5"><div class="${color} h-1.5 rounded-full transition-all" style="width:${pct}%"></div></div>`;
}

// ── Sidebar ──────────────────────────────────────────────────────────────────
const NAV_ITEMS = [
  { href:'index.html',            label:'设计款管理', icon:'grid' },
  { href:'pattern-orders.html',   label:'版单进度',   icon:'clipboard-list' },
  { href:'my-tasks.html',         label:'我的任务',   icon:'check-circle' },
  { href:'review.html',           label:'设计审版',   icon:'eye' },
  { href:'production-ready.html', label:'可转生产',   icon:'package' },
  { href:'production.html',       label:'生产监控',   icon:'truck' },
];
const NAV_ICONS = {
  'grid': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"/>`,
  'clipboard-list': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01"/>`,
  'check-circle': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>`,
  'eye': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/>`,
  'package': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4"/>`,
  'truck': `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 17a2 2 0 11-4 0 2 2 0 014 0zM19 17a2 2 0 11-4 0 2 2 0 014 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16V6a1 1 0 00-1-1H4a1 1 0 00-1 1v10a1 1 0 001 1h1m8-1a1 1 0 01-1 1H9m4-1V8a1 1 0 011-1h2.586a1 1 0 01.707.293l3.414 3.414a1 1 0 01.293.707V16a1 1 0 01-1 1h-1m-6-1a1 1 0 001 1h1M5 17a2 2 0 104 0m-4 0a2 2 0 114 0m6 0a2 2 0 104 0m-4 0a2 2 0 114 0"/>`,
};

function renderSidebar(current) {
  const user = DB.getCurrentUser();
  const el = document.getElementById('sidebar');
  if (!el) return;
  el.innerHTML = `
    <div class="p-4 border-b border-gray-100">
      <div class="flex items-center gap-2.5">
        <div class="w-9 h-9 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center shadow-sm flex-shrink-0">
          <svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6zM16 13a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1h-2a1 1 0 01-1-1v-6z"/></svg>
        </div>
        <div><p class="text-sm font-bold text-gray-900 leading-tight">FashionOps</p><p class="text-xs text-gray-400">版单管理系统</p></div>
      </div>
    </div>
    <nav class="flex-1 p-3 space-y-0.5">
      ${NAV_ITEMS.map(n => {
        const active = current === n.href;
        return `<a href="${n.href}" class="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors ${active ? 'bg-indigo-50 text-indigo-700 font-semibold' : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'}">
          <svg class="w-4 h-4 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">${NAV_ICONS[n.icon]}</svg>
          ${n.label}
        </a>`;
      }).join('')}
    </nav>
    <div class="p-3 border-t border-gray-100">
      <div class="relative group">
        <button class="flex items-center gap-2 px-2 py-1.5 rounded-lg hover:bg-gray-50 w-full text-left">
          ${avatar(user, 'sm')}
          <div class="flex-1 min-w-0">
            <p class="text-sm font-medium text-gray-800 truncate">${user.name||''}</p>
            <p class="text-xs text-gray-400">${ROLE_LABELS[user.role]||''} · ${user.dept||''}</p>
          </div>
          <svg class="w-3.5 h-3.5 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
        </button>
        <div class="absolute bottom-full left-0 mb-1 w-52 bg-white border border-gray-200 rounded-xl shadow-lg hidden group-hover:block z-50 py-1">
          <p class="px-3 py-1.5 text-xs text-gray-400 font-medium">切换用户</p>
          ${DB.getUsers().map(u => `
            <button onclick="DB.setCurrentUser('${u.id}');location.reload()" class="flex items-center gap-2.5 px-3 py-2 hover:bg-gray-50 w-full text-left ${u.id===user.id?'bg-indigo-50':''}">
              ${avatar(u,'xs')}
              <div class="min-w-0">
                <p class="text-sm text-gray-800">${u.name}</p>
                <p class="text-xs text-gray-400">${ROLE_LABELS[u.role]||''}</p>
              </div>
              ${u.id===user.id?'<svg class="w-3.5 h-3.5 text-indigo-500 ml-auto" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>':''}
            </button>`).join('')}
        </div>
      </div>
    </div>`;
}

// ── Init ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initMockData();
  const page = location.pathname.split('/').pop() || 'index.html';
  renderSidebar(page);
  if (typeof pageInit === 'function') pageInit();
});
