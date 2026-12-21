'use strict';

const R = JSON.parse(document.getElementById('report-data').textContent);
const H = R.headline, C = R.coverage, T = R.tier_counts;
const localPeers = R.peer_method === 'balanced_2km';
const isDemo = document.body.dataset.edition === 'demo';
const el = id => document.getElementById(id);
const finite = value => value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value));
const count = value => finite(value) ? Number(value).toLocaleString('en-GB', {maximumFractionDigits: 0}) : '—';
const number = (value, digits = 1) => finite(value) ? Number(value).toLocaleString('en-GB', {minimumFractionDigits: digits, maximumFractionDigits: digits}) : '—';
const percent = (value, digits = 1, signed = false) => finite(value) ? (signed && Number(value) > 0 ? '+' : '') + number(value, digits) + '%' : '—';
const money = value => finite(value) ? count(value) + ' PLN' : '—';
const sqmMoney = value => finite(value) ? count(value) + ' PLN/m²' : '—';
const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const safeUrl = value => typeof value === 'string' && value.startsWith('https://') ? escapeHtml(value) : '';
const change = value => '<span class="' + (Number(value) > 0 ? 'up' : Number(value) < 0 ? 'down' : 'neutral') + '">' + percent(value, 2, true) + '</span>';
const share = value => finite(value) ? percent(100 * value, 1) : '—';
const stat = (label, value) => '<div><span>' + escapeHtml(label) + '</span><strong>' + value + '</strong></div>';
const metric = (label, value, note = '') => '<div><span>' + escapeHtml(label) + '</span><strong>' + value + '</strong>' + (note ? '<small class="muted small">' + escapeHtml(note) + '</small>' : '') + '</div>';
const kpi = (label, value, note) => '<article class="kpi"><div class="label">' + escapeHtml(label) + '</div><strong>' + value + '</strong><small>' + escapeHtml(note) + '</small></article>';
const priorityCount = (T.strong_reference_gap || 0) + (T.priority_inspection || 0);
const watchCount = T.watchlist || 0;

function renderOverview() {
  if (isDemo) {
    el('edition-label').textContent = 'Frozen product demonstration · 20 December 2026';
    el('demo-link').hidden=false; el('demo-link').href='../../index.html'; el('demo-link').textContent='Latest report ↗';
  } else if (!localPeers) { el('demo-link').hidden=false; el('demo-preview-note').hidden=false; }
  el('statusline').textContent = H.status === 'ok' ? 'Index support passed' : 'Index support limited';
  el('statusline').classList.toggle('warn', H.status !== 'ok');
  const weekly = H.published_1w_change_pct;
  let reading = !finite(weekly) ? 'Matched weekly movement is unavailable under the index support rules.' :
    'Comparable asking prices ' + (Math.abs(weekly) < .1 ? 'were broadly stable' : weekly > 0 ? 'increased' : 'decreased') + ' this week (' + percent(weekly, 2, true) + ').';
  if (priorityCount) reading += ' ' + count(priorityCount) + ' offers met the conservative reference threshold.';
  else if (localPeers && R.peer_candidates) reading += ' ' + count(R.peer_candidates) + ' offers are at least 10% below local asking peers and at or below estimated transaction value.';
  else reading += ' Explore the valuation watchlist and price comparisons.';
  el('snapshot-reading').textContent = reading;
  el('snapshot-metrics').innerHTML = metric('4-week matched movement', change(H.published_4w_change_pct)) + metric('Source developers', count(C.developers));
  el('kpis').innerHTML =
    kpi('Observed asking median / m²', sqmMoney(H.current_median), 'Raw weekly median change ' + percent(H.raw_change_pct, 2, true)) +
    kpi('Matched asking-price change', change(weekly), '4 weeks ' + percent(H.published_4w_change_pct, 2, true) + ' · index ' + number(H.published_index, 2)) +
    kpi('Observed developer units', count(C.observed_n), count(H.matched_n) + ' matched · ' + share(H.matched_current_share) + ' overlap') +
    kpi(localPeers ? 'Offers meeting both price checks' : 'Valuation watchlist', count(localPeers ? R.peer_candidates : watchCount),
      localPeers ? count(priorityCount) + ' conservative candidates · ' + count(R.peer_supported) + ' locally supported' : count(priorityCount) + ' conservative · archived district comparison');
  const warnings = R.warnings || [];
  if (warnings.length) {
    el('warnings-detail').hidden = false;
    el('warning-summary').textContent = 'Analysis-vintage data notes (' + warnings.length + ')';
    el('warnings').innerHTML = warnings.map(v => '<li>' + escapeHtml(v) + '</li>').join('');
  }
}

