const caseList = document.querySelector("#case-list");
const statusBanner = document.querySelector("#status-banner");
const guidanceOutput = document.querySelector("#guidance-output");
const planOutput = document.querySelector("#plan-output");

const caseTitle = document.querySelector("#case-title");
const caseSubtitle = document.querySelector("#case-subtitle");
const caseNotes = document.querySelector("#case-notes");
const metricOpenTasks = document.querySelector("#metric-open-tasks");
const metricAppointments = document.querySelector("#metric-appointments");
const metricMedications = document.querySelector("#metric-medications");
const metricRiskLevel = document.querySelector("#metric-risk-level");

const caseForm = document.querySelector("#case-form");
const supportForm = document.querySelector("#support-form");
const taskForm = document.querySelector("#task-form");
const appointmentForm = document.querySelector("#appointment-form");
const medicationForm = document.querySelector("#medication-form");
const userForm = document.querySelector("#user-form");

const supportList = document.querySelector("#support-list");
const taskList = document.querySelector("#task-list");
const appointmentList = document.querySelector("#appointment-list");
const medicationList = document.querySelector("#medication-list");
const activityList = document.querySelector("#activity-list");
const userList = document.querySelector("#user-list");

const refreshWorkspaceButton = document.querySelector("#refresh-workspace");
const logoutButton = document.querySelector("#logout");
const exportCaseButton = document.querySelector("#export-case");
const downloadTimelineButton = document.querySelector("#download-timeline");
const downloadPlanButton = document.querySelector("#download-plan");
const runGuidanceButton = document.querySelector("#run-guidance");
const deleteCaseButton = document.querySelector("#delete-case");
const downloadTemplateButton = document.querySelector("#download-template");
const importCasesButton = document.querySelector("#import-cases");
const caseImportFile = document.querySelector("#case-import-file");
const currentUserBadge = document.querySelector("#current-user-badge");
const currentRoleText = document.querySelector("#current-role-text");
const adminPanel = document.querySelector("#admin-panel");
const adminStatus = document.querySelector("#admin-status");
const pageDataset = document.body.dataset;

const state = {
  caseSummaries: [],
  selectedCase: null,
  users: [],
  activity: [],
  session: {
    authRequired: pageDataset.authRequired === "true",
    canWrite: pageDataset.canWrite === "true",
    canManageUsers: pageDataset.canManageUsers === "true",
    csrfToken: pageDataset.csrfToken || "",
    username: pageDataset.currentUser || "",
    role: pageDataset.currentRole || "",
  },
};

function formatErrorDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.join("; ");
  if (detail && Array.isArray(detail.errors)) return detail.errors.join(" | ");
  return "Request failed";
}

async function apiRequest(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && state.session.csrfToken) {
    headers["X-CSRF-Token"] = state.session.csrfToken;
  }
  const response = await fetch(url, { headers, ...options });
  if (response.status === 401) {
    window.location.assign("/login?next=%2F");
    throw new Error("Authentication required");
  }
  if (response.status === 204) return null;
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = typeof payload === "object" && payload !== null ? payload.detail || "Request failed" : payload;
    throw new Error(formatErrorDetail(detail));
  }
  return payload;
}

function setStatus(message, tone = "info") {
  statusBanner.textContent = message;
  statusBanner.dataset.tone = tone;
}

function formatDate(isoString) {
  if (!isoString) return "Not scheduled";
  return new Date(isoString).toLocaleString();
}

function asInputDateTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  const offset = date.getTimezoneOffset();
  const local = new Date(date.getTime() - offset * 60000);
  return local.toISOString().slice(0, 16);
}

function applySessionState() {
  currentUserBadge.textContent = state.session.username || "Open workspace";
  currentRoleText.textContent = state.session.authRequired ? `Signed in as ${state.session.role || "user"}.` : "Local workspace mode.";
  [caseForm, supportForm, taskForm, appointmentForm, medicationForm].forEach((form) => {
    const enabled = state.session.canWrite && (!form.id.includes("case") || true);
    form.classList.toggle("disabled-stack", !enabled);
    form.querySelectorAll("input, select, textarea, button").forEach((field) => {
      field.disabled = !enabled;
    });
  });
  if (adminPanel) adminPanel.hidden = !state.session.canManageUsers;
  if (userForm) {
    userForm.querySelectorAll("input, select, button").forEach((field) => {
      field.disabled = !state.session.canManageUsers;
    });
  }
  if (adminStatus) {
    adminStatus.textContent = state.session.canManageUsers
      ? "Create navigators, caregivers, viewers, and additional admins."
      : "Admin access is required to manage workspace users.";
  }
}

