const DB = {
  K: {
    USERS: 'fo_users', CURRENT_USER: 'fo_current_user', INITIALIZED: 'fo_initialized',
    DESIGNS: 'fo_designs', MATERIALS: 'fo_materials',
    PATTERN_ORDERS: 'fo_pattern_orders', PATTERN_NODES: 'fo_pattern_nodes',
    PROGRESS_REPORTS: 'fo_progress_reports', SIZE_CHARTS: 'fo_size_charts',
    PATTERN_FILES: 'fo_pattern_files', REVIEW_RECORDS: 'fo_review_records',
    PRODUCTION_ORDERS: 'fo_production_orders', PRODUCTION_PROGRESS: 'fo_production_progress',
  },
  _get(key) { try { return JSON.parse(localStorage.getItem(key) || '[]'); } catch { return []; } },
  _set(key, data) { localStorage.setItem(key, JSON.stringify(data)); },
  _id(prefix) { return `${prefix}${Date.now()}${Math.random().toString(36).substr(2, 4)}`; },
  _upsert(key, item, field = 'id') {
    const list = this._get(key);
    const idx = list.findIndex(x => x[field] === item[field]);
    if (idx >= 0) list[idx] = item; else list.push(item);
    this._set(key, list);
    return item;
  },

  // Users
  getUsers() { return this._get(this.K.USERS); },
  getUserById(id) { return this.getUsers().find(u => u.id === id) || {}; },
  getCurrentUser() { return this.getUserById(localStorage.getItem(this.K.CURRENT_USER) || 'U001'); },
  setCurrentUser(id) { localStorage.setItem(this.K.CURRENT_USER, id); },

  // Designs
  getDesigns() { return this._get(this.K.DESIGNS); },
  getDesignById(id) { return this.getDesigns().find(d => d.id === id); },
  saveDesign(d) {
    if (!d.id) { d.id = this._id('DS'); d.createDate = today(); }
    return this._upsert(this.K.DESIGNS, d);
  },
  updateDesignStatus(id, status) {
    const d = this.getDesignById(id);
    if (d) this.saveDesign({ ...d, status });
  },

  // Materials
  getMaterials() { return this._get(this.K.MATERIALS); },
  getMaterialsByDesign(designId) { return this.getMaterials().filter(m => m.designId === designId); },
  saveMaterial(m) { if (!m.id) m.id = this._id('MT'); return this._upsert(this.K.MATERIALS, m); },
  deleteMaterial(id) { this._set(this.K.MATERIALS, this.getMaterials().filter(m => m.id !== id)); },

  // Pattern Orders
  getPatternOrders() { return this._get(this.K.PATTERN_ORDERS); },
  getPatternOrderById(id) { return this.getPatternOrders().find(o => o.id === id); },
  getPatternOrdersByDesign(designId) { return this.getPatternOrders().filter(o => o.designId === designId); },
  savePatternOrder(o) {
    if (!o.id) { o.id = this._id('PO'); o.createDate = today(); }
    return this._upsert(this.K.PATTERN_ORDERS, o);
  },

  // Pattern Nodes
  getPatternNodes() { return this._get(this.K.PATTERN_NODES); },
  getNodesByOrder(orderId) {
    return this.getPatternNodes().filter(n => n.patternOrderId === orderId).sort((a, b) => a.sortOrder - b.sortOrder);
  },
  getNodesByAssignee(userId) { return this.getPatternNodes().filter(n => n.assigneeId === userId); },
  savePatternNode(n) { if (!n.id) n.id = this._id('PN'); return this._upsert(this.K.PATTERN_NODES, n); },
  deletePatternNode(id) { this._set(this.K.PATTERN_NODES, this.getPatternNodes().filter(n => n.id !== id)); },

  // Progress Reports
  getProgressReports() { return this._get(this.K.PROGRESS_REPORTS); },
  getReportsByNode(nodeId) { return this.getProgressReports().filter(r => r.nodeId === nodeId); },
  saveProgressReport(r) {
    if (!r.id) { r.id = this._id('PR'); r.createDate = today(); }
    return this._upsert(this.K.PROGRESS_REPORTS, r);
  },

  // Size Charts
  getSizeCharts() { return this._get(this.K.SIZE_CHARTS); },
  getSizeChartByDesign(designId) { return this.getSizeCharts().find(s => s.designId === designId); },
  saveSizeChart(s) { if (!s.id) s.id = this._id('SC'); return this._upsert(this.K.SIZE_CHARTS, s); },

  // Pattern Files
  getPatternFiles() { return this._get(this.K.PATTERN_FILES); },
  getFilesByDesign(designId) { return this.getPatternFiles().filter(f => f.designId === designId); },
  savePatternFile(f) {
    if (!f.id) { f.id = this._id('PF'); f.createDate = today(); }
    return this._upsert(this.K.PATTERN_FILES, f);
  },
  deletePatternFile(id) { this._set(this.K.PATTERN_FILES, this.getPatternFiles().filter(f => f.id !== id)); },

  // Review Records
  getReviewRecords() { return this._get(this.K.REVIEW_RECORDS); },
  getReviewsByOrder(orderId) { return this.getReviewRecords().filter(r => r.patternOrderId === orderId); },
  saveReviewRecord(r) {
    if (!r.id) { r.id = this._id('RV'); r.createDate = today(); }
    return this._upsert(this.K.REVIEW_RECORDS, r);
  },

  // Production Orders
  getProductionOrders() { return this._get(this.K.PRODUCTION_ORDERS); },
  getProductionOrderById(id) { return this.getProductionOrders().find(o => o.id === id); },
  getProductionByDesign(designId) { return this.getProductionOrders().filter(o => o.designId === designId); },
  saveProductionOrder(o) {
    if (!o.id) { o.id = this._id('PRD'); o.createDate = today(); }
    return this._upsert(this.K.PRODUCTION_ORDERS, o);
  },

  // Production Progress
  getProductionProgress() { return this._get(this.K.PRODUCTION_PROGRESS); },
  getProgressByOrder(orderId) { return this.getProductionProgress().filter(p => p.productionOrderId === orderId); },
  saveProductionProgressRecord(r) {
    if (!r.id) { r.id = this._id('PP'); r.createDate = today(); }
    return this._upsert(this.K.PRODUCTION_PROGRESS, r);
  },

  clearAll() { Object.values(this.K).forEach(k => localStorage.removeItem(k)); },
};

function today() { return new Date().toISOString().split('T')[0]; }