async function renderSourceHealth() {
  const box = el('service-health');
  try {
    const response = await fetch('../../service-status.json', {cache: 'no-store'});
    if (!response.ok) throw new Error('Current status unavailable');
    const status = await response.json();
    const alerts = [];
    const dateParts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {timeZone:'Europe/Warsaw',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(p => [p.type,p.value]));
    const today = new Date(dateParts.year + '-' + dateParts.month + '-' + dateParts.day + 'T00:00:00Z');
    today.setUTCDate(today.getUTCDate() - (today.getUTCDay() || 7));
    const expected = today.toISOString().slice(0,10);
    if (status.latest_published_week && status.latest_published_week < expected) alerts.push('Expected report ' + expected + ' is pending; latest published edition ' + status.latest_published_week + ' remains available.');
    if (status.publication_status === 'build_failed') alerts.push('Latest publication failed; the prior completed report is preserved.');
    const labels = {catalog:'Offer catalog',offer_batch:'Offer ingestion',rcn_archive:'Municipal transaction archive',rcn_wfs:'Transaction WFS'};
    for (const [key, value] of Object.entries(status.sources || {})) {
      if (value.status !== 'checked') alerts.push((labels[key] || key) + ': ' + (value.status || 'unknown') + '; last successful check ' + (value.last_success || 'unknown'));
      else if (value.last_success && Date.now() - Date.parse(value.last_success) > 3*86400000) alerts.push((labels[key] || key) + ': last successful check older than three days.');
    }
    const checkedAt = Date.parse(status.checked_at_utc);
    if (!Number.isFinite(checkedAt) || Date.now() - checkedAt > 3*86400000) alerts.push('Operational status is stale or unavailable.');
    const failedRegistry=Object.entries(status.sources||{}).some(([key,value])=>key.startsWith('rcn_')&&value.status!=='checked');
    const header = alerts.length ? 'Current service status: '+(failedRegistry?'transaction-source notices · ':'')+alerts.length+' notices' : 'Current service status: source checks available';
    box.innerHTML = '<details class="' + (alerts.length ? '' : 'ok') + '"><summary>' + escapeHtml(header) + '</summary>' +
      '<p class="small">Latest operational status, separate from this dated analysis. Last checked ' + escapeHtml(status.checked_at_utc || 'unknown') + '.</p>' +
      (alerts.length ? '<ul>' + alerts.map(a => '<li>' + escapeHtml(a) + '</li>').join('') + '</ul>' : '') + '</details>';
  } catch {
    box.innerHTML = '<details><summary>Current service status unavailable</summary><p>Use this report’s dated coverage and provenance, and consult the publication archive.</p></details>';
  }
}

function renderMarket() {
  const values = [
    {className:'cut',label:'Decreased',value:H.decrease_share,color:'#b66b4b'},
    {className:'same',label:'Unchanged',value:H.unchanged_share,color:'#a9c5ad'},
    {className:'raise',label:'Increased',value:H.increase_share,color:'#377c67'}
  ];
  el('price-activity').innerHTML = '<strong>' + count(H.matched_n) + '</strong><p>Matched units in weekly comparison</p>' +
    '<div class="activity-bar" aria-hidden="true">' + values.map(v => '<i class="' + v.className + '" style="width:' + (finite(v.value) ? Math.min(100, Math.max(0,100*v.value)) : 0) + '%"></i>').join('') + '</div>' +
    '<div class="activity-legend">' + values.map(v => '<span><i style="background:' + v.color + '"></i>' + v.label + ' ' + share(v.value) + '</span>').join('') + '</div>';
  el('activity').innerHTML = stat('Weekly change', change(H.published_1w_change_pct)) +
    stat('Developer-cluster interval', percent(H.ci_low_pct,2,true) + ' to ' + percent(H.ci_high_pct,2,true)) +
    stat('Raw median change', change(H.raw_change_pct)) + stat('New / disappearing IDs', count(H.new_ids) + ' / ' + count(H.disappearing_ids));
  el('transaction-date').textContent = R.transaction_mature_through || 'Unavailable';
  el('transaction-stats').innerHTML = (R.transaction || []).map(x => '<div class="transaction-block"><h4>' + escapeHtml(x.market) + ' market</h4>' +
    '<div class="index-value">' + number(x.published_index,2) + '<small>' + change(x.published_change_pct) + ' month</small></div><div class="stats">' + stat('Deed-price median',sqmMoney(x.current_median)) + stat('Mature deeds',count(x.current_n)) + '</div></div>').join('');
  el('reprice-stats').innerHTML = metric('Observed cuts ≥1%',count(R.price_cuts)) + metric('Comparable offers',count(R.price_cuts_comparable)) + metric('Cut share',percent(R.price_cuts_comparable ? 100*R.price_cuts/R.price_cuts_comparable : null,1));
  if (R.predictive_monitoring) {
    el('predictive-panel').hidden = false;
    el('predictive-monitoring').innerHTML = metric('Evaluated cut origins',count(R.predictive_monitoring.repricing_evaluated_origins)) + metric('Evaluated market horizons',count(R.predictive_monitoring.outlook_evaluated_origins)) + metric('Release status','Research only');
  }
}