function setCaseDependentFormsEnabled(enabled) {
  const isEnabled = enabled && state.session.canWrite;
  [supportForm, taskForm, appointmentForm, medicationForm].forEach((form) => {
    form.classList.toggle("disabled-stack", !isEnabled);
    form.querySelectorAll("input, select, textarea, button").forEach((field) => {
      field.disabled = !isEnabled;
    });
  });
}

function renderCaseList() {
  if (!state.caseSummaries.length) {
    caseList.className = "project-list empty-state";
    caseList.textContent = "No care cases saved yet. Create one or import your caseload.";
    return;
  }
  caseList.className = "project-list";
  caseList.innerHTML = state.caseSummaries
    .map((careCase) => `
      <button class="project-card ${state.selectedCase && state.selectedCase.id === careCase.id ? "selected" : ""}" data-case-id="${careCase.id}">
        <span class="pill">${careCase.status}</span>
        <strong>${careCase.title}</strong>
        <span class="muted-text">${careCase.care_recipient_name}</span>
        <span class="muted-text">${careCase.open_task_count} open task(s)</span>
        <span class="muted-text">Next visit: ${formatDate(careCase.next_appointment_at)}</span>
      </button>
    `)
    .join("");
  caseList.querySelectorAll("[data-case-id]").forEach((button) => {
    button.addEventListener("click", async () => {
      await loadCase(button.dataset.caseId);
    });
  });
}

function renderCollection(target, items, emptyText) {
  if (!items.length) {
    target.className = "site-list empty-state";
    target.textContent = emptyText;
    return;
  }
  target.className = "site-list";
  target.innerHTML = items.join("");
}

function renderSelectedCase() {
  const careCase = state.selectedCase;
  if (!careCase) {
    caseTitle.textContent = "No care case selected";
    caseSubtitle.textContent = "Create or import a care case to start tracking coordination details.";
    caseNotes.textContent = "Case details will appear here.";
    metricOpenTasks.textContent = "0";
    metricAppointments.textContent = "0";
    metricMedications.textContent = "0";
    metricRiskLevel.textContent = "-";
    renderCollection(supportList, [], "Select a care case to view support contacts.");
    renderCollection(taskList, [], "Tasks will appear here.");
    renderCollection(appointmentList, [], "Appointments will appear here.");
    renderCollection(medicationList, [], "Medications will appear here.");
    guidanceOutput.className = "empty-state";
    guidanceOutput.textContent = "Generate guidance after you add a case and the most important coordination details.";
    planOutput.textContent = "No care plan generated yet.";
    exportCaseButton.disabled = true;
    downloadTimelineButton.disabled = true;
    downloadPlanButton.disabled = true;
    runGuidanceButton.disabled = true;
    deleteCaseButton.disabled = true;
    setCaseDependentFormsEnabled(false);
    return;
  }

  const latestGuidance = careCase.guidance_runs[0] || null;
  caseTitle.textContent = careCase.title;
  caseSubtitle.textContent = `${careCase.care_recipient_name} • ${careCase.care_level.replaceAll("_", " ")} • ${careCase.living_setting.replaceAll("_", " ")}`;
  caseNotes.textContent = careCase.conditions_summary || careCase.notes || "No notes captured yet.";
  metricOpenTasks.textContent = String(careCase.tasks.filter((task) => task.status !== "done").length);
  metricAppointments.textContent = String(careCase.appointments.length);
  metricMedications.textContent = String(careCase.medications.length);
  metricRiskLevel.textContent = latestGuidance ? latestGuidance.risk_level : "Not run";
  exportCaseButton.disabled = false;
  downloadTimelineButton.disabled = false;
  downloadPlanButton.disabled = !latestGuidance;
  runGuidanceButton.disabled = !state.session.canWrite;
  deleteCaseButton.disabled = !state.session.canWrite;
  setCaseDependentFormsEnabled(true);

  renderCollection(
    supportList,
    careCase.support_members.map((member) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${member.name}</strong>${state.session.canWrite ? `<button class="ghost danger small" data-delete-support="${member.id}">Delete</button>` : ""}</div>
        <p class="muted-text">${member.support_role} • ${member.relationship || "support contact"} • ${member.preferred_contact_method}</p>
      </article>`),
    "No support contacts captured yet."
  );
  renderCollection(
    taskList,
    careCase.tasks.map((task) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${task.title}</strong>${state.session.canWrite ? `<button class="ghost danger small" data-delete-task="${task.id}">Delete</button>` : ""}</div>
        <p class="muted-text">${task.priority} • ${task.status} • owner: ${task.owner_name || "Unassigned"} • due: ${formatDate(task.due_at)}</p>
      </article>`),
    "No tasks captured yet."
  );
  renderCollection(
    appointmentList,
    careCase.appointments.map((item) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${item.title}</strong>${state.session.canWrite ? `<button class="ghost danger small" data-delete-appointment="${item.id}">Delete</button>` : ""}</div>
        <p class="muted-text">${item.provider_name || "Provider TBD"} • ${formatDate(item.scheduled_for)} • ${item.status}</p>
      </article>`),
    "No appointments captured yet."
  );
  renderCollection(
    medicationList,
    careCase.medications.map((item) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${item.name}</strong>${state.session.canWrite ? `<button class="ghost danger small" data-delete-medication="${item.id}">Delete</button>` : ""}</div>
        <p class="muted-text">${item.dosage} • ${item.schedule} • refill: ${item.refill_due_date || "Not set"} • risk: ${item.adherence_risk}</p>
      </article>`),
    "No medications captured yet."
  );

  if (!latestGuidance) {
    guidanceOutput.className = "empty-state";
    guidanceOutput.textContent = "No guidance run yet. Generate one after the case details are captured.";
    planOutput.textContent = "No care plan generated yet.";
  } else {
    guidanceOutput.className = "analysis-grid";
    guidanceOutput.innerHTML = `
      <article class="analysis-summary-card">
        <span class="pill">${latestGuidance.risk_level}</span>
        <strong>Guidance generated ${formatDate(latestGuidance.created_at)}</strong>
        <p>${latestGuidance.executive_summary}</p>
        <p class="muted-text">Actions: ${(latestGuidance.recommended_actions || []).join(" | ")}</p>
      </article>
    `;
    planOutput.textContent = latestGuidance.care_plan_markdown;
  }

  document.querySelectorAll("[data-delete-support]").forEach((button) => button.addEventListener("click", () => deleteChild("support-members", button.dataset.deleteSupport)));
  document.querySelectorAll("[data-delete-task]").forEach((button) => button.addEventListener("click", () => deleteChild("tasks", button.dataset.deleteTask)));
  document.querySelectorAll("[data-delete-appointment]").forEach((button) => button.addEventListener("click", () => deleteChild("appointments", button.dataset.deleteAppointment)));
  document.querySelectorAll("[data-delete-medication]").forEach((button) => button.addEventListener("click", () => deleteChild("medications", button.dataset.deleteMedication)));
}

async function deleteChild(kind, id) {
  if (!state.selectedCase) return;
  await apiRequest(`/api/cases/${state.selectedCase.id}/${kind}/${id}`, { method: "DELETE" });
  setStatus("Entry removed.", "success");
  await refreshWorkspace(state.selectedCase.id);
}

