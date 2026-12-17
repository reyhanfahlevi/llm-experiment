// ─── State ────────────────────────────────────────────────────────────────────
const API_BASE = '';
let apiKey = localStorage.getItem('fluxo_api_key') || 'dev-admin-key';
let selectedProjectId = null;
let selectedIssueId = null;
let sseController = null;

// ─── DOM refs ─────────────────────────────────────────────────────────────────
const $ = (sel) => document.querySelector(sel);
const apiKeySelect = $('#api-key-select');
const projectList = $('#project-list');
const projectDetail = $('#project-detail');
const noProjectSelected = $('#no-project-selected');
const projectTitle = $('#project-title');
const projectDesc = $('#project-desc');
const issueList = $('#issue-list');
const activityFeed = $('#activity-feed');

const modalProject = $('#modal-project');
const modalIssue = $('#modal-issue');
const modalIssueDetail = $('#modal-issue-detail');

// ─── API Helper ───────────────────────────────────────────────────────────────
async function api(method, path, body) {
  const opts = {
    method,
    headers: { 'X-API-Key': apiKey, 'Content-Type': 'application/json' },
  };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(API_BASE + path, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ message: res.statusText }));
    throw new Error(err.message || err.error || 'Request failed');
  }
  return res.json();
}

// ─── API Key ──────────────────────────────────────────────────────────────────
apiKeySelect.value = apiKey;
apiKeySelect.addEventListener('change', () => {
  apiKey = apiKeySelect.value;
  localStorage.setItem('fluxo_api_key', apiKey);
  loadProjects();
  connectSSE();
});

// ─── Projects ─────────────────────────────────────────────────────────────────
async function loadProjects() {
  try {
    const data = await api('GET', '/api/v1/projects?limit=100');
    renderProjects(data.items || []);
  } catch (e) {
    console.error('Failed to load projects:', e);
  }
}

function renderProjects(projects) {
  projectList.innerHTML = '';
  projects.forEach((p) => {
    const li = document.createElement('li');
    li.className = p.id === selectedProjectId ? 'active' : '';
    li.innerHTML = `<span class="proj-key">${esc(p.key)}</span><div class="proj-name">${esc(p.name)}</div>`;
    li.addEventListener('click', () => selectProject(p));
    projectList.appendChild(li);
  });
}

async function selectProject(project) {
  selectedProjectId = project.id;
  selectedIssueId = null;
  projectTitle.textContent = `${project.key} — ${project.name}`;
  projectDesc.textContent = project.description || '';
  projectDetail.classList.remove('hidden');
  noProjectSelected.classList.add('hidden');
  // Highlight in sidebar
  projectList.querySelectorAll('li').forEach((li) => li.classList.remove('active'));
  const idx = projectList.querySelectorAll('li');
  // Re-render to get active state
  await loadProjects();
  await loadIssues();
}

// Create Project
$('#btn-new-project').addEventListener('click', () => modalProject.classList.remove('hidden'));
$('#cancel-project').addEventListener('click', () => modalProject.classList.add('hidden'));
$('#form-project').addEventListener('submit', async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  try {
    const data = await api('POST', '/api/v1/projects', {
      key: fd.get('key'),
      name: fd.get('name'),
      description: fd.get('description'),
    });
    modalProject.classList.add('hidden');
    e.target.reset();
    await loadProjects();
    selectProject(data.project);
  } catch (err) {
    alert(err.message);
  }
});

// Delete Project
$('#btn-delete-project').addEventListener('click', async () => {
  if (!confirm('Delete this project and all its issues?')) return;
  try {
    await api('DELETE', `/api/v1/projects/${selectedProjectId}`);
    selectedProjectId = null;
    projectDetail.classList.add('hidden');
    noProjectSelected.classList.remove('hidden');
    await loadProjects();
  } catch (err) {
    alert(err.message);
  }
});

// ─── Issues ───────────────────────────────────────────────────────────────────
async function loadIssues() {
  if (!selectedProjectId) return;
  const status = $('#filter-status').value;
  const priority = $('#filter-priority').value;
  const q = $('#filter-search').value;
  let url = `/api/v1/projects/${selectedProjectId}/issues?limit=100`;
  if (status) url += `&status=${status}`;
  if (priority) url += `&priority=${priority}`;
  if (q) url += `&q=${encodeURIComponent(q)}`;
  try {
    const data = await api('GET', url);
    renderIssues(data.items || []);
  } catch (e) {
    console.error('Failed to load issues:', e);
  }
}

function renderIssues(issues) {
  issueList.innerHTML = '';
  if (issues.length === 0) {
    issueList.innerHTML = '<p class="muted">No issues found.</p>';
    return;
  }
  issues.forEach((issue) => {
    const card = document.createElement('div');
    card.className = 'issue-card';
    card.innerHTML = `
      <span class="issue-title">${esc(issue.title)}</span>
      <div class="issue-meta">
        <span class="badge badge-${issue.status}">${statusLabel(issue.status)}</span>
        <span class="badge badge-${issue.priority}">${issue.priority}</span>
      </div>`;
    card.addEventListener('click', () => openIssueDetail(issue));
    issueList.appendChild(card);
  });
}

// Filters
$('#filter-status').addEventListener('change', loadIssues);
$('#filter-priority').addEventListener('change', loadIssues);
$('#filter-search').addEventListener('input', debounce(loadIssues, 300));