function renderEvidence() {
  const labels = {year_index:'Calendar time',log_metro_km:'Metro distance',log_centre_km:'Centre distance',market:'Market segment',latitude:'Latitude',log_area:'Floor area',district:'District',log_train_km:'Train distance',log_tram_km:'Tram distance',log_mall_km:'Mall distance'};
  const drivers = R.drivers || [];
  const max = Math.max(0,...drivers.map(d=>d.mean_abs_shap_log_price));
  el('drivers').innerHTML = drivers.map(d => '<div class="driver"><span>' + escapeHtml(labels[d.feature] || d.feature) + '</span><div class="bar" aria-hidden="true"><i style="width:' + (max ? 100*d.mean_abs_shap_log_price/max : 0) + '%"></i></div><strong>' + number(d.mean_abs_shap_log_price,3) + '</strong></div>').join('');
  const v=(R.valuation_validation || []).find(x=>x.mode==='geo') || {};
  el('validation').innerHTML = stat('Primary holdout transactions',count(v.n)) + stat('Median absolute percentage error',percent(v.median_ape_pct,2)) +
    stat('Mean absolute error',sqmMoney(v.mae_pln_m2)) + stat('90% interval empirical coverage',share(v.coverage_90)) + stat('Geo / district valuations',count(R.model_counts?.geo || 0)+' / '+count(R.model_counts?.district || 0));
  el('modelage').textContent = 'Model release ' + R.model_as_of + '; training through ' + R.training_cutoff + '; age ' + R.model_age_days + ' days.';
  if (R.valuation_quality) {
    const q=R.valuation_quality, recent=(q.recent_deed_metrics || []).find(x=>x.segment==='geo/primary'&&x.supported);
    const reviewLabels={monitoring:'Monitoring',investigate_waiting_for_mature_data:'Await mature data',challenger_review_due:'Challenger review due'};
    el('valuation-health-panel').hidden=false;
    el('valuation-health').innerHTML = metric('Offers valued',share(q.estimated_share))+metric('Geographic valuations',share(q.geo_share))+
      metric('Input flags',q.reference_status==='available'?count(q.drift_flags.length):'Reference pending')+
      metric('Review state',escapeHtml(reviewLabels[q.review.status] || q.review.status),count(q.review.new_mature_months)+' new mature months')+
      metric('Recent supported deed MAE',recent?sqmMoney(recent.mae_pln_m2):'Pending',recent?recent.month+' primary geo':'Post-release data required');
    el('valuation-health-note').textContent = q.deed_status==='available'?'Delayed deed replay checks the frozen model on unseen calendar dates.':'Mature registry through '+q.mature_through+'. Supported post-release deed outcomes are pending.';
  }
  el('coverage-stats').innerHTML=metric('Known district',share(C.known_district_share))+metric('Explicit apartment type',share(C.explicit_apartment_share))+
    metric('Fresh source ≤7 days',share(C.fresh_7_share))+metric('Area inferred',share(C.derived_area_share))+metric('Source developers',count(C.developers))+metric('Price conflicts',share(C.conflict_share));
  el('revision-note').textContent=R.revision ? 'Previously published '+R.revision.week+' index '+number(R.revision.original_index,3)+'; recalculated with this revision '+number(R.revision.recalculated_index,3)+'. Original vintage remains archived.' : 'This report records its original source, model and code revisions.';
  el('provenance').innerHTML=stat('Report cutoff',escapeHtml(R.as_of))+stat('Source revision',escapeHtml(R.source_revision))+stat('Code revision',escapeHtml(R.code_revision))+
    stat('Valuation model SHA-256',escapeHtml(R.valuation_model_sha256 || '—'))+stat('Repricing model SHA-256',escapeHtml(R.repricing_model_sha256 || '—'))+
    stat('GitHub Actions run',R.workflow_run==='local'?'Local':'<a href="https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/'+escapeHtml(R.workflow_run)+'">'+escapeHtml(R.workflow_run)+'</a>')+
    stat('Latest source observation',escapeHtml(R.source_status?.last_observed || '—'));
}

