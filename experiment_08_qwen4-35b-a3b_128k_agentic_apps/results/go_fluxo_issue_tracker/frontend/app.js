/* ═══════════════════════════════════════════════════════════
   Fluxo Issue Tracker — Frontend Application Logic
   ═══════════════════════════════════════════════════════════ */

(() => {
  'use strict';

  // ─── State ──────────────────────────────────────────────
  const state = {
    apiKey: localStorage.getItem('fluxo_api_key') || 'dev-admin-key',
    currentProject: null,
    projects: [],
    issues: [],
    milestones: [],
    webhooks: [],
    activeIssue: null,
    sseController: null,
  };

  // ─── API Helper ─────────────────────────────────────────
  const API_BASE = '';

  async function api(method, path, body = null) {
    const opts = {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': state.apiKey,
      },
    };
    if (body) opts.body = JSON.stringify(body);

    const res = await fetch(`${API_BASE}${path}`, opts);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        msg = err.message || err.error || msg;
      } catch (e) { /* ignore */ }
      throw new Error(msg);
    }
    if (res.status === 204) return null;
    return res.json();
  }

  // ─── Toast Notifications ────────────────────────────────
  function toast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateX(30px)';
      el.style.transition = '0.3s ease';
      setTimeout(() => el.remove(), 300);
    }, 3500);
  }

  // ─── Modal Helpers ──────────────────────────────────────
  function openModal(id) {
    document.getElementById(id).classList.remove('hidden');
  }
  function closeModal(id) {
    document.getElementById(id).classList.add('hidden');
  }

  // Close modals on overlay/close button click
  document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-overlay') || e.target.classList.contains('modal-close')) {
      const modal = e.target.closest('.modal');
      if (modal) modal.classList.add('hidden');
    }
  });

  // ─── Drawer ─────────────────────────────────────────────
  function openDrawer() {
    document.getElementById('issue-drawer').classList.remove('hidden');
  }
  function closeDrawer() {
    document.getElementById('issue-drawer').classList.add('hidden');
    state.activeIssue = null;
  }

  document.getElementById('drawer-close').addEventListener('click', closeDrawer);
  document.querySelector('#issue-drawer .drawer-overlay').addEventListener('click', closeDrawer);

  // ─── Tabs ───────────────────────────────────────────────
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById(`panel-${tab.dataset.tab}`).classList.add('active');

      if (tab.dataset.tab === 'activity') {
        startSSE();
      }
    });
  });

  // ─── API Key Selector ───────────────────────────────────
  const apiKeySelect = document.getElementById('api-key-select');
  apiKeySelect.value = state.apiKey;
  apiKeySelect.addEventListener('change', () => {
    state.apiKey = apiKeySelect.value;
    localStorage.setItem('fluxo_api_key', state.apiKey);
    toast(`Switched to ${state.apiKey}`, 'info');
    loadProjects();
  });

  // ─── Metrics ────────────────────────────────────────────
  async function refreshMetrics() {
    try {
      const data = await api('GET', '/api/v1/metrics');
      document.getElementById('metric-requests-val').textContent = data.total_requests;
      document.getElementById('metric-latency-val').textContent = `${data.avg_latency_ms.toFixed(1)}ms`;
    } catch (e) { /* silent */ }
  }
  setInterval(refreshMetrics, 5000);
  refreshMetrics();

  // ─── Projects ───────────────────────────────────────────
  async function loadProjects() {
    try {
      const data = await api('GET', '/api/v1/projects?limit=100');
      state.projects = data.items || [];
      renderProjects();
      if (state.projects.length > 0 && !state.currentProject) {
        selectProject(state.projects[0].id);
      }
    } catch (e) {
      toast(`Failed to load projects: ${e.message}`, 'error');
    }
  }

  function renderProjects() {
    const list = document.getElementById('project-list');
    list.innerHTML = '';
    state.projects.forEach(p => {
      const li = document.createElement('li');
      li.textContent = `${p.key} — ${p.name}`;
      li.dataset.id = p.id;
      if (state.currentProject && state.currentProject.id === p.id) {
        li.classList.add('active');
      }
      li.addEventListener('click', () => selectProject(p.id));
      list.appendChild(li);
    });
  }

  async function selectProject(id) {
    state.currentProject = state.projects.find(p => p.id === id);
    document.getElementById('project-title').textContent = state.currentProject
      ? `${state.currentProject.key} — ${state.currentProject.name}`
      : 'Select a Project';
    renderProjects();
    await Promise.all([loadIssues(), loadMilestones(), loadWebhooks()]);
  }

  // New Project
  document.getElementById('btn-new-project').addEventListener('click', () => openModal('modal-project'));
  document.getElementById('form-project').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const data = await api('POST', '/api/v1/projects', {
        key: document.getElementById('proj-key').value.toUpperCase(),
        name: document.getElementById('proj-name').value,
        description: document.getElementById('proj-desc').value,
      });
      toast('Project created!', 'success');
      closeModal('modal-project');
      e.target.reset();
      state.projects.push(data.project);
      renderProjects();
      selectProject(data.project.id);
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── Issues ─────────────────────────────────────────────
  async function loadIssues() {
    if (!state.currentProject) return;
    const params = new URLSearchParams();
    const status = document.getElementById('filter-status').value;
    const priority = document.getElementById('filter-priority').value;
    const q = document.getElementById('filter-search').value;
    if (status) params.set('status', status);
    if (priority) params.set('priority', priority);
    if (q) params.set('q', q);
    params.set('limit', '100');

    try {
      const data = await api('GET', `/api/v1/projects/${state.currentProject.id}/issues?${params}`);
      state.issues = data.items || [];
      renderIssues();
    } catch (e) {
      toast(`Failed to load issues: ${e.message}`, 'error');
    }
  }

  function renderIssues() {
    const list = document.getElementById('issues-list');
    if (state.issues.length === 0) {
      list.innerHTML = '<div class="empty-state">No issues found. Create one to get started!</div>';
      return;
    }
    list.innerHTML = '';
    state.issues.forEach(issue => {
      const card = document.createElement('div');
      card.className = 'issue-card';
      card.innerHTML = `
        <span class="issue-status-badge status-${issue.status}"></span>
        <div class="issue-info">
          <div class="issue-title">${escapeHtml(issue.title)}</div>
          <div class="issue-meta">
            <span>${issue.assignee || 'Unassigned'}</span>
            <span>${formatDate(issue.created_at)}</span>
          </div>
        </div>
        <span class="issue-priority priority-${issue.priority}">${issue.priority}</span>
        <select class="issue-status-select" data-issue-id="${issue.id}">
          <option value="open" ${issue.status === 'open' ? 'selected' : ''}>Open</option>
          <option value="in_progress" ${issue.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
          <option value="review" ${issue.status === 'review' ? 'selected' : ''}>Review</option>
          <option value="done" ${issue.status === 'done' ? 'selected' : ''}>Done</option>
        </select>
      `;
      card.addEventListener('click', (e) => {
        if (e.target.classList.contains('issue-status-select')) return;
        showIssueDetail(issue.id);
      });
      list.appendChild(card);
    });

    // Status quick-change handlers
    list.querySelectorAll('.issue-status-select').forEach(sel => {
      sel.addEventListener('change', async (e) => {
        e.stopPropagation();
        const issueId = sel.dataset.issueId;
        const newStatus = sel.value;
        try {
          await api('PATCH', `/api/v1/issues/${issueId}`, { status: newStatus });
          toast(`Issue moved to ${newStatus}`, 'success');
          loadIssues();
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    });
  }

  // Filters
  document.getElementById('filter-status').addEventListener('change', loadIssues);
  document.getElementById('filter-priority').addEventListener('change', loadIssues);
  let searchTimeout;
  document.getElementById('filter-search').addEventListener('input', () => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(loadIssues, 300);
  });

  // New Issue
  document.getElementById('btn-new-issue').addEventListener('click', () => {
    if (!state.currentProject) { toast('Select a project first', 'error'); return; }
    populateMilestoneSelect();
    openModal('modal-issue');
  });

  document.getElementById('form-issue').addEventListener('submit', async (e) => {
    e.preventDefault();
    const milestoneId = document.getElementById('issue-milestone').value || null;
    try {
      await api('POST', `/api/v1/projects/${state.currentProject.id}/issues`, {
        title: document.getElementById('issue-title').value,
        description: document.getElementById('issue-desc').value,
        priority: document.getElementById('issue-priority').value,
        assignee: document.getElementById('issue-assignee').value,
        milestone_id: milestoneId,
      });
      toast('Issue created!', 'success');
      closeModal('modal-issue');
      e.target.reset();
      loadIssues();
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── Issue Detail Drawer ────────────────────────────────
  async function showIssueDetail(issueId) {
    try {
      const data = await api('GET', `/api/v1/issues/${issueId}`);
      state.activeIssue = data.issue;
      renderIssueDetail(data.issue);
      loadComments(issueId);
      openDrawer();
    } catch (e) {
      toast(e.message, 'error');
    }
  }

  function renderIssueDetail(issue) {
    document.getElementById('drawer-title').textContent = issue.title;
    document.getElementById('drawer-issue-info').innerHTML = `
      <div class="drawer-issue-info">
        <div class="info-row"><span class="info-label">Status</span><span class="issue-status-badge status-${issue.status}" style="display:inline-block"></span> ${issue.status}</div>
        <div class="info-row"><span class="info-label">Priority</span><span class="issue-priority priority-${issue.priority}">${issue.priority}</span></div>
        <div class="info-row"><span class="info-label">Assignee</span><span>${issue.assignee || 'Unassigned'}</span></div>
        <div class="info-row"><span class="info-label">Created</span><span>${formatDate(issue.created_at)}</span></div>
        <div class="info-row"><span class="info-label">Updated</span><span>${formatDate(issue.updated_at)}</span></div>
        <div class="info-row"><span class="info-label">Description</span><span>${escapeHtml(issue.description) || '—'}</span></div>
      </div>
    `;
  }

  async function loadComments(issueId) {
    try {
      const data = await api('GET', `/api/v1/issues/${issueId}/comments`);
      const list = document.getElementById('drawer-comments');
      if (!data.comments || data.comments.length === 0) {
        list.innerHTML = '<div class="empty-state" style="padding:12px">No comments yet.</div>';
        return;
      }
      list.innerHTML = data.comments.map(c => `
        <div class="comment-item">
          <div class="comment-author">${escapeHtml(c.author)}</div>
          <div class="comment-body">${escapeHtml(c.body)}</div>
          <div class="comment-time">${formatDate(c.created_at)}</div>
        </div>
      `).join('');
    } catch (e) {
      toast(e.message, 'error');
    }
  }

  document.getElementById('comment-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!state.activeIssue) return;
    const body = document.getElementById('comment-body').value.trim();
    if (!body) return;
    try {
      await api('POST', `/api/v1/issues/${state.activeIssue.id}/comments`, { body });
      document.getElementById('comment-body').value = '';
      loadComments(state.activeIssue.id);
      toast('Comment added', 'success');
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // Delete Issue
  document.getElementById('btn-delete-issue').addEventListener('click', async () => {
    if (!state.activeIssue) return;
    if (!confirm('Delete this issue?')) return;
    try {
      await api('DELETE', `/api/v1/issues/${state.activeIssue.id}`);
      toast('Issue deleted', 'success');
      closeDrawer();
      loadIssues();
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── Milestones ─────────────────────────────────────────
  async function loadMilestones() {
    if (!state.currentProject) return;
    try {
      const data = await api('GET', `/api/v1/projects/${state.currentProject.id}/milestones`);
      state.milestones = data.milestones || [];
      renderMilestones();
    } catch (e) {
      toast(`Failed to load milestones: ${e.message}`, 'error');
    }
  }

  async function renderMilestones() {
    const list = document.getElementById('milestones-list');
    if (state.milestones.length === 0) {
      list.innerHTML = '<div class="empty-state">No milestones yet.</div>';
      return;
    }
    list.innerHTML = '';
    for (const ms of state.milestones) {
      let progress = { total_issues: 0, done_issues: 0, completion_pct: 0 };
      try {
        const pData = await api('GET', `/api/v1/milestones/${ms.id}/progress`);
        progress = pData.progress;
      } catch (e) { /* ignore */ }

      const card = document.createElement('div');
      card.className = 'milestone-card';
      card.innerHTML = `
        <div class="milestone-header">
          <span class="milestone-title">${escapeHtml(ms.title)}</span>
          <span class="milestone-due">${ms.due_date ? 'Due: ' + ms.due_date : 'No due date'}</span>
        </div>
        <div class="progress-bar-container">
          <div class="progress-bar-fill" style="width: ${progress.completion_pct}%"></div>
        </div>
        <div class="progress-text">${progress.done_issues}/${progress.total_issues} issues done (${progress.completion_pct.toFixed(0)}%)</div>
      `;
      list.appendChild(card);
    }
  }

  document.getElementById('btn-new-milestone').addEventListener('click', () => {
    if (!state.currentProject) { toast('Select a project first', 'error'); return; }
    openModal('modal-milestone');
  });

  document.getElementById('form-milestone').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await api('POST', `/api/v1/projects/${state.currentProject.id}/milestones`, {
        title: document.getElementById('milestone-title').value,
        due_date: document.getElementById('milestone-due').value,
      });
      toast('Milestone created!', 'success');
      closeModal('modal-milestone');
      e.target.reset();
      loadMilestones();
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── Webhooks ───────────────────────────────────────────
  async function loadWebhooks() {
    if (!state.currentProject) return;
    try {
      const data = await api('GET', `/api/v1/projects/${state.currentProject.id}/webhooks`);
      state.webhooks = data.webhooks || [];
      renderWebhooks();
    } catch (e) {
      toast(`Failed to load webhooks: ${e.message}`, 'error');
    }
  }

  function renderWebhooks() {
    const list = document.getElementById('webhooks-list');
    if (state.webhooks.length === 0) {
      list.innerHTML = '<div class="empty-state">No webhooks configured.</div>';
      return;
    }
    list.innerHTML = '';
    state.webhooks.forEach(wh => {
      const card = document.createElement('div');
      card.className = 'webhook-card';
      card.innerHTML = `
        <div class="webhook-info">
          <div class="webhook-url">${escapeHtml(wh.url)}</div>
          <div class="webhook-events">Events: ${(wh.events || []).join(', ')}</div>
        </div>
        <span class="webhook-badge">${wh.active ? 'Active' : 'Inactive'}</span>
        <button class="btn btn-sm btn-danger" data-wh-id="${wh.id}" style="margin-left:10px">Delete</button>
      `;
      list.appendChild(card);
    });

    list.querySelectorAll('[data-wh-id]').forEach(btn => {
      btn.addEventListener('click', async () => {
        if (!confirm('Delete this webhook?')) return;
        try {
          await api('DELETE', `/api/v1/webhooks/${btn.dataset.whId}`);
          toast('Webhook deleted', 'success');
          loadWebhooks();
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    });
  }

  document.getElementById('btn-new-webhook').addEventListener('click', () => {
    if (!state.currentProject) { toast('Select a project first', 'error'); return; }
    openModal('modal-webhook');
  });

  document.getElementById('form-webhook').addEventListener('submit', async (e) => {
    e.preventDefault();
    const events = document.getElementById('webhook-events').value.split(',').map(s => s.trim()).filter(Boolean);
    try {
      await api('POST', `/api/v1/projects/${state.currentProject.id}/webhooks`, {
        url: document.getElementById('webhook-url').value,
        secret: document.getElementById('webhook-secret').value,
        events,
      });
      toast('Webhook created!', 'success');
      closeModal('modal-webhook');
      e.target.reset();
      loadWebhooks();
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── Export ─────────────────────────────────────────────
  document.getElementById('btn-export').addEventListener('click', async () => {
    if (!state.currentProject) { toast('Select a project first', 'error'); return; }
    try {
      const data = await api('GET', `/api/v1/projects/${state.currentProject.id}/export?format=json`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${state.currentProject.key}_export.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast('Export downloaded!', 'success');
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  // ─── SSE Activity Feed ──────────────────────────────────
  function startSSE() {
    if (state.sseController) return; // already connected

    const feed = document.getElementById('activity-feed');
    feed.innerHTML = '<div class="empty-state">Listening for events...</div>';

    const controller = new AbortController();
    state.sseController = controller;

    (async () => {
      try {
        const response = await fetch('/api/v1/events', {
          headers: { 'X-API-Key': state.apiKey },
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(`SSE connection failed: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let firstEvent = true;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });

          // Parse SSE lines
          const lines = buffer.split('\n');
          buffer = lines.pop() || ''; // keep incomplete line in buffer

          for (const line of lines) {
            if (line.startsWith('data:')) {
              const raw = line.slice(5).trim();
              if (!raw) continue;
              try {
                const event = JSON.parse(raw);
                if (firstEvent) {
                  feed.innerHTML = '';
                  firstEvent = false;
                }
                addActivityItem(feed, event);
              } catch (e) { /* skip malformed */ }
            }
          }
        }
      } catch (e) {
        if (e.name !== 'AbortError') {
          feed.innerHTML = `<div class="empty-state">Connection lost: ${e.message}. <button class="btn btn-sm" onclick="location.reload()">Retry</button></div>`;
        }
      } finally {
        state.sseController = null;
      }
    })();
  }

  function addActivityItem(feed, event) {
    const item = document.createElement('div');
    item.className = 'activity-item';
    const time = event.timestamp ? new Date(event.timestamp).toLocaleTimeString() : '';
    item.innerHTML = `
      <span class="activity-type">${escapeHtml(event.type || 'event')}</span>
      <span class="activity-actor">by ${escapeHtml(event.actor || 'unknown')}</span>
      <span class="activity-time">${time}</span>
    `;
    feed.insertBefore(item, feed.firstChild);
    // Keep max 50 items
    while (feed.children.length > 50) {
      feed.removeChild(feed.lastChild);
    }
  }

  // ─── Milestone Select Helper ────────────────────────────
  function populateMilestoneSelect() {
    const sel = document.getElementById('issue-milestone');
    sel.innerHTML = '<option value="">None</option>';
    state.milestones.forEach(ms => {
      const opt = document.createElement('option');
      opt.value = ms.id;
      opt.textContent = ms.title;
      sel.appendChild(opt);
    });
  }

  // ─── Utility Functions ──────────────────────────────────
  function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  // ─── Init ───────────────────────────────────────────────
  loadProjects();
})();