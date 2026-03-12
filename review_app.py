"""Flask web app for reviewing candidate Anki cards."""

from __future__ import annotations

import csv
import io

from flask import Flask, jsonify, render_template_string, request, Response

from db import get_approved_cards, get_card_stats, get_pending_cards, init_db, update_card_status

app = Flask(__name__)

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Anki Card Review</title>
<style>
  :root {
    --bg: #0f0f0f;
    --surface: #1a1a1a;
    --surface-hover: #242424;
    --border: #2a2a2a;
    --text: #e8e8e8;
    --text-dim: #888;
    --green: #22c55e;
    --green-bg: rgba(34,197,94,0.12);
    --red: #ef4444;
    --red-bg: rgba(239,68,68,0.12);
    --blue: #3b82f6;
    --blue-bg: rgba(59,130,246,0.12);
    --yellow: #eab308;
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
  }

  .header {
    padding: 24px 32px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .header h1 {
    font-size: 20px;
    font-weight: 600;
    letter-spacing: -0.02em;
  }

  .stats {
    display: flex;
    gap: 24px;
    font-size: 13px;
    color: var(--text-dim);
  }

  .stats span { font-weight: 600; color: var(--text); }
  .stats .approved span { color: var(--green); }
  .stats .rejected span { color: var(--red); }

  .container {
    max-width: 720px;
    margin: 0 auto;
    padding: 32px 24px;
  }

  .empty-state {
    text-align: center;
    padding: 80px 24px;
    color: var(--text-dim);
  }

  .empty-state h2 { font-size: 24px; color: var(--text); margin-bottom: 8px; }
  .empty-state p { font-size: 15px; line-height: 1.5; }

  .progress-bar {
    height: 3px;
    background: var(--border);
    border-radius: 2px;
    margin-bottom: 32px;
    overflow: hidden;
  }

  .progress-fill {
    height: 100%;
    background: var(--green);
    border-radius: 2px;
    transition: width 0.3s ease;
  }

  .card-counter {
    font-size: 13px;
    color: var(--text-dim);
    margin-bottom: 16px;
  }

  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
  }

  .card-section {
    padding: 24px;
  }

  .card-section + .card-section {
    border-top: 1px solid var(--border);
  }

  .card-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--text-dim);
    margin-bottom: 8px;
  }

  .card-text {
    font-size: 16px;
    line-height: 1.6;
  }

  .card-text.back {
    color: var(--green);
  }

  .card-meta {
    padding: 16px 24px;
    background: var(--bg);
    border-top: 1px solid var(--border);
    font-size: 12px;
    color: var(--text-dim);
    display: flex;
    justify-content: space-between;
  }

  .card-tags {
    display: flex;
    gap: 6px;
  }

  .tag {
    background: var(--surface-hover);
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 11px;
  }

  .source-quote {
    font-size: 13px;
    color: var(--text-dim);
    font-style: italic;
    line-height: 1.5;
    border-left: 2px solid var(--border);
    padding-left: 12px;
    margin-top: 4px;
  }

  .edit-area {
    display: none;
    margin-top: 12px;
  }

  .edit-area textarea {
    width: 100%;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text);
    font-family: inherit;
    font-size: 14px;
    line-height: 1.5;
    padding: 12px;
    resize: vertical;
    min-height: 60px;
  }

  .edit-area textarea:focus {
    outline: none;
    border-color: var(--blue);
  }

  .edit-area label {
    font-size: 12px;
    font-weight: 600;
    color: var(--text-dim);
    display: block;
    margin-bottom: 4px;
    margin-top: 12px;
  }

  .edit-area label:first-child { margin-top: 0; }

  .actions {
    display: flex;
    gap: 12px;
    margin-top: 24px;
  }

  .btn {
    flex: 1;
    padding: 12px 20px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--surface);
    color: var(--text);
    font-family: inherit;
    font-size: 14px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.15s ease;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
  }

  .btn:hover { background: var(--surface-hover); }

  .btn-approve { border-color: var(--green); color: var(--green); }
  .btn-approve:hover { background: var(--green-bg); }

  .btn-reject { border-color: var(--red); color: var(--red); }
  .btn-reject:hover { background: var(--red-bg); }

  .btn-edit { border-color: var(--blue); color: var(--blue); }
  .btn-edit:hover { background: var(--blue-bg); }

  .btn-save { background: var(--blue); border-color: var(--blue); color: #fff; }
  .btn-save:hover { opacity: 0.9; }

  .export-bar {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    padding: 16px 32px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    display: flex;
    justify-content: center;
    gap: 12px;
  }

  .btn-export {
    padding: 10px 24px;
    border: 1px solid var(--green);
    border-radius: 8px;
    background: var(--green-bg);
    color: var(--green);
    font-family: inherit;
    font-size: 14px;
    font-weight: 500;
    cursor: pointer;
    text-decoration: none;
  }

  .btn-export:hover { background: var(--green); color: #fff; }

  .keyboard-hint {
    font-size: 11px;
    color: var(--text-dim);
    text-align: center;
    margin-top: 16px;
  }

  kbd {
    background: var(--surface-hover);
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 1px 5px;
    font-family: inherit;
    font-size: 11px;
  }
</style>
</head>
<body>

<div class="header">
  <h1>Anki Card Review</h1>
  <div class="stats">
    <div>Pending: <span id="stat-pending">-</span></div>
    <div class="approved">Approved: <span id="stat-approved">-</span></div>
    <div class="rejected">Rejected: <span id="stat-rejected">-</span></div>
  </div>
</div>

<div class="container">
  <div class="progress-bar"><div class="progress-fill" id="progress"></div></div>
  <div id="card-area"></div>
  <div class="keyboard-hint">
    <kbd>A</kbd> Approve &nbsp; <kbd>R</kbd> Reject &nbsp; <kbd>E</kbd> Edit &nbsp; <kbd>S</kbd> Save edit
  </div>
</div>

<div class="export-bar">
  <a href="/export" class="btn-export" id="export-btn">Export approved cards (TSV)</a>
</div>

<script>
let cards = [];
let currentIdx = 0;
let editing = false;
let totalReviewed = 0;
let totalCards = 0;

async function loadCards() {
  const res = await fetch('/api/cards/pending');
  cards = await res.json();
  totalCards = cards.length + totalReviewed;
  currentIdx = 0;
  renderCard();
  loadStats();
}

async function loadStats() {
  const res = await fetch('/api/stats');
  const s = await res.json();
  document.getElementById('stat-pending').textContent = s.pending;
  document.getElementById('stat-approved').textContent = s.approved + (s.edited || 0);
  document.getElementById('stat-rejected').textContent = s.rejected;
}

function renderCard() {
  const area = document.getElementById('card-area');
  const pct = totalCards > 0 ? ((totalReviewed) / totalCards) * 100 : 0;
  document.getElementById('progress').style.width = pct + '%';

  if (cards.length === 0) {
    area.innerHTML = `
      <div class="empty-state">
        <h2>All caught up!</h2>
        <p>No more cards to review. Export your approved cards below.</p>
      </div>`;
    return;
  }

  const card = cards[currentIdx];
  const tags = card.tags ? card.tags.split('; ').map(t => `<span class="tag">${t}</span>`).join('') : '';

  area.innerHTML = `
    <div class="card-counter">${currentIdx + 1} of ${cards.length} remaining</div>
    <div class="card">
      <div class="card-section">
        <div class="card-label">Front</div>
        <div class="card-text" id="front-text">${esc(card.front)}</div>
      </div>
      <div class="card-section">
        <div class="card-label">Back</div>
        <div class="card-text back" id="back-text">${esc(card.back)}</div>
      </div>
      ${card.source_quote ? `
      <div class="card-section">
        <div class="card-label">Source</div>
        <div class="source-quote">${esc(card.source_quote)}</div>
      </div>` : ''}
      <div class="card-meta">
        <div class="card-tags">${tags}</div>
        <div>${esc(card.conversation_title)}</div>
      </div>
    </div>

    <div class="edit-area" id="edit-area">
      <label>Front</label>
      <textarea id="edit-front">${esc(card.front)}</textarea>
      <label>Back</label>
      <textarea id="edit-back">${esc(card.back)}</textarea>
    </div>

    <div class="actions" id="actions-review">
      <button class="btn btn-approve" onclick="decide('approved')">Approve</button>
      <button class="btn btn-edit" onclick="toggleEdit()">Edit</button>
      <button class="btn btn-reject" onclick="decide('rejected')">Reject</button>
    </div>
    <div class="actions" id="actions-edit" style="display:none">
      <button class="btn btn-save" onclick="saveEdit()">Save &amp; Approve</button>
      <button class="btn" onclick="toggleEdit()">Cancel</button>
    </div>`;

  editing = false;
}

function esc(str) {
  const d = document.createElement('div');
  d.textContent = str || '';
  return d.innerHTML;
}

function toggleEdit() {
  editing = !editing;
  document.getElementById('edit-area').style.display = editing ? 'block' : 'none';
  document.getElementById('actions-review').style.display = editing ? 'none' : 'flex';
  document.getElementById('actions-edit').style.display = editing ? 'flex' : 'none';
  if (editing) document.getElementById('edit-front').focus();
}

async function decide(status) {
  const card = cards[currentIdx];
  await fetch('/api/cards/' + card.id + '/review', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({status})
  });
  totalReviewed++;
  cards.splice(currentIdx, 0);
  cards = cards.filter((_, i) => i !== currentIdx);
  if (currentIdx >= cards.length) currentIdx = 0;
  renderCard();
  loadStats();
}

async function saveEdit() {
  const card = cards[currentIdx];
  const front = document.getElementById('edit-front').value;
  const back = document.getElementById('edit-back').value;
  await fetch('/api/cards/' + card.id + '/review', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({status: 'edited', front, back})
  });
  totalReviewed++;
  cards = cards.filter((_, i) => i !== currentIdx);
  if (currentIdx >= cards.length) currentIdx = 0;
  renderCard();
  loadStats();
}

