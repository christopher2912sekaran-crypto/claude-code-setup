// Claude handoff bridge (method A10). One copy runs in every VS Code window.
// Folder ~/.claude/handoff_bridge/:
//   windows/<pid>.json   heartbeat every 3 s: {pid, roots, tabs, ts}
//   requests/<id>.json   {op: open|close, root, title?, prompt?, delayMs?, ts}, polled every 700 ms
//   claimed/<id>.json    a request a window took (rename is atomic: one window wins)
//   results/<id>.json    {id, ok, op, pid, error?, label?, ts}
// Only a window whose workspace roots include `root` acts. Requests older than 60 s expire.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');

const BASE = path.join(os.homedir(), '.claude', 'handoff_bridge');
const DIRS = ['windows', 'requests', 'claimed', 'results'].map((d) => path.join(BASE, d));
const [WIN, REQ, CLAIMED, RES] = DIRS;
const EXPIRE_MS = 60000;
const timers = [];

const norm = (p) => path.resolve(p).replace(/[\\/]+$/, '').toLowerCase();
const roots = () => (vscode.workspace.workspaceFolders || []).map((f) => f.uri.fsPath);

function claudeTabs() {
  const out = [];
  for (const g of vscode.window.tabGroups.all) {
    for (const t of g.tabs) {
      if (t.input instanceof vscode.TabInputWebview && /claudeVSCodePanel$/.test(t.input.viewType)) out.push(t);
    }
  }
  return out;
}

// Labels are cut to ~25 characters plus "...". Match if equal, or if the label
// minus the ellipsis (at least 8 characters) starts the title.
function labelMatches(label, title) {
  if (label === title) return true;
  const m = /^(.*?)(\.\.\.|…)$/.exec(label);
  if (!m) return false;
  const stem = m[1].trimEnd();
  return stem.length >= 8 && title.startsWith(stem);
}

function writeJson(file, obj) {
  const tmp = file + '.' + process.pid + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(obj));
  fs.renameSync(tmp, file);
}

function heartbeat() {
  try {
    writeJson(path.join(WIN, process.pid + '.json'), {
      pid: process.pid, roots: roots(), tabs: claudeTabs().map((t) => t.label), ts: Date.now(),
    });
  } catch (e) { /* folder gone or disk busy: next beat retries */ }
}

async function handle(id, req) {
  const result = { id, op: req.op, pid: process.pid, ok: false, ts: Date.now() };
  try {
    if (req.op === 'open') {
      await vscode.commands.executeCommand('claude-vscode.primaryEditor.open', undefined, req.prompt);
      result.ok = true;
    } else if (req.op === 'close') {
      const hits = claudeTabs().filter((t) => labelMatches(t.label, req.title || ''));
      if (hits.length !== 1) {
        result.error = hits.length ? 'ambiguous: ' + hits.length + ' tabs match' : 'no tab matches';
      } else {
        result.ok = true;
        result.label = hits[0].label;
        const tab = hits[0];
        setTimeout(() => { vscode.window.tabGroups.close(tab).then(undefined, () => {}); },
          typeof req.delayMs === 'number' ? req.delayMs : 8000);
      }
    } else {
      result.error = 'unknown op';
    }
  } catch (e) {
    result.error = String(e && e.message || e);
  }
  writeJson(path.join(RES, id + '.json'), result);
}

function poll() {
  let names;
  try { names = fs.readdirSync(REQ).filter((n) => n.endsWith('.json')); } catch (e) { return; }
  const mine = new Set(roots().map(norm));
  for (const name of names) {
    const file = path.join(REQ, name);
    let req;
    try { req = JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) { continue; }
    if (!req || typeof req.ts !== 'number' || Date.now() - req.ts > EXPIRE_MS) {
      try { fs.unlinkSync(file); } catch (e) { /* another window removed it */ }
      continue;
    }
    if (!req.root || !mine.has(norm(req.root))) continue;
    try { fs.renameSync(file, path.join(CLAIMED, name)); } catch (e) { continue; } // another window won
    handle(name.slice(0, -5), req);
  }
}

function activate(context) {
  for (const d of DIRS) fs.mkdirSync(d, { recursive: true });
  heartbeat();
  timers.push(setInterval(heartbeat, 3000), setInterval(poll, 700));
  context.subscriptions.push({ dispose: deactivate });
}

function deactivate() {
  while (timers.length) clearInterval(timers.pop());
  try { fs.unlinkSync(path.join(WIN, process.pid + '.json')); } catch (e) { /* already gone */ }
}

module.exports = { activate, deactivate, labelMatches };