// Create Issue
$('#btn-new-issue').addEventListener('click', () => modalIssue.classList.remove('hidden'));
$('#cancel-issue').addEventListener('click', () => modalIssue.classList.add('hidden'));
$('#form-issue').addEventListener('submit', async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const labels = fd.get('labels') ? fd.get('labels').split(',').map(s => s.trim()).filter(Boolean) : [];
  try {
    await api('POST', `/api/v1/projects/${selectedProjectId}/issues`, {
      title: fd.get('title'),
      description: fd.get('description'),
      priority: fd.get('priority'),
      assignee: fd.get('assignee'),
      labels,
    });
    modalIssue.classList.add('hidden');
    e.target.reset();
    await loadIssues();
  } catch (err) {
    alert(err.message);
  }
});

// ─── Issue Detail & Comments ──────────────────────────────────────────────────
async function openIssueDetail(issue) {
  selectedIssueId = issue.id;
  $('#detail-title').textContent = issue.title;
  $('#detail-desc').textContent = issue.description || '';
  $('#detail-status').className = `badge badge-${issue.status}`;
  $('#detail-status').textContent = statusLabel(issue.status);
  $('#detail-priority').className = `badge badge-${issue.priority}`;
  $('#detail-priority').textContent = issue.priority;
  $('#detail-assignee').textContent = issue.assignee ? `Assignee: ${issue.assignee}` : '';
  $('#detail-status-select').value = issue.status;
  modalIssueDetail.classList.remove('hidden');
  await loadComments(issue.id);
}

$('#close-detail').addEventListener('click', () => modalIssueDetail.classList.add('hidden'));

// Update status
$('#btn-update-status').addEventListener('click', async () => {
  const newStatus = $('#detail-status-select').value;
  try {
    const data = await api('PATCH', `/api/v1/issues/${selectedIssueId}`, { status: newStatus });
    $('#detail-status').className = `badge badge-${data.issue.status}`;
    $('#detail-status').textContent = statusLabel(data.issue.status);
    await loadIssues();
  } catch (err) {
    alert(err.message);
  }
});

// Delete issue
$('#btn-delete-issue').addEventListener('click', async () => {
  if (!confirm('Delete this issue?')) return;
  try {
    await api('DELETE', `/api/v1/issues/${selectedIssueId}`);
    modalIssueDetail.classList.add('hidden');
    await loadIssues();
  } catch (err) {
    alert(err.message);
  }
});

// Comments
async function loadComments(issueId) {
  try {
    const data = await api('GET', `/api/v1/issues/${issueId}/comments`);
    renderComments(data.items || []);
  } catch (e) {
    console.error('Failed to load comments:', e);
  }
}

function renderComments(comments) {
  const list = $('#comments-list');
  if (comments.length === 0) {
    list.innerHTML = '<p class="muted">No comments yet.</p>';
    return;
  }
  list.innerHTML = comments.map(c => `
    <div class="comment-item">
      <span class="comment-author">${esc(c.author)}</span>
      <span class="comment-time">${formatTime(c.created_at)}</span>
      <div>${esc(c.body)}</div>
    </div>`).join('');
}

$('#form-comment').addEventListener('submit', async (e) => {
  e.preventDefault();
  const body = e.target.querySelector('[name=body]').value.trim();
  if (!body) return;
  try {
    await api('POST', `/api/v1/issues/${selectedIssueId}/comments`, { body });
    e.target.reset();
    await loadComments(selectedIssueId);
  } catch (err) {
    alert(err.message);
  }
});

// ─── SSE Activity Feed ────────────────────────────────────────────────────────
function connectSSE() {
  if (sseController) sseController.abort();
  sseController = new AbortController();

  const connect = async () => {
    try {
      const res = await fetch('/api/v1/events', {
        headers: { 'X-API-Key': apiKey },
        signal: sseController.signal,
      });

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // Parse SSE frames
        const parts = buffer.split('\n\n');
        buffer = parts.pop(); // keep incomplete frame in buffer

        for (const frame of parts) {
          let eventType = '';
          let data = '';
          for (const line of frame.split('\n')) {
            if (line.startsWith('event:')) eventType = line.slice(6).trim();
            else if (line.startsWith('data:')) data += line.slice(5).trim();
          }
          if (data) {
            try {
              const event = JSON.parse(data);
              addActivityEvent(event);
            } catch (e) { /* ignore parse errors */ }
          }
        }
      }
    } catch (e) {
      if (e.name === 'AbortError') return;
      // Reconnect after 3s
      setTimeout(connect, 3000);
    }
  };

  connect();
}

function addActivityEvent(event) {
  const div = document.createElement('div');
  div.className = 'activity-item';
  const typeMap = {
    'project.created': '📁 Project Created',
    'project.deleted': '🗑️ Project Deleted',
    'issue.created': '📝 Issue Created',
    'issue.updated': '✏️ Issue Updated',
    'issue.deleted': '🗑️ Issue Deleted',
    'comment.created': '💬 Comment Added',
  };
  const label = typeMap[event.type] || event.type;
  div.innerHTML = `
    <div><span class="activity-type">${esc(label)}</span></div>
    <div>${esc(event.data || '')}</div>
    <div><span class="activity-actor">by ${esc(event.actor)}</span> <span class="activity-time">${formatTime(event.timestamp)}</span></div>`;
  activityFeed.prepend(div);
  // Keep max 50 items
  while (activityFeed.children.length > 50) {
    activityFeed.removeChild(activityFeed.lastChild);
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function esc(str) {
  const el = document.createElement('span');
  el.textContent = str || '';
  return el.innerHTML;
}

function statusLabel(s) {
  const map = { open: 'Open', in_progress: 'In Progress', review: 'Review', done: 'Done' };
  return map[s] || s;
}

function formatTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

// ─── Init ─────────────────────────────────────────────────────────────────────
loadProjects();
connectSSE();