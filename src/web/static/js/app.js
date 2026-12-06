const state = {
  activeView: "mydesk",
  initialRouted: false,
  workspace: null,
  roles: [],
  overview: null,
  departments: [],
  officers: [],
  records: [],
  tasks: [],
  selectedRecordId: null,
};

const VIEW_META = {
  mydesk: ["My Officer Desk", "Personalized workspace for your assigned cases, department queue, and unit tasks"],
  overview: ["Command Overview", "Unified operational picture across crime investigation, police verification & specialist units"],
  crimes: ["Crime Cases Tracker", "Polymorphic CrimeCase, CyberCrimeCase & MissingPersonCase tracking with SHA-256 chain-of-custody"],
  verifications: ["Police Verification Desk", "Background screening with automated cross-registry suspect matching"],
  tasks: ["Inter-Department Hub", "Cross-unit coordination tickets (Forensics, Cyber Cell, Crime Branch, Verification)"],
  departments: ["Departments & Officers", "Organizational units, caseload metrics, and registered officer login badges"],
  audit: ["Audit & Integrity Chain", "Tamper-evident SHA-256 hash-chained Observer event trail"],
  oop: ["Live OOP Architecture Inspector", "Runtime Python MRO, polymorphism, RBAC policies & design pattern explorer"],
};

const CHART_COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899"];

const OOP_PATTERNS_CATALOG = [
  ["Officer Session Auth", "src/models/people.py • src/web/app.py", "Officer encapsulates PBKDF2-HMAC-SHA256 password verification and maps each badge login to its department & RBAC role."],
  ["Abstraction (ABC)", "src/models/base.py • src/repositories/base_repo.py", "TrackableRecord, Person, BaseRepository, PermissionPolicy, MatchRule & DocumentTemplate enforce clean contracts."],
  ["Inheritance & Polymorphism", "src/models/crime_case.py • verification.py", "CyberCrimeCase, MissingPersonCase, PassportVerification & ArmsLicenseVerification override urgency, SLA & SOP checklists."],
  ["Encapsulation & State Machine", "TrackableRecord.transition_status()", "Private _status & _timeline protected via @property; invalid jumps raise InvalidTransitionError."],
  ["Policy Pattern (RBAC)", "src/patterns/policy.py", "Server-enforced Commissioner, Investigator, Forensics & VerificationOfficer policies restrict actions (HTTP 403)."],
  ["Specification Pattern (Auto-Matcher)", "src/patterns/matcher.py", "SuspectNameMatchRule, PhoneMatchRule & IdNumberMatchRule automatically cross-flag suspects against applicants."],
  ["Template Method Pattern", "src/patterns/document_template.py", "ClearanceCertificateTemplate (PCC) & FIRDossierTemplate render printable official records with verification codes."],
  ["Observer & Hash Chaining", "src/patterns/observer.py • evidence.py", "EventBus emits real-time alerts; Evidence custody & Audit logs are SHA-256 hash-chained against tampering."],
];

async function api(url, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Session expired. Redirecting to login...");
  }
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

function showToast(msg, isError = false) {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.style.borderColor = isError ? "#ef4444" : "#3b82f6";
  toast.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => toast.classList.add("hidden"), 3500);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function statusBadge(status) {
  if (["CLOSED_SOLVED", "APPROVED", "COMPLETED"].includes(status)) return `<span class="badge badge-success">${status}</span>`;
  if (["REJECTED", "CLOSED_UNSOLVED", "BLOCKED"].includes(status)) return `<span class="badge badge-danger">${status}</span>`;
  if (["FORENSICS_PENDING", "CRIMINAL_SCREENING", "FIELD_VERIFICATION"].includes(status)) return `<span class="badge badge-warn">${status}</span>`;
  return `<span class="badge badge-info">${status}</span>`;
}

function slaBadge(sla) {
  if (!sla) return "";
  if (sla.state === "OVERDUE") return `<span class="badge badge-danger">${escapeHtml(sla.label)}</span>`;
  if (sla.state === "AT_RISK") return `<span class="badge badge-warn">${escapeHtml(sla.label)}</span>`;
  if (sla.state === "COMPLETED") return `<span class="badge badge-success">Done</span>`;
  return `<span class="badge badge-info">${escapeHtml(sla.label)}</span>`;
}

function urgencyCell(score) {
  const color = score >= 80 ? "#ef4444" : score >= 55 ? "#f59e0b" : "#10b981";
  return `
    <div class="urgency-bar">
      <div class="urgency-track"><div class="urgency-fill" style="width:${score}%;background:${color}"></div></div>
      <strong>${score}</strong>
    </div>
  `;
}

function officerName(officerId) {
  const found = state.officers.find((o) => o.person_id === officerId);
  return found ? found.full_name : "Unassigned";
}

function deptName(deptId) {
  const found = state.departments.find((d) => d.department_id === deptId);
  return found ? found.code : deptId;
}

function switchView(view) {
  state.activeView = view;
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });
  document.querySelectorAll(".view-panel").forEach((p) => p.classList.remove("active"));
  document.getElementById(`view-${view}`).classList.add("active");
  document.getElementById("viewTitle").textContent = VIEW_META[view][0];
  document.getElementById("viewSubtitle").textContent = VIEW_META[view][1];
}

async function refreshAll() {
  const deptFilter = document.getElementById("globalDeptFilter").value;
  const search = document.getElementById("globalSearch").value.trim();

  const params = new URLSearchParams();
  if (deptFilter) params.set("department_id", deptFilter);
  if (search) params.set("search", search);

  const [workspace, overview, departments, officers, records, tasks] = await Promise.all([
    api("/api/my-workspace"),
    api("/api/overview"),
    api("/api/departments"),
    api("/api/officers"),
    api(`/api/records?${params.toString()}`),
    api(`/api/tasks${deptFilter ? `?department_id=${encodeURIComponent(deptFilter)}` : ""}`),
  ]);

  state.workspace = workspace;
  state.overview = overview;
  state.roles = overview.roles || [];
  state.departments = departments;
  state.officers = officers;
  state.records = records;
  state.tasks = tasks;

  if (!state.initialRouted) {
    state.initialRouted = true;
    if (workspace.officer.role_id === "COMMISSIONER") {
      switchView("overview");
    } else {
      switchView("mydesk");
    }
  }

  renderOfficerIdentity();
  populateSelects();
  renderKPIs();
  renderMyDesk();
  renderCharts();
  renderOverview();
  renderCrimes();
  renderVerifications();
  renderTasks();
  renderDepartments();
  renderAudit();
  await renderOOPInspector();
}

function renderOfficerIdentity() {
  const off = state.workspace.officer;
  const dept = state.workspace.department;
  const policy = state.workspace.policy;

  document.getElementById("currentOfficerName").textContent = off.full_name;
  document.getElementById("currentOfficerBadge").textContent = off.badge_number;
  document.getElementById("currentOfficerDept").textContent = `${off.rank} • ${dept.name}`;
  document.getElementById("currentOfficerRole").textContent = policy.display_name;
  document.getElementById("rolePolicySummary").textContent = policy.summary;
}

function populateSelects() {
  const globalDept = document.getElementById("globalDeptFilter");
  const currentGlobal = globalDept.value;
  globalDept.innerHTML =
    `<option value="">All Departments (Unified)</option>` +
    state.departments.map((d) => `<option value="${d.department_id}">${escapeHtml(d.name)} (${d.code})</option>`).join("");
  globalDept.value = currentGlobal;

  const deptOptions = state.departments
    .map((d) => `<option value="${d.department_id}">${escapeHtml(d.name)} (${d.code})</option>`)
    .join("");

  ["crimeDeptSelect", "verifDeptSelect", "taskFromDeptSelect", "taskToDeptSelect", "officerDeptSelect"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const prev = el.value;
    el.innerHTML = deptOptions;
    if (prev) el.value = prev;
  });

  if (!document.getElementById("verifDeptSelect").value) document.getElementById("verifDeptSelect").value = "DEPT-VERIF";
  if (!document.getElementById("taskToDeptSelect").value) document.getElementById("taskToDeptSelect").value = "DEPT-FORENSIC";

  const recOpts = state.records
    .map((r) => `<option value="${r.record_id}">[${r.record_id}] ${escapeHtml(r.title)}</option>`)
    .join("");

  document.getElementById("taskRecordSelect").innerHTML = recOpts;

  const oopSel = document.getElementById("oopRecordSelect");
  const prevOop = oopSel.value;
  oopSel.innerHTML = recOpts;
  if (prevOop && state.records.some((r) => r.record_id === prevOop)) {
    oopSel.value = prevOop;
  }
}

function renderKPIs() {
  const ws = state.workspace;
  const k = state.overview.kpis;
  const isCmd = ws.officer.role_id === "COMMISSIONER";

  const items = isCmd
    ? [
        ["Open Crime Cases", k.open_crime_cases, `${k.solved_crime_cases} solved total`],
        ["Pending Verifications", k.pending_verifications, `${k.approved_verifications} approved clearances`],
        ["High-Urgency Queue", k.high_urgency_queue, "Score >= 80 requiring priority"],
        ["Flagged Verifications", k.flagged_verifications, "Criminal registry hit / match"],
        ["Inter-Dept Tasks", k.pending_inter_dept_tasks, "Active cross-unit requests"],
        ["Active Officers", k.active_officers, `${state.departments.length} departments connected`],
      ]
    : [
        ["My Assigned Open", ws.stats.my_assigned_open, `${ws.stats.my_assigned_total} total assigned to me`],
        ["My Department Open", ws.stats.dept_open_records, `${ws.department.name}`],
        ["Unit Pending Tasks", ws.stats.dept_pending_tasks, "Incoming / active cross-dept tickets"],
        ["Overdue in Scope", ws.stats.overdue_in_scope, "Past target SLA deadline"],
        ["System High-Urgency", k.high_urgency_queue, "Command-wide critical queue"],
        ["Flagged Verifications", k.flagged_verifications, "Auto-matched criminal hits"],
      ];

  document.getElementById("kpiGrid").innerHTML = items
    .map(
      ([label, val, sub]) => `
      <div class="kpi-card">
        <div class="kpi-label">${label}</div>
        <div class="kpi-value">${val}</div>
        <div class="kpi-sub">${sub}</div>
      </div>`
    )
    .join("");
}

