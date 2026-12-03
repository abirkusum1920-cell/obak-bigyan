// অবাক বিজ্ঞান — ঘড়ি। প্রতি ১০ মিনিটে দেখে, ঠিক সময়ে GitHub-কে কাজ চালাতে বলে।
const REPO = 'abirkusum1920-cell/obak-bigyan';
const JOBS = [
  {key: 'short_am', wf: 'make-video.yml', at: 7,  inputs: {kind: 'short', trigger: 'auto'}},
  {key: 'long_sun', wf: 'make-video.yml', at: 14, inputs: {kind: 'long', trigger: 'auto'}},  // রোজ; GitHub ২:৪৫ পর্যন্ত অপেক্ষা করে, ৪টে নাগাদ পোস্ট
  {key: 'short_pm', wf: 'make-video.yml', at: 18, inputs: {kind: 'short', trigger: 'auto'}},
  {key: 'report',   wf: 'weekly-report.yml', at: 21, day: 0},
  {key: 'comments', wf: 'comments.yml', every: 3},
  {key: 'panel',    wf: 'panel.yml', every: 6},
];

function tick() {
  const p = PropertiesService.getScriptProperties();
  const now = new Date();
  const ymd = Utilities.formatDate(now, 'Asia/Kolkata', 'yyyy-MM-dd');
  const h = Number(Utilities.formatDate(now, 'Asia/Kolkata', 'H'));
  const dow = Number(Utilities.formatDate(now, 'Asia/Kolkata', 'u')) % 7; // রবিবার = 0
  JOBS.forEach(function (j) {
    let slot;
    if (j.every) slot = ymd + '#' + Math.floor(h / j.every);
    else if (h >= j.at && h < j.at + 2 && (j.day === undefined || j.day === dow)) slot = ymd;
    else return;
    const k = 'done_' + j.key;
    if (p.getProperty(k) === slot) return;
    if (run_(j.wf, j.inputs)) p.setProperty(k, slot);
  });
}

function run_(wf, inputs) {
  const p = PropertiesService.getScriptProperties();
  const r = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/' + wf + '/dispatches', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: {Authorization: 'Bearer ' + p.getProperty('GH_TOKEN'), Accept: 'application/vnd.github+json'},
    payload: JSON.stringify({ref: 'main', inputs: inputs || {}})});
  const ok = r.getResponseCode() === 204;
  const t = Utilities.formatDate(new Date(), 'Asia/Kolkata', 'dd/MM HH:mm');
  const log = JSON.parse(p.getProperty('log') || '[]');
  log.unshift(t + ' ' + wf + ' ' + (ok ? '✅' : '❌ ' + r.getResponseCode() + ' ' + r.getContentText().slice(0, 120)));
  p.setProperty('log', JSON.stringify(log.slice(0, 30)));
  if (!ok && p.getProperty('mailed') !== t.slice(0, 5)) {
    p.setProperty('mailed', t.slice(0, 5));
    MailApp.sendEmail(Session.getEffectiveUser().getEmail(), '⚠️ অবাক বিজ্ঞান ঘড়ি: GitHub কাজ চালাতে পারেনি',
      wf + ' চালানো যায়নি (' + r.getResponseCode() + ')। GitHub চাবির মেয়াদ শেষ হতে পারে — Claude-কে জানান।');
  }
  return ok;
}

function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(10).create();
  Logger.log('✅ ঘড়ি চালু — প্রতি ১০ মিনিটে দেখবে');
}

function test() {
  Logger.log(run_('panel.yml') ? '✅ GitHub চাবি ঠিক আছে' : '❌ চাবিতে সমস্যা — লগ দেখুন');
  Logger.log(PropertiesService.getScriptProperties().getProperty('log'));
}