const modes = localPeers ? [
  {id:'peer',title:'Local value shortlist',count:R.peer_candidates,short:'≥10% below independent local asking peers; at or below model point.',description:'A locally discounted apartment whose asking price also meets the model-point criterion. Compare the 2 km independent-developer reference and empirical valuation range.'},
  {id:'watchlist',title:'Valuation watchlist',count:watchCount,short:'Below the model point, within the historical range.',description:'Asking price is below the transaction-equivalent point estimate but above the conservative lower 80% reference. Review the uncertainty before pursuing it.'},
  {id:'priority',title:'Conservative threshold',count:priorityCount,short:'At or below the lower 80% valuation reference.',description:'Source-eligible apartments at or below the lower empirical 80% valuation reference. An empty list means no apartment currently meets this strict criterion.'},
  {id:'context',title:'Local market context',count:R.peer_context_candidates,short:'Locally cheaper, above the transaction-equivalent estimate.',description:'At least 10% below independent local asking peers while remaining above the model point. Use these comparisons to investigate local market context.'}
] : [
  {id:'watchlist',title:'Valuation watchlist',count:watchCount,short:'Below the model point, within the historical range.',description:'Asking price is below the transaction-equivalent point estimate and above the conservative lower 80% reference.'},
  {id:'priority',title:'Conservative threshold',count:priorityCount,short:'At or below the lower 80% valuation reference.',description:'Source-eligible apartments at or below the lower empirical 80% reference.'},
  {id:'legacy',title:'District price comparison',count:R.peer_candidates,short:'Archived district-and-area reference method.',description:'The archived edition compares asking prices within district and size groups. This legacy asking-price comparison can include prices above the model estimate.'}
];
let mode = modes.find(item => item.count > 0)?.id || modes[0].id;
let all = [], filtered = [], selectedIds = new Set(), displayLimit = 12, loaded = false;

