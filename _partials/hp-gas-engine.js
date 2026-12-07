/* Heat pump vs gas furnace: yearly heating cost from hours of outdoor temperature. Used by the page (inline) and by scripts/check_hp_gas_parity.py (node).
   M = data/hp-vs-gas/model.json, C = {hours:{lowerEdgeF:hours/yr}, design_f}. All prices: elec in cents/kWh, gas in $/therm. */
(function (root) {
  function interp(curve, t) {
    if (t <= curve[0][0]) return curve[0][1];
    for (var i = 1; i < curve.length; i++) {
      if (t <= curve[i][0]) { var a = curve[i - 1], b = curve[i]; return a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0]); }
    }
    return curve[curve.length - 1][1];
  }
  function bins(C) {
    var out = [], k;
    for (k in C.hours) out.push([+k + 2.5, C.hours[k]]);
    return out.sort(function (a, b) { return a[0] - b[0]; });
  }
  function hdh(M, C) { var s = 0; bins(C).forEach(function (b) { if (b[0] < M.balance_f) s += (M.balance_f - b[0]) * b[1]; }); return s; }
  function ua(M, o, C) {
    if (o.gasTherms > 0) return o.gasTherms * M.btu_per_therm * o.afue / hdh(M, C);   // from the home's own heating gas use
    return M.ua_per_sqft * o.sqft * M.insulation[o.insulation];
  }
  function run(M, C, o) {
    var U = ua(M, o, C), q = M.quality[o.quality].factor, afue = o.afue / 100, design = C.design_f;
    var Qd = U * Math.max(M.balance_f - design, 1);                     // load at the 99% design temperature, Btu/h
    var capD = interp(M.capacity_curve_f, design);
    var kwh = 0, heat = 0, backupKwh = 0;
    bins(C).forEach(function (b) {
      var T = b[0], h = b[1];
      if (T >= M.balance_f) return;
      var load = U * (M.balance_f - T);                                 // Btu/h
      var cop = T < M.resistance_below_f ? 1 : Math.max(1, interp(M.cop_curve_f, T) * q);
      var cap = Qd * interp(M.capacity_curve_f, T) / capD;
      var hp = Math.min(load, cap), bk = load - hp;
      var e = (hp / cop + bk) * h / M.btu_per_kwh;
      kwh += e; backupKwh += bk * h / M.btu_per_kwh; heat += load * h;
    });
    var therms = heat / (M.btu_per_therm * afue);
    var elecRate = o.elec / 100, gasRate = o.gas;
    var hpCost = kwh * elecRate, gasCost = therms * gasRate;
    var gasAll = gasCost + (o.dropFixed ? o.gasFixed * 12 : 0);
    var seasonal = kwh > 0 ? heat / (kwh * M.btu_per_kwh) : 0;
    var breakEven = gasRate > 0 ? (o.elec / 100) * M.therm_kwh * afue / gasRate : null;
    return { ua: U, kwh: kwh, therms: therms, heatMMBtu: heat / 1e6, seasonalCop: seasonal, breakEvenCop: breakEven, hpCost: hpCost, gasCost: gasCost, gasAllCost: gasAll,
             savings: gasAll - hpCost, noHeat: heat / 1e6 < 3, backupShare: kwh > 0 ? backupKwh / kwh : 0, hdh: hdh(M, C) };
  }
  function tenYear(M, r, o) {
    var cum = 0, rows = [], y, g = 1, e = 1;
    for (y = 1; y <= 15; y++) { cum += r.gasAllCost * g - r.hpCost * e; rows.push(cum); g *= 1 + (o.gasEsc || 0) / 100; e *= 1 + (o.elecEsc || 0) / 100; }
    return rows;
  }
  function payback(rows, extra) {
    if (extra <= 0) return 0;
    for (var i = 0; i < rows.length; i++) if (rows[i] >= extra) { var prev = i ? rows[i - 1] : 0; return i + (extra - prev) / (rows[i] - prev); }
    return null;
  }
  var api = { run: run, tenYear: tenYear, payback: payback, interp: interp };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.HPGAS = api;
})(typeof window !== 'undefined' ? window : this);