document.addEventListener('keydown', e => {
  if (e.target.tagName === 'TEXTAREA') return;
  if (e.key === 'a' || e.key === 'A') decide('approved');
  if (e.key === 'r' || e.key === 'R') decide('rejected');
  if (e.key === 'e' || e.key === 'E') toggleEdit();
  if (e.key === 's' || e.key === 'S') { if (editing) saveEdit(); }
});

loadCards();
</script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/cards/pending")
def api_pending():
    init_db()
    return jsonify(get_pending_cards())


@app.route("/api/cards/<int:card_id>/review", methods=["POST"])
def api_review(card_id):
    data = request.json
    status = data.get("status")
    front = data.get("front")
    back = data.get("back")

    if status == "edited" and front and back:
        update_card_status(card_id, status, front=front, back=back)
    else:
        update_card_status(card_id, status)

    return jsonify({"ok": True})


@app.route("/api/stats")
def api_stats():
    init_db()
    return jsonify(get_card_stats())


@app.route("/export")
def export_csv():
    init_db()
    cards = get_approved_cards()
    output = io.StringIO()
    writer = csv.writer(output, delimiter="\t")
    for card in cards:
        writer.writerow([card["front"], card["back"], card["tags"]])

    return Response(
        output.getvalue(),
        mimetype="text/tab-separated-values",
        headers={"Content-Disposition": "attachment; filename=anki_cards.tsv"},
    )


if __name__ == "__main__":
    init_db()
    print("Starting review app at http://localhost:8765")
    app.run(debug=True, port=8765)