function matchMode(x, id) {
  if (id==='priority') return ['priority_inspection','strong_reference_gap'].includes(x.tier);
  if (id==='watchlist') return x.tier==='watchlist';
  if (id==='legacy') return finite(x.peer_gap) && x.peer_gap>=.10;
  return x.peer_signal===(id==='peer'?'concordant':'divergent');
}
function setMode(id, reRender = true) {
  if (!modes.some(item=>item.id===id)) return;
  mode=id;displayLimit=12;
  if (reRender) render();
}
function renderModes() {
  el('opportunity-summary').innerHTML=modes.map(m=>'<button type="button" class="mode-card" data-mode="'+m.id+'" aria-pressed="'+(m.id===mode)+'"><span class="mode-head"><span class="mode-title">'+escapeHtml(m.title)+'</span><span class="mode-number">'+count(m.count)+'</span></span><small>'+escapeHtml(m.short)+'</small></button>').join('');
}
function updateModes() {
  el('opportunity-summary').querySelectorAll('button[data-mode]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.mode===mode)));
  const item=modes.find(m=>m.id===mode);
  el('mode-label').textContent=item.title;
  el('mode-label').classList.toggle('warn',mode==='context'||mode==='legacy');
  el('mode-note').textContent=item.description;
}
function filterValues() {
  const numeric=id=>el(id).value===''?null:Number(el(id).value);
  return {district:el('district-filter').value,budget:numeric('budget-filter'),min:numeric('area-min'),max:numeric('area-max'),
    sort:el('sort-filter').value,diversify:el('diversify-filter').checked};
}
function validFilters(f) {
  if ([f.budget,f.min,f.max].some(v=>v!==null&&(!Number.isFinite(v)||v<=0))) return 'Enter positive budget and area values.';
  if (f.min!==null&&f.max!==null&&f.min>f.max) return 'Minimum area must be no greater than maximum area.';
  return '';
}
function applyUrlState() {
  const url = new URL(location.href);
  const desired = url.searchParams.get('view');
  if (modes.some(item=>item.id===desired)) mode=desired;
  for (const [key,id] of [['budget','budget-filter'],['min','area-min'],['max','area-max'],['sort','sort-filter']]) {
    const value=url.searchParams.get(key);
    if (value!==null) el(id).value=value;
  }
  if (!el('sort-filter').value) el('sort-filter').value='reference';
  const district=url.searchParams.get('district');
  if (district && [...el('district-filter').options].some(o=>o.value===district)) el('district-filter').value=district;
  el('diversify-filter').checked=url.searchParams.get('diversify')!=='0';
}
function searchUrl() {
  const url=new URL(location.href);
  const f=filterValues();
  url.search='';
  url.searchParams.set('view',mode);
  for (const [key,value] of Object.entries({district:f.district,budget:f.budget,min:f.min,max:f.max,sort:f.sort})) if (value!==null&&value!=='') url.searchParams.set(key,value);
  if (!f.diversify) url.searchParams.set('diversify','0');
  url.hash='opportunities';
  return url.href;
}
async function copySearch() {
  const link=searchUrl();
  try {
    if (!navigator.clipboard) throw new Error('Clipboard unavailable');
    await navigator.clipboard.writeText(link);
    el('search-feedback').textContent='Search link copied. It includes the report date, view and your current filters.';
  } catch {
    el('search-feedback').textContent='Search link: '+link;
  }
}
function compareBy(f) {
  const low = (x,key) => finite(x[key]) ? Number(x[key]) : Infinity;
  const high = (x,key) => finite(x[key]) ? Number(x[key]) : -Infinity;
  return (a,b) => {
    let primary=0;
    if(f.sort==='price') primary=low(a,'total_price_reference')-low(b,'total_price_reference');
    else if(f.sort==='model') primary=high(b,'point_gap')-high(a,'point_gap');
    else if(f.sort==='cut') primary=low(a,'change_4w_pct')-low(b,'change_4w_pct');
    else if(f.sort==='area') primary=high(b,'area_m2')-high(a,'area_m2');
    else {
      const field=mode==='peer'||mode==='context'||mode==='legacy'?'peer_gap':'conservative_gap';
      primary=high(b,field)-high(a,field);
    }
    return primary || (low(a,'change_4w_pct')-low(b,'change_4w_pct')) || String(a.unit_id).localeCompare(String(b.unit_id)) || a._id-b._id;
  };
}
function diverseRows(rows, diversify) {
  if (!diversify) return rows;
  const developers=new Map(), projects=new Map(), profiles=new Set(), output=[];
  for (const x of rows) {
    const developer=x.developer_group||'row-'+x._id, project=x.project_group||'row-'+x._id, profile=x.profile_group||'row-'+x._id;
    if ((developers.get(developer)||0)>=4||(projects.get(project)||0)>=2||profiles.has(profile)) continue;
    output.push(x); developers.set(developer,(developers.get(developer)||0)+1);projects.set(project,(projects.get(project)||0)+1);profiles.add(profile);
  }
  return output;
}
function readableFlags(x) {
  const labels={area_inferred:'Area inferred — verify floor area',availability_unverified:'Availability unverified',source_freshness:'Source freshness check',conflict:'Price conflict',district_unknown:'Unknown district'};
  return String(x.review_flags||'').split(';').map(s=>s.trim()).filter(Boolean).map(s=>labels[s]||s.replaceAll('_',' '));
}
function gapText(gap) {
  if (!finite(gap)) return 'Unavailable';
  if (Math.abs(gap)<.00005) return 'At reference';
  return percent(Math.abs(gap)*100,1)+(gap>0?' below':' above');
}
function valuationRange(x) {
  const values=[x.lower_80,x.upper_80,x.prediction,x.observed_asking_price_per_m2];
  if (!values.every(finite) || Number(x.lower_80)>Number(x.upper_80)) return '<div class="range-box"><span class="muted small">Valuation range unavailable</span></div>';
  const lower=Math.min(...values.map(Number)), upper=Math.max(...values.map(Number));
  const pad=Math.max(100,(upper-lower)*.08);
  const position=value=>Math.max(0,Math.min(100,100*(Number(value)-lower+pad)/(upper-lower+2*pad)));
  const a=position(x.lower_80),b=position(x.upper_80);
  const label='Asking '+sqmMoney(x.observed_asking_price_per_m2)+', estimate '+sqmMoney(x.prediction)+', empirical 80% range '+sqmMoney(x.lower_80)+' to '+sqmMoney(x.upper_80);
  return '<div class="range-box"><div class="range-header"><span>Transaction-equivalent estimate</span><strong>'+sqmMoney(x.prediction)+'</strong></div>'+
    '<div class="range-track" role="img" aria-label="'+escapeHtml(label)+'"><i class="range-band" style="left:'+a.toFixed(2)+'%;width:'+(b-a).toFixed(2)+'%"></i><i class="model-marker" style="left:'+position(x.prediction).toFixed(2)+'%"></i><i class="ask-marker" style="left:'+position(x.observed_asking_price_per_m2).toFixed(2)+'%"></i></div>'+
    '<div class="range-ends"><span>'+count(x.lower_80)+' lower 80%</span><span>'+count(x.upper_80)+' upper 80%</span></div>'+
    '<div class="range-legend"><span><i class="legend-ask"></i> Asking price</span><span><i class="legend-model"></i> Estimate</span><span><i class="legend-band"></i> Historical 80% range (PLN/m²)</span></div></div>';
}
function offerCard(x) {
  const flags=readableFlags(x);
  const peerLabel=localPeers?'Independent local asking reference':'District asking reference';
  let peerNote=finite(x.peer_reference)?sqmMoney(x.peer_reference):'Reference unavailable';
  if (localPeers&&finite(x.peer_n_profiles)) peerNote+=' · '+count(x.peer_n_profiles)+' profiles / '+count(x.peer_n_groups)+' developers';
  const link=safeUrl(x.url);
  const id=escapeHtml(x.unit_id||'—');
  const shortId=escapeHtml(String(x.unit_id||'—').slice(-8));
  const sourceAge=finite(x.source_age_days)?count(x.source_age_days)+'d source age':'Source age unknown';
  return '<article class="offer" data-row="'+x._id+'">'+
    '<div class="offer-top"><div><p class="location">'+escapeHtml(x.district)+'</p><h3>'+escapeHtml(x.street||'Address not listed')+'</h3><small>'+number(x.area_m2,1)+' m² · '+sourceAge+' · Unit …'+shortId+'</small></div><label class="checkbox"><input type="checkbox" class="compare-toggle" data-id="'+x._id+'" '+(selectedIds.has(x._id)?'checked':'')+'> Compare</label></div>'+
    '<div class="ask-row"><div><div class="ask-total">'+money(x.total_price_reference)+'</div><span>Asking total</span></div><div><div class="ask-unit">'+sqmMoney(x.observed_asking_price_per_m2)+'</div><span>Asking price per m²</span></div></div>'+
    valuationRange(x)+'<div class="offer-metrics">'+
    '<div class="offer-metric '+(finite(x.point_gap)&&x.point_gap<0?'warning':'')+'"><span>Versus model point</span><strong>'+gapText(x.point_gap)+'</strong><small>Modeled transaction reference</small></div>'+
    '<div class="offer-metric"><span>'+peerLabel+'</span><strong>'+gapText(x.peer_gap)+'</strong><small>'+escapeHtml(peerNote)+'</small></div></div>'+
    '<div class="offer-meta"><span>4-week change <strong>'+change(x.change_4w_pct)+'</strong></span>'+
    (x.similar_offer_count>1?'<span class="pill muted-pill">'+count(x.similar_offer_count)+' similar profiles</span>':'')+
    (flags.some(f=>f.startsWith('Area inferred'))?'<span class="pill warn">Area inferred</span>':'')+
    '<span class="pill muted-pill">Availability unverified</span></div>'+
    '<div class="offer-source"><details><summary>Evidence &amp; unit details</summary><p>Unit: '+id+'</p><p>'+escapeHtml(flags.join(' · ') || 'Source checks passed')+'</p>'+
    (localPeers&&finite(x.peer_radius_km)?'<p>Local radius '+number(x.peer_radius_km,1)+' km · median comparison distance '+number(x.peer_median_distance_km,1)+' km.</p>':'')+
    '</details>'+(link?'<a href="'+link+'" target="_blank" rel="noopener noreferrer">Developer price-list source ↗</a>':'<span class="small muted">Source link unavailable</span>')+'</div></article>';
}

function emptyResults(f,error) {
  if (error) return '<div class="empty-state"><h3>Check the search filters</h3><p>'+escapeHtml(error)+'</p></div>';
  const available=modes.filter(m=>m.id!==mode&&m.count>0);
  return '<div class="empty-state"><h3>No matching apartments in this view</h3><p>'+
    (mode==='priority'?'No apartment in this filtered group meets the conservative valuation threshold.':'Try a different budget, area or district.')+
    '</p><div class="actions">'+available.slice(0,2).map(m=>'<button type="button" class="button secondary" data-switch-mode="'+m.id+'">Explore '+escapeHtml(m.title)+'</button>').join('')+
    '<button type="button" class="button secondary" data-clear-filters>Clear filters</button></div></div>';
}
function render() {
  updateModes();
  if (!loaded) return;
  const f=filterValues(), error=validFilters(f);
  el('filter-error').hidden=!error;
  el('filter-error').textContent=error;
  filtered=error?[]:all.filter(x=>matchMode(x,mode)&&(!f.district||x.district===f.district)&&
    (f.budget===null||finite(x.total_price_reference)&&x.total_price_reference<=f.budget)&&
    (f.min===null||finite(x.area_m2)&&x.area_m2>=f.min)&&(f.max===null||finite(x.area_m2)&&x.area_m2<=f.max)).sort(compareBy(f));
  const available=diverseRows(filtered,f.diversify), shown=available.slice(0,displayLimit);
  el('result-count').textContent=count(filtered.length)+' matching observations · '+count(shown.length)+' shown of '+count(available.length)+(f.diversify?' diversified':'');
  el('results-explanation').textContent=f.diversify?'Diversified by developer, project and identical comparison profile. Export includes all matching observations.':'All matching profiles, sorted by your chosen criterion.';
  el('download').disabled=!filtered.length;el('share-search').disabled=Boolean(error);
  el('result-list').innerHTML=shown.length?shown.map(offerCard).join(''):emptyResults(f,error);
  el('more-row').hidden=available.length<=displayLimit;
  renderComparison();
}
function setCheckboxes() {
  for (const box of el('result-list').querySelectorAll('.compare-toggle')) {
    box.checked=selectedIds.has(Number(box.dataset.id));box.disabled=!box.checked&&selectedIds.size>=3;
  }
}
function renderComparison() {
  const entries=[...selectedIds].map(id=>all.find(row=>row._id===id)).filter(Boolean);
  el('comparison-tray').hidden=entries.length===0;
  setCheckboxes();
  if (!entries.length) return;
  el('compare-count').textContent=entries.length+' / 3';
  const fields=[
    ['Area',x=>number(x.area_m2,1)+' m²'],['Asking total',x=>money(x.total_price_reference)],['Ask / m²',x=>sqmMoney(x.observed_asking_price_per_m2)],
    ['Model estimate',x=>sqmMoney(x.prediction)],['Empirical 80% range',x=>count(x.lower_80)+'–'+count(x.upper_80)+' PLN/m²'],
    [localPeers?'Local asking reference':'District asking reference',x=>sqmMoney(x.peer_reference)],
    ['Versus model',x=>gapText(x.point_gap)],['Versus peers',x=>gapText(x.peer_gap)],['4-week change',x=>change(x.change_4w_pct)],
    ['Source',x=>safeUrl(x.url)?'<a href="'+safeUrl(x.url)+'" target="_blank" rel="noopener noreferrer">Price list ↗</a>':'—']
  ];
  el('comparison-table').innerHTML='<table class="compare-table"><thead><tr><th scope="col">Apartment</th>'+entries.map(x=>'<th scope="col">'+escapeHtml(x.district)+'<br>'+escapeHtml(x.street||'Address not listed')+'<br><small title="'+escapeHtml(x.unit_id||'—')+'">Unit …'+escapeHtml(String(x.unit_id||'—').slice(-8))+'</small><button type="button" class="remove-compare" data-remove="'+x._id+'">Remove</button></th>').join('')+'</tr></thead><tbody>'+
    fields.map(([name,fn])=>'<tr><th scope="row">'+escapeHtml(name)+'</th>'+entries.map(x=>'<td>'+fn(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function clearFilters() {
  el('filters').reset();displayLimit=12;el('search-feedback').textContent='';render();
}
function exampleSearch() {
  clearFilters();el('budget-filter').value='800000';el('area-min').value='40';el('area-max').value='80';
  setMode(localPeers?'peer':'watchlist');el('opportunities').scrollIntoView({block:'start'});
}
function downloadCsv() {
  if (!filtered.length) return;
  const fields=['district','street','unit_id','area_m2','total_price_reference','observed_asking_price_per_m2','prediction','lower_80','upper_80','point_gap','conservative_gap','peer_gap','peer_reference','peer_signal','peer_n_profiles','peer_n_groups','peer_radius_km','peer_median_distance_km','change_4w_pct','tier','review_flags','url'];
  const cell=value=>{
    if (typeof value==='number') return String(value);
    const text=String(value??'');
    const safe=/^[\s]*[=+@\-]/.test(text)?"'"+text:text;
    return '"'+safe.replaceAll('"','""')+'"';
  };
  const csv=[fields.join(','),...filtered.map(x=>fields.map(k=>cell(x[k])).join(','))].join('\r\n');
  const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download='warsaw-'+R.as_of+'-'+mode+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function renderDistricts() {
  const rows=(R.districts||[]).filter(x=>x.district&&x.district!=='Unknown');
  const price=x=>Number(x.median_all??x.median_eligible??x.median??0), stock=x=>Number(x.size??x.current_n??0);
  const sort=el('district-sort').value;
  rows.sort((a,b)=>sort==='stock'?stock(b)-stock(a):sort==='change'?(finite(b.published_change_pct)?b.published_change_pct:-Infinity)-(finite(a.published_change_pct)?a.published_change_pct:-Infinity)||a.district.localeCompare(b.district):sort==='name'?a.district.localeCompare(b.district):price(b)-price(a));
  const max=Math.max(1,...rows.map(price));
  el('district-rows').innerHTML=rows.map(x=>'<tr><td><button class="district-link" type="button" data-district="'+escapeHtml(x.district)+'">'+escapeHtml(x.district)+' ↗</button></td><td>'+count(stock(x))+'</td><td><div class="district-price"><div class="district-bar" aria-hidden="true"><i style="width:'+100*price(x)/max+'%"></i></div><strong>'+count(price(x))+'</strong></div></td><td>'+count(x.matched_n)+'</td><td>'+change(x.published_change_pct)+'</td><td><span class="pill '+(x.status==='ok'?'':x.status==='caution_low_overlap'?'warn':'muted-pill')+'">'+(x.status==='ok'?'Passed':x.status==='caution_low_overlap'?'Low overlap':'Withheld')+'</span></td></tr>').join('');
}
function selectDistrict(district) {
  if (!loaded) return;
  const f=el('district-filter');
  if (![...f.options].some(o=>o.value===district)) { const option=document.createElement('option');option.value=district;option.textContent=district;f.append(option); }
  f.value=district;displayLimit=12;render();el('opportunities').scrollIntoView({block:'start'});
}
function connectFinder() {
  renderModes();updateModes();
  el('opportunity-summary').addEventListener('click',e=>{const b=e.target.closest('[data-mode]');if(b)setMode(b.dataset.mode);});
  el('filters').addEventListener('input',()=>{displayLimit=12;el('search-feedback').textContent='';render();});
  el('filters').addEventListener('submit',e=>e.preventDefault());
  el('reset-filters').addEventListener('click',clearFilters);el('example-search').addEventListener('click',exampleSearch);
  el('download').addEventListener('click',downloadCsv);el('share-search').addEventListener('click',copySearch);
  el('show-more').addEventListener('click',()=>{displayLimit+=12;render();});
  el('result-list').addEventListener('change',e=>{if(e.target.matches('.compare-toggle')){const id=Number(e.target.dataset.id);if(e.target.checked&&selectedIds.size<3)selectedIds.add(id);else selectedIds.delete(id);renderComparison();}});
  el('result-list').addEventListener('click',e=>{const b=e.target.closest('[data-switch-mode]');if(b)setMode(b.dataset.switchMode);if(e.target.closest('[data-clear-filters]'))clearFilters();});
  el('comparison-table').addEventListener('click',e=>{const b=e.target.closest('[data-remove]');if(b){selectedIds.delete(Number(b.dataset.remove));renderComparison();}});
  el('clear-compare').addEventListener('click',()=>{selectedIds.clear();renderComparison();});
  el('district-sort').addEventListener('change',renderDistricts);
  el('district-rows').addEventListener('click',e=>{const b=e.target.closest('[data-district]');if(b)selectDistrict(b.dataset.district);});
  fetch('candidates.json').then(r=>{if(!r.ok)throw new Error('Candidate data unavailable');return r.json();}).then(rows=>{
    if (!Array.isArray(rows)) throw new Error('Invalid candidate data');
    all=rows.map((row,i)=>({...row,_id:i}));
    const districts=new Set([...(R.districts||[]).map(x=>x.district),...all.map(x=>x.district)].filter(x=>x&&x!=='Unknown'));
    for (const name of [...districts].sort((a,b)=>a.localeCompare(b))) {const option=document.createElement('option');option.value=name;option.textContent=name;el('district-filter').append(option);}
    loaded=true;applyUrlState();render();
  }).catch(()=>{el('result-count').textContent='Comparison data unavailable';el('result-list').innerHTML='<div class="empty-state"><h3>Could not load comparison data</h3><p>Refresh the page or open this edition from the online publication archive.</p><div class="actions"><a class="button secondary" href="../../archive.html">Publication archive</a></div></div>';el('download').disabled=true;el('share-search').disabled=true;});
}

renderOverview();renderSourceHealth();renderMarket();renderDistricts();renderEvidence();connectFinder();