function renderMyDesk() {
  const ws = state.workspace;
  const off = ws.officer;
  const dept = ws.department;
  const policy = ws.policy;

  document.getElementById("myDeskBanner").innerHTML = `
    <div class="workload-top">
      <div>
        <strong>Welcome, ${escapeHtml(off.full_name)}</strong> (${escapeHtml(off.badge_number)})
        <div class="muted-small">${escapeHtml(dept.name)} • ${escapeHtml(off.specialization)}</div>
      </div>
      <span class="badge badge-info">${escapeHtml(policy.display_name)}</span>
    </div>
    <div class="muted-small" style="margin-top:6px;">
      <strong>Active Access Scope:</strong> ${escapeHtml(policy.summary)}
    </div>
  `;

  const assigned = ws.my_assigned_records || [];
  document.getElementById("myAssignedCountBadge").textContent = `${assigned.length} records`;
  document.getElementById("myAssignedBody").innerHTML = assigned.length
    ? assigned
        .map(
          (r) => `
      <tr>
        <td><strong>${r.record_id}</strong><br><span class="muted-small">${r.record_type}</span></td>
        <td><strong>${escapeHtml(r.title)}</strong><br><span class="muted-small">${escapeHtml(r.location || "No location")}</span></td>
        <td>${statusBadge(r.status)}</td>
        <td>${slaBadge(r.sla_status)}</td>
        <td>${urgencyCell(r.urgency_score)}</td>
        <td><button class="btn btn-primary btn-sm" onclick="openDrawer('${r.record_id}')">Open</button></td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="muted">No records are directly assigned to your badge yet.</td></tr>`;

  const deptTasks = ws.department_tasks || [];
  document.getElementById("myDeptTaskBadge").textContent = `${deptTasks.length} tasks`;
  document.getElementById("myDeptTasksList").innerHTML = deptTasks.length
    ? deptTasks
        .map(
          (t) => `
      <div class="workload-item">
        <div class="workload-top">
          <span>${t.task_id}: ${escapeHtml(t.title)}</span>
          ${statusBadge(t.status)}
        </div>
        <div class="muted-small">${deptName(t.from_department_id)} → <strong>${deptName(t.to_department_id)}</strong> • Linked: ${t.record_id}</div>
        <div class="muted-small" style="margin-top:4px;">${escapeHtml(t.instructions)}</div>
        <div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;">
          <button class="btn btn-ghost btn-sm" onclick="openDrawer('${t.record_id}')">View Case</button>
          ${t.allowed_next_statuses
            .map(
              (st) => `<button class="btn btn-primary btn-sm" onclick="advanceTask('${t.task_id}','${st}')">${st}</button>`
            )
            .join("")}
        </div>
      </div>`
        )
        .join("")
    : `<div class="muted-small">No cross-department tasks in your unit's queue.</div>`;

  document.getElementById("myDeptQueueTitle").textContent =
    off.role_id === "COMMISSIONER" ? "All Departments Command Queue" : `${dept.name} — Unit Queue`;

  const deptRecords = ws.department_records || [];
  document.getElementById("myDeptRecordsBody").innerHTML = deptRecords.length
    ? deptRecords
        .map(
          (r) => `
      <tr>
        <td><strong>${r.record_id}</strong><br><span class="muted-small">${r.record_type}</span></td>
        <td><strong>${escapeHtml(r.title)}</strong><br><span class="muted-small">${escapeHtml(r.location || "N/A")}</span></td>
        <td>${escapeHtml(officerName(r.assigned_officer_id))}</td>
        <td>${statusBadge(r.status)}</td>
        <td>${slaBadge(r.sla_status)}</td>
        <td>${urgencyCell(r.urgency_score)}</td>
        <td><button class="btn btn-primary btn-sm" onclick="openDrawer('${r.record_id}')">Manage</button></td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="muted">No records currently in your department.</td></tr>`;
}

function renderCharts() {
  const subBreakdown = state.overview.subclass_breakdown || {};
  const entries = Object.entries(subBreakdown);
  const total = entries.reduce((acc, [, v]) => acc + v, 0) || 1;

  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const segments = entries
    .map(([, val], idx) => {
      const len = (val / total) * circumference;
      const color = CHART_COLORS[idx % CHART_COLORS.length];
      const seg = `<circle cx="70" cy="70" r="${radius}" fill="transparent" stroke="${color}" stroke-width="18" stroke-dasharray="${len} ${circumference - len}" stroke-dashoffset="-${offset}" />`;
      offset += len;
      return seg;
    })
    .join("");

  const legend = entries
    .map(([label, val], idx) => {
      const color = CHART_COLORS[idx % CHART_COLORS.length];
      return `<div class="legend-item"><span><span class="legend-dot" style="background:${color}"></span>${escapeHtml(label)}</span><strong>${val}</strong></div>`;
    })
    .join("");

  document.getElementById("subclassChart").innerHTML = `
    <svg width="140" height="140" viewBox="0 0 140 140" style="transform:rotate(-90deg);">
      <circle cx="70" cy="70" r="${radius}" fill="transparent" stroke="#1e293b" stroke-width="18" />
      ${segments}
    </svg>
    <div class="legend-list">${legend}</div>
  `;

  const sla = state.overview.sla_summary || {};
  const slaBadgeEl = document.getElementById("slaBadgeSummary");
  slaBadgeEl.textContent = `On Track: ${sla.ON_TRACK || 0} • At Risk: ${sla.AT_RISK || 0} • Overdue: ${sla.OVERDUE || 0}`;
  slaBadgeEl.className = `badge ${(sla.OVERDUE || 0) > 0 ? "badge-danger" : "badge-success"}`;

  const workload = state.overview.department_workload || [];
  const maxLoad = Math.max(1, ...workload.map((d) => d.open_records + d.incoming_tasks));
  document.getElementById("deptBarChart").innerHTML =
    `<div style="width:100%">` +
    workload
      .map((d) => {
        const load = d.open_records + d.incoming_tasks;
        const pct = Math.round((load / maxLoad) * 100);
        return `
        <div class="bar-row">
          <span><strong>${escapeHtml(d.code)}</strong></span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <span class="muted-small">${d.open_records}c / ${d.incoming_tasks}t</span>
        </div>`;
      })
      .join("") +
    `</div>`;
}

function renderOverview() {
  const topQueue = state.records.filter((r) => !r.is_closed).slice(0, 8);
  document.getElementById("overviewQueueBody").innerHTML = topQueue.length
    ? topQueue
        .map(
          (r) => `
      <tr>
        <td><strong>${r.record_id}</strong><br><span class="muted-small">${r.record_type}</span></td>
        <td><strong>${escapeHtml(r.title)}</strong><br><span class="muted-small">${escapeHtml(r.location || "No location")}</span></td>
        <td><span class="badge badge-muted">${deptName(r.department_id)}</span></td>
        <td>${statusBadge(r.status)}</td>
        <td>${slaBadge(r.sla_status)}</td>
        <td>${urgencyCell(r.urgency_score)}</td>
        <td><button class="btn btn-primary btn-sm" onclick="openDrawer('${r.record_id}')">Manage</button></td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="muted">No active open records match the current filter.</td></tr>`;

  document.getElementById("deptWorkloadList").innerHTML = state.overview.department_workload
    .map(
      (d) => `
      <div class="workload-item">
        <div class="workload-top">
          <span>${escapeHtml(d.name)} (${d.code})</span>
          <span>${d.open_records} open / ${d.incoming_tasks} tasks</span>
        </div>
        <div class="muted-small">${d.officer_count} officers • ${d.total_records} total assigned records</div>
      </div>`
    )
    .join("");

  const alerts = state.overview.alerts || [];
  document.getElementById("alertsList").innerHTML = alerts.length
    ? alerts
        .map(
          (a) => `
      <div class="alert-item">
        <div class="workload-top">
          <span>${escapeHtml(a.event_type)}</span>
          <span class="muted-small">${a.record_id}</span>
        </div>
        <div class="muted-small">${escapeHtml(a.message)}</div>
      </div>`
        )
        .join("")
    : `<div class="muted-small">No critical escalations recorded yet.</div>`;
}

function renderCrimes() {
  const statusFilter = document.getElementById("crimeStatusFilter").value;
  const prioFilter = document.getElementById("crimePriorityFilter").value;
  const rows = state.records.filter(
    (r) =>
      r.category === "CRIME_CASE" &&
      (!statusFilter || r.status === statusFilter) &&
      (!prioFilter || r.priority === prioFilter)
  );
  document.getElementById("crimeTableBody").innerHTML = rows.length
    ? rows
        .map(
          (r) => `
      <tr>
        <td><strong>${r.record_id}</strong><br><span class="muted-small">${escapeHtml(r.fir_number)}</span></td>
        <td><span class="badge badge-info">${r.record_type}</span><br><strong>${escapeHtml(r.title)}</strong></td>
        <td>${escapeHtml(r.complainant_name)}<br><span class="muted-small">${escapeHtml(r.location)}</span></td>
        <td>${deptName(r.department_id)}</td>
        <td>${escapeHtml(officerName(r.assigned_officer_id))}</td>
        <td>${statusBadge(r.status)}</td>
        <td>${urgencyCell(r.urgency_score)}${slaBadge(r.sla_status)}</td>
        <td><button class="btn btn-primary btn-sm" onclick="openDrawer('${r.record_id}')">Inspect</button></td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="8" class="muted">No crime cases match filters.</td></tr>`;
}

function renderVerifications() {
  const statusFilter = document.getElementById("verifStatusFilter").value;
  const rows = state.records.filter(
    (r) => r.category === "POLICE_VERIFICATION" && (!statusFilter || r.status === statusFilter)
  );
  document.getElementById("verifTableBody").innerHTML = rows.length
    ? rows
        .map(
          (r) => `
      <tr>
        <td><strong>${r.record_id}</strong></td>
        <td><span class="badge badge-info">${r.verification_type}</span><br><strong>${escapeHtml(r.title)}</strong></td>
        <td>${escapeHtml(r.applicant_name)}<br><span class="muted-small">${escapeHtml(r.applicant_id_number)}</span></td>
        <td>
          <span class="badge ${r.identity_verified ? "badge-success" : "badge-muted"}">ID:${r.identity_verified ? "OK" : "WAIT"}</span>
          <span class="badge ${r.address_verified ? "badge-success" : "badge-muted"}">ADDR:${r.address_verified ? "OK" : "WAIT"}</span>
          <span class="badge ${r.criminal_record_hit ? "badge-danger" : "badge-success"}">${r.criminal_record_hit ? "CRIM HIT" : "CLEAR"}</span>
        </td>
        <td>${statusBadge(r.status)}</td>
        <td>${urgencyCell(r.urgency_score)}${slaBadge(r.sla_status)}</td>
        <td><button class="btn btn-accent btn-sm" onclick="openDrawer('${r.record_id}')">Screen</button></td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="muted">No verification requests match filters.</td></tr>`;
}

function renderTasks() {
  document.getElementById("tasksTableBody").innerHTML = state.tasks.length
    ? state.tasks
        .map(
          (t) => `
      <tr>
        <td><strong>${t.task_id}</strong></td>
        <td><button class="btn btn-ghost btn-sm" onclick="openDrawer('${t.record_id}')">${t.record_id}</button></td>
        <td>${deptName(t.from_department_id)} → <strong>${deptName(t.to_department_id)}</strong></td>
        <td><strong>${escapeHtml(t.title)}</strong><br><span class="muted-small">${escapeHtml(t.instructions)}</span></td>
        <td><span class="badge badge-warn">${t.priority}</span></td>
        <td>${statusBadge(t.status)}</td>
        <td>
          ${
            t.allowed_next_statuses.length
              ? t.allowed_next_statuses
                  .map(
                    (st) =>
                      `<button class="btn btn-primary btn-sm" style="margin:2px" onclick="advanceTask('${t.task_id}','${st}')">${st}</button>`
                  )
                  .join("")
              : `<span class="muted-small">${escapeHtml(t.resolution_note || "Done")}</span>`
          }
        </td>
      </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="muted">No inter-department tasks found.</td></tr>`;
}

function renderDepartments() {
  document.getElementById("departmentsCards").innerHTML = state.departments
    .map(
      (d) => `
      <div class="dept-card">
        <div class="workload-top">
          <span>${escapeHtml(d.name)}</span>
          <span class="badge badge-info">${d.code}</span>
        </div>
        <div class="muted-small">${escapeHtml(d.head_title)} • ${escapeHtml(d.contact_ext)}</div>
        <div class="muted-small" style="margin-top:4px">${escapeHtml(d.description)}</div>
      </div>`
    )
    .join("");

  document.getElementById("officersTableBody").innerHTML = state.officers
    .map(
      (o) => `
      <tr>
        <td><strong>${escapeHtml(o.badge_number)}</strong></td>
        <td>${escapeHtml(o.full_name)}<br><span class="muted-small">${escapeHtml(o.rank)}</span></td>
        <td>${deptName(o.department_id)}</td>
        <td><span class="badge badge-warn">${escapeHtml(o.role_id)}</span></td>
      </tr>`
    )
    .join("");
}

function renderAudit() {
  const integrity = state.overview.audit_integrity || {};
  document.getElementById("auditChainBanner").innerHTML = integrity.valid
    ? `<span class="badge badge-success">CHAIN INTACT</span> Checked ${integrity.entries_checked} entries • Head Hash: <span class="mono-chip">${(integrity.head_hash || "").slice(0, 16)}...</span>`
    : `<span class="badge badge-danger">CHAIN WARNING</span> ${escapeHtml(integrity.reason || "")}`;

  const logs = state.overview.recent_audit_logs || [];
  document.getElementById("auditTableBody").innerHTML = logs
    .map(
      (l) => `
      <tr>
        <td class="muted-small">${l.timestamp}</td>
        <td><span class="badge badge-info">${escapeHtml(l.event_type)}</span></td>
        <td><strong>${escapeHtml(l.record_id)}</strong></td>
        <td>${deptName(l.department_id)}</td>
        <td>${escapeHtml(l.message)}</td>
        <td>${escapeHtml(l.actor)}</td>
        <td><span class="mono-chip">${(l.entry_hash || "").slice(0, 12)}...</span></td>
      </tr>`
    )
    .join("");
}

async function renderOOPInspector() {
  document.getElementById("oopPatternsMap").innerHTML = OOP_PATTERNS_CATALOG.map(
    ([title, loc, desc]) => `
    <div class="oop-card">
      <div class="workload-top"><span>${escapeHtml(title)}</span><span class="mono-chip">${escapeHtml(loc)}</span></div>
      <div class="muted-small" style="margin-top:4px">${escapeHtml(desc)}</div>
    </div>`
  ).join("");

  const recordId = document.getElementById("oopRecordSelect").value;
  if (!recordId) return;
  const detail = await api(`/api/records/${recordId}`);
  const m = detail.oop_metadata || {};
  const activePolicy = state.workspace.policy || {};

  document.getElementById("oopInspectorBody").innerHTML = `
    <div class="oop-grid">
      <div class="oop-card">
        <div class="workload-top"><span>Runtime Class</span><span class="badge badge-info">${escapeHtml(m.class_name)}</span></div>
        <div class="muted-small">Module: <span class="mono-chip">${escapeHtml(m.module)}</span></div>
        <div class="muted-small" style="margin-top:6px">Method Resolution Order (MRO):</div>
        <div class="mro-chain">${(m.mro || []).map((c) => `<span class="mono-chip">${escapeHtml(c)}</span>`).join(" → ")}</div>
      </div>

      <div class="oop-card">
        <div class="workload-top"><span>Polymorphic Behavior Output</span><span class="badge badge-success">Live Method Calls</span></div>
        <div class="muted-small" style="margin-top:6px">
          • <code>calculate_urgency_score()</code> → <strong>${m.urgency_score}/100</strong><br>
          • <code>get_sla_hours()</code> → <strong>${m.sla_hours} hours</strong> (${escapeHtml(detail.sla_status?.label || "")})<br>
          • <code>get_required_checklist()</code> → <strong>${m.checklist_count} subclass-specific steps</strong><br>
          • <code>transition_map()[${escapeHtml(detail.status)}]</code> → <strong>${(m.allowed_transitions || []).join(", ") || "TERMINAL"}</strong>
        </div>
      </div>

      <div class="oop-card">
        <div class="workload-top"><span>Session RBAC Policy (${escapeHtml(state.workspace.officer.badge_number)})</span><span class="badge badge-warn">${escapeHtml(activePolicy.role_id || "COMMISSIONER")}</span></div>
        <div class="muted-small" style="margin-top:4px">${escapeHtml(activePolicy.summary || "")}</div>
      </div>
    </div>
  `;
}

window.openDrawer = async function openDrawer(recordId) {
  state.selectedRecordId = recordId;
  const r = await api(`/api/records/${recordId}`);
  document.getElementById("drawerBadge").textContent = `${r.record_type} • ${r.record_id}`;
  document.getElementById("drawerTitle").textContent = r.title;
  document.getElementById("drawerSub").textContent =
    `Dept: ${deptName(r.department_id)} | Urgency: ${r.urgency_score}/100 | ${r.sla_status?.label || ""} | Status: ${r.status}`;
  document.getElementById("drawerPrintLink").href = `/records/${r.record_id}/document`;

  const officerOpts = state.officers
    .map(
      (o) =>
        `<option value="${o.person_id}" ${o.person_id === r.assigned_officer_id ? "selected" : ""}>${escapeHtml(o.full_name)} (${deptName(o.department_id)})</option>`
    )
    .join("");

  const deptOpts = state.departments
    .map(
      (d) =>
        `<option value="${d.department_id}" ${d.department_id === r.department_id ? "selected" : ""}>${escapeHtml(d.name)}</option>`
    )
    .join("");

  const transitionBtns = r.allowed_next_statuses.length
    ? r.allowed_next_statuses
        .map((st) => `<button class="btn btn-primary btn-sm" onclick="changeRecordStatus('${r.record_id}','${st}')">Move → ${st}</button>`)
        .join("")
    : `<span class="badge badge-success">Terminal State Reached</span>`;

  const matches = r.registry_matches || [];
  const matchesHtml = matches.length
    ? `<div class="drawer-section" style="border-color:#ef4444;">
        <h4 style="color:#f87171;">Automated Cross-Registry Matches (${matches.length})</h4>
        ${matches
          .map(
            (m) => `
            <div class="alert-item" style="margin-bottom:6px">
              <div class="workload-top"><span>${escapeHtml(m.rule_name)}</span><span class="badge badge-danger">${m.severity}</span></div>
              <div class="muted-small">${escapeHtml(m.summary)}</div>
            </div>`
          )
          .join("")}
      </div>`
    : "";

  let specializedHtml = "";
  if (r.category === "CRIME_CASE") {
    const evList = (r.evidence_items || [])
      .map(
        (ev) => `
        <div class="workload-item" style="margin-bottom:6px">
          <div class="workload-top">
            <span>${ev.evidence_id}: ${escapeHtml(ev.label)}</span>
            <span class="badge ${ev.integrity_valid ? "badge-success" : "badge-danger"}">${ev.status} • SHA-256 ${ev.integrity_valid ? "OK" : "BROKEN"}</span>
          </div>
          <div class="muted-small">${ev.evidence_type} • ${escapeHtml(ev.storage_location)} • Head: <span class="mono-chip">${(ev.head_hash || "").slice(0, 12)}...</span></div>
          <div style="margin-top:6px;">
            <button class="btn btn-ghost btn-sm" onclick="verifyEvidence('${ev.evidence_id}')">Verify Custody Chain (${ev.custody_log.length} links)</button>
          </div>
        </div>`
      )
      .join("");
    const suspectList = (r.suspects || [])
      .map((s) => `<span class="badge badge-danger" style="margin-right:6px">${escapeHtml(s.name)} (${s.status})</span>`)
      .join("");

    specializedHtml = `
      <div class="drawer-section">
        <h4>Suspects &amp; Persons of Interest</h4>
        <div style="margin-bottom:10px">${suspectList || '<span class="muted-small">No suspects linked yet.</span>'}</div>
        <div class="inline-form">
          <input id="suspectNameInput" placeholder="Suspect full name" style="flex:1">
          <button class="btn btn-danger btn-sm" onclick="addSuspect('${r.record_id}')">+ Link Suspect</button>
        </div>
      </div>
      <div class="drawer-section">
        <h4>Evidence Locker &amp; SHA-256 Chain of Custody (${r.evidence_count})</h4>
        <div>${evList || '<div class="muted-small" style="margin-bottom:8px">No evidence cataloged yet.</div>'}</div>
        <div class="inline-form" style="margin-top:8px">
          <input id="evLabel" placeholder="Evidence description" style="flex:1">
          <select id="evType">
            <option value="PHYSICAL">PHYSICAL</option>
            <option value="DIGITAL">DIGITAL</option>
            <option value="FORENSIC_SAMPLE">FORENSIC_SAMPLE</option>
            <option value="CCTV_FOOTAGE">CCTV_FOOTAGE</option>
            <option value="DOCUMENT">DOCUMENT</option>
          </select>
          <button class="btn btn-primary btn-sm" onclick="addEvidence('${r.record_id}')">+ Log Evidence</button>
        </div>
      </div>`;
  } else {
    specializedHtml = `
      <div class="drawer-section">
        <h4>Verification Screening Controls</h4>
        <div class="muted-small" style="margin-bottom:10px">Applicant: <strong>${escapeHtml(r.applicant_name)}</strong> (${escapeHtml(r.applicant_id_number)})</div>
        <div class="inline-form">
          <button class="btn btn-sm ${r.identity_verified ? "btn-accent" : "btn-ghost"}" onclick="toggleCheck('${r.record_id}', 'identity_verified', ${!r.identity_verified})">
            Identity: ${r.identity_verified ? "VERIFIED" : "PENDING"}
          </button>
          <button class="btn btn-sm ${r.address_verified ? "btn-accent" : "btn-ghost"}" onclick="toggleCheck('${r.record_id}', 'address_verified', ${!r.address_verified})">
            Address: ${r.address_verified ? "VERIFIED" : "PENDING"}
          </button>
          <button class="btn btn-sm ${r.criminal_record_hit ? "btn-danger" : "btn-ghost"}" onclick="toggleCheck('${r.record_id}', 'criminal_record_hit', ${!r.criminal_record_hit})">
            Criminal Hit: ${r.criminal_record_hit ? "FLAGGED" : "CLEAR"}
          </button>
        </div>
      </div>`;
  }

  document.getElementById("drawerBody").innerHTML = `
    ${matchesHtml}
    <div class="drawer-section">
      <h4>Summary &amp; State Machine Transitions</h4>
      <p style="font-size:0.88rem;margin-bottom:10px">${escapeHtml(r.description)}</p>
      <div class="inline-form">${transitionBtns}</div>
    </div>

    <div class="drawer-section">
      <h4>Officer Assignment &amp; Department Transfer</h4>
      <div class="inline-form" style="margin-bottom:8px">
        <select id="drawerOfficerSelect" style="flex:1">${officerOpts}</select>
        <button class="btn btn-primary btn-sm" onclick="assignOfficer('${r.record_id}')">Assign Officer</button>
      </div>
      <div class="inline-form">
        <select id="drawerDeptSelect" style="flex:1">${deptOpts}</select>
        <button class="btn btn-ghost btn-sm" onclick="transferDept('${r.record_id}')">Transfer Dept</button>
      </div>
    </div>

    ${specializedHtml}

    <div class="drawer-section">
      <h4>SOP Checklist (Polymorphic by Subclass)</h4>
      <ul class="checklist">${r.checklist.map((c) => `<li>${escapeHtml(c)}</li>`).join("")}</ul>
    </div>

    <div class="drawer-section">
      <h4>Add Investigation / Verification Note</h4>
      <div class="inline-form">
        <input id="noteInput" placeholder="Enter case update or field observation..." style="flex:1">
        <button class="btn btn-primary btn-sm" onclick="addNote('${r.record_id}')">Save Note</button>
      </div>
    </div>

    <div class="drawer-section">
      <h4>Record Timeline (${r.timeline.length})</h4>
      <div class="timeline-list">
        ${r.timeline
          .slice()
          .reverse()
          .map(
            (ev) => `
          <div class="timeline-item">
            <strong>${escapeHtml(ev.action)}</strong> <span class="muted-small">by ${escapeHtml(ev.actor)} • ${ev.timestamp}</span>
            <div class="muted-small">${escapeHtml(ev.details)}</div>
          </div>`
          )
          .join("")}
      </div>
    </div>
  `;

  document.getElementById("recordDrawer").classList.remove("hidden");
};

function closeDrawer() {
  document.getElementById("recordDrawer").classList.add("hidden");
  state.selectedRecordId = null;
}

window.changeRecordStatus = async function (recordId, status) {
  try {
    await api(`/api/records/${recordId}/status`, { method: "POST", body: JSON.stringify({ status }) });
    showToast(`Record ${recordId} transitioned to ${status}`);
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.assignOfficer = async function (recordId) {
  try {
    const officer_id = document.getElementById("drawerOfficerSelect").value;
    await api(`/api/records/${recordId}/assign`, { method: "POST", body: JSON.stringify({ officer_id }) });
    showToast("Officer assigned");
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.transferDept = async function (recordId) {
  try {
    const department_id = document.getElementById("drawerDeptSelect").value;
    await api(`/api/records/${recordId}/transfer`, {
      method: "POST",
      body: JSON.stringify({ department_id, reason: "Cross-department operational handoff" }),
    });
    showToast(`Transferred to ${department_id}`);
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.addNote = async function (recordId) {
  const note = document.getElementById("noteInput").value.trim();
  if (!note) return;
  try {
    await api(`/api/records/${recordId}/notes`, { method: "POST", body: JSON.stringify({ note }) });
    showToast("Note logged");
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.addSuspect = async function (recordId) {
  const name = document.getElementById("suspectNameInput").value.trim();
  if (!name) return;
  try {
    await api(`/api/records/${recordId}/suspects`, { method: "POST", body: JSON.stringify({ name }) });
    showToast("Suspect linked & cross-registry matcher run");
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.addEvidence = async function (recordId) {
  const label = document.getElementById("evLabel").value.trim();
  const evidence_type = document.getElementById("evType").value;
  if (!label) return;
  try {
    await api(`/api/records/${recordId}/evidence`, {
      method: "POST",
      body: JSON.stringify({ label, evidence_type }),
    });
    showToast("Evidence cataloged with SHA-256 hash");
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.verifyEvidence = async function (evidenceId) {
  try {
    const res = await api(`/api/evidence/${evidenceId}/verify`);
    showToast(`${res.evidence_id}: ${res.reason} (${res.entries_checked} entries)`, !res.valid);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.toggleCheck = async function (recordId, field, value) {
  try {
    await api(`/api/records/${recordId}/checks`, { method: "POST", body: JSON.stringify({ [field]: value }) });
    showToast("Verification check updated");
    await refreshAll();
    await openDrawer(recordId);
  } catch (e) {
    showToast(e.message, true);
  }
};

window.advanceTask = async function (taskId, status) {
  try {
    await api(`/api/tasks/${taskId}/status`, {
      method: "POST",
      body: JSON.stringify({ status, resolution_note: `Marked ${status} via Command Hub` }),
    });
    showToast(`Task ${taskId} -> ${status}`);
    await refreshAll();
  } catch (e) {
    showToast(e.message, true);
  }
};

function setupEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btnSimulateIncident").addEventListener("click", async () => {
    try {
      const res = await api("/api/simulate-incident", { method: "POST" });
      showToast(`Simulated ${res.record.record_id} + Evidence + Forensics Task (${res.auto_matches.length} auto-matches!)`);
      await refreshAll();
      await openDrawer(res.record.record_id);
    } catch (e) {
      showToast(e.message, true);
    }
  });

  document.getElementById("btnVerifyAuditChain").addEventListener("click", async () => {
    try {
      const res = await api("/api/audit/verify");
      showToast(`${res.reason} (${res.entries_checked} entries)`, !res.valid);
      await refreshAll();
    } catch (e) {
      showToast(e.message, true);
    }
  });

  document.getElementById("oopRecordSelect").addEventListener("change", () => {
    renderOOPInspector().catch((err) => showToast(err.message, true));
  });

  document.getElementById("globalDeptFilter").addEventListener("change", refreshAll);
  document.getElementById("globalSearch").addEventListener("input", refreshAll);
  document.getElementById("crimeStatusFilter").addEventListener("change", renderCrimes);
  document.getElementById("crimePriorityFilter").addEventListener("change", renderCrimes);
  document.getElementById("verifStatusFilter").addEventListener("change", renderVerifications);

  document.getElementById("btnCloseDrawer").addEventListener("click", closeDrawer);
  document.getElementById("drawerBackdrop").addEventListener("click", closeDrawer);

  document.getElementById("btnOpenCrimeModal").addEventListener("click", () => {
    document.getElementById("crimeModal").classList.remove("hidden");
  });
  document.getElementById("btnOpenVerifModal").addEventListener("click", () => {
    document.getElementById("verifModal").classList.remove("hidden");
  });
  document.getElementById("btnOpenTaskModal").addEventListener("click", () => {
    document.getElementById("taskModal").classList.remove("hidden");
  });
  document.getElementById("btnOpenOfficerModal").addEventListener("click", () => {
    document.getElementById("officerModal").classList.remove("hidden");
  });

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.closeModal).classList.add("hidden");
    });
  });

  document.getElementById("crimeTypeSelect").addEventListener("change", (e) => {
    const val = e.target.value;
    document.getElementById("cyberFields").classList.toggle("hidden", val !== "CYBER_FRAUD");
    document.getElementById("missingFields").classList.toggle("hidden", val !== "MISSING_PERSON");
    if (val === "CYBER_FRAUD") document.getElementById("crimeDeptSelect").value = "DEPT-CYBER";
    else if (val === "MISSING_PERSON") document.getElementById("crimeDeptSelect").value = "DEPT-MISSING";
    else document.getElementById("crimeDeptSelect").value = "DEPT-CRIME";
  });

  document.getElementById("crimeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    payload.category = "CRIME_CASE";
    try {
      await api("/api/records", { method: "POST", body: JSON.stringify(payload) });
      e.target.reset();
      document.getElementById("crimeModal").classList.add("hidden");
      showToast("Crime case registered successfully");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("verifForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    payload.category = "POLICE_VERIFICATION";
    try {
      await api("/api/records", { method: "POST", body: JSON.stringify(payload) });
      e.target.reset();
      document.getElementById("verifModal").classList.add("hidden");
      showToast("Verification request submitted");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("taskForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      await api("/api/tasks", { method: "POST", body: JSON.stringify(payload) });
      e.target.reset();
      document.getElementById("taskModal").classList.add("hidden");
      showToast("Inter-department request dispatched");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("officerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      await api("/api/officers", { method: "POST", body: JSON.stringify(payload) });
      e.target.reset();
      document.getElementById("officerModal").classList.add("hidden");
      showToast("Officer login account registered! They can now sign in on /login.");
      await refreshAll();
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupEvents();
  refreshAll().catch((err) => showToast(err.message, true));
});