function renderUsers() {
  if (!state.session.canManageUsers) return;
  renderCollection(
    userList,
    state.users.map((user) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${user.full_name || user.username}</strong><span class="pill">${user.role}</span></div>
        <p class="muted-text">${user.username} • ${user.is_active ? "active" : "inactive"} • last login: ${formatDate(user.last_login_at)}</p>
      </article>`),
    "No users loaded yet."
  );
}

function renderActivity() {
  renderCollection(
    activityList,
    state.activity.map((item) => `
      <article class="site-result-card">
        <div class="site-result-header"><strong>${item.description}</strong><span class="pill">${item.action}</span></div>
        <p class="muted-text">${formatDate(item.created_at)} • actor: ${item.actor_username}</p>
      </article>`),
    "Activity will appear here."
  );
}

async function loadCase(caseId) {
  state.selectedCase = await apiRequest(`/api/cases/${caseId}`);
  renderCaseList();
  renderSelectedCase();
}

async function loadUsers() {
  if (!state.session.canManageUsers) return;
  state.users = await apiRequest("/api/admin/users");
  renderUsers();
}

async function loadActivity() {
  state.activity = await apiRequest("/api/activity");
  renderActivity();
}

async function refreshWorkspace(selectedCaseId = state.selectedCase?.id || null) {
  state.caseSummaries = await apiRequest("/api/cases");
  renderCaseList();
  if (selectedCaseId) {
    const match = state.caseSummaries.find((item) => item.id === selectedCaseId);
    if (match) {
      await loadCase(selectedCaseId);
    } else {
      state.selectedCase = null;
      renderSelectedCase();
    }
  } else {
    renderSelectedCase();
  }
  await Promise.all([loadUsers(), loadActivity()]);
}

function attachCreateHandler(form, endpoint, buildPayload) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!state.selectedCase && form.id !== "case-form" && form.id !== "user-form") return;
    const payload = buildPayload(new FormData(form));
    const url = form.id === "case-form" || form.id === "user-form" ? endpoint : endpoint(state.selectedCase.id);
    await apiRequest(url, { method: "POST", body: JSON.stringify(payload) });
    form.reset();
    setStatus("Saved successfully.", "success");
    await refreshWorkspace(state.selectedCase?.id || null);
  });
}

attachCreateHandler(caseForm, "/api/cases", (formData) => Object.fromEntries(formData.entries()));
attachCreateHandler(supportForm, (caseId) => `/api/cases/${caseId}/support-members`, (formData) => Object.fromEntries(formData.entries()));
attachCreateHandler(taskForm, (caseId) => `/api/cases/${caseId}/tasks`, (formData) => {
  const payload = Object.fromEntries(formData.entries());
  payload.due_at = payload.due_at ? new Date(payload.due_at).toISOString() : null;
  return payload;
});
attachCreateHandler(appointmentForm, (caseId) => `/api/cases/${caseId}/appointments`, (formData) => {
  const payload = Object.fromEntries(formData.entries());
  payload.scheduled_for = new Date(payload.scheduled_for).toISOString();
  payload.follow_up_required = false;
  payload.follow_up_notes = "";
  return payload;
});
attachCreateHandler(medicationForm, (caseId) => `/api/cases/${caseId}/medications`, (formData) => {
  const payload = Object.fromEntries(formData.entries());
  payload.refill_due_date = payload.refill_due_date || null;
  return payload;
});

if (userForm) {
  attachCreateHandler(userForm, "/api/admin/users", (formData) => {
    const payload = Object.fromEntries(formData.entries());
    payload.is_active = true;
    return payload;
  });
}

refreshWorkspaceButton.addEventListener("click", async () => {
  setStatus("Refreshing workspace...", "info");
  await refreshWorkspace(state.selectedCase?.id || null);
  setStatus("Workspace refreshed.", "success");
});

if (logoutButton) {
  logoutButton.addEventListener("click", async () => {
    await apiRequest("/api/session/logout", { method: "POST" });
    window.location.assign("/login");
  });
}

runGuidanceButton.addEventListener("click", async () => {
  if (!state.selectedCase) return;
  await apiRequest(`/api/cases/${state.selectedCase.id}/guidance`, { method: "POST" });
  setStatus("Guidance generated.", "success");
  await refreshWorkspace(state.selectedCase.id);
});

deleteCaseButton.addEventListener("click", async () => {
  if (!state.selectedCase || !window.confirm("Delete this care case?")) return;
  await apiRequest(`/api/cases/${state.selectedCase.id}`, { method: "DELETE" });
  state.selectedCase = null;
  setStatus("Care case deleted.", "success");
  await refreshWorkspace();
});

exportCaseButton.addEventListener("click", () => {
  if (state.selectedCase) window.open(`/api/cases/${state.selectedCase.id}/export`, "_blank");
});
downloadTimelineButton.addEventListener("click", () => {
  if (state.selectedCase) window.location.assign(`/api/cases/${state.selectedCase.id}/timeline.csv`);
});
downloadPlanButton.addEventListener("click", () => {
  if (state.selectedCase) window.location.assign(`/api/cases/${state.selectedCase.id}/guidance/latest.md`);
});
downloadTemplateButton.addEventListener("click", () => {
  window.location.assign("/api/reference/case-template.csv");
});
importCasesButton.addEventListener("click", async () => {
  const file = caseImportFile.files?.[0];
  if (!file) {
    setStatus("Choose a CSV file first.", "error");
    return;
  }
  const csvContent = await file.text();
  await apiRequest("/api/cases/import-csv", { method: "POST", body: JSON.stringify({ csv_content: csvContent }) });
  caseImportFile.value = "";
  setStatus("Care cases imported.", "success");
  await refreshWorkspace();
});

applySessionState();
refreshWorkspace().catch((error) => setStatus(error.message, "error"));
