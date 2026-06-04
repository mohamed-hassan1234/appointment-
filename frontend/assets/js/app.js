const api = {
  token: localStorage.getItem("telemed_token"),
  user: JSON.parse(localStorage.getItem("telemed_user") || "null"),
  headers(json = true) {
    return {
      ...(json ? { "Content-Type": "application/json" } : {}),
      ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
    };
  },
  async request(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: { ...this.headers(options.body instanceof FormData ? false : true), ...(options.headers || {}) },
    });
    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : await response.text();
    if (!response.ok) {
      const error = new Error(payload.message || "Request failed");
      error.payload = payload;
      error.status = response.status;
      throw error;
    }
    return payload;
  },
};

let dashboardState = { appointments: [], payments: [], reports: [], notifications: [], doctors: [], sessions: [] };
let meetingIntervals = [];

function setSession(payload) {
  localStorage.setItem("telemed_token", payload.access_token);
  localStorage.setItem("telemed_user", JSON.stringify(payload.user));
}

function logout() {
  localStorage.removeItem("telemed_token");
  localStorage.removeItem("telemed_user");
  window.location.href = "/login";
}

function toast(message, type = "success") {
  let area = document.querySelector(".toast-area");
  if (!area) {
    area = document.createElement("div");
    area.className = "toast-area";
    document.body.appendChild(area);
  }
  const item = document.createElement("div");
  item.className = `alert alert-${type} shadow-sm mb-2 toast-pop`;
  item.textContent = message;
  area.appendChild(item);
  setTimeout(() => item.remove(), 5200);
}

function openTab(path) {
  if (!path) return;
  window.open(path, "_blank", "noopener");
}

function bindLogin() {
  const form = document.querySelector("#loginForm");
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const payload = await api.request("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      setSession(payload);
      window.location.href = payload.dashboard;
    } catch (error) {
      toast(error.message, "danger");
    }
  });
}

function bindSignup() {
  const form = document.querySelector("#signupForm");
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api.request("/api/auth/patient/signup", {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      toast("Account created. You can sign in now.");
      window.setTimeout(() => (window.location.href = "/login"), 900);
    } catch (error) {
      toast(error.message, "danger");
    }
  });
}

function bindPasswordForms() {
  const forgot = document.querySelector("#forgotForm");
  if (forgot) {
    forgot.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        await api.request("/api/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(new FormData(forgot))),
        });
        toast("Reset instructions sent when the email exists.");
      } catch (error) {
        toast(error.message, "danger");
      }
    });
  }
  const reset = document.querySelector("#resetForm");
  if (reset) {
    const token = new URLSearchParams(location.search).get("token") || "";
    reset.querySelector("[name=token]").value = token;
    reset.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        await api.request("/api/auth/reset-password", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(new FormData(reset))),
        });
        toast("Password updated.");
        window.setTimeout(() => (window.location.href = "/login"), 900);
      } catch (error) {
        toast(error.message, "danger");
      }
    });
  }
}

async function renderDoctors() {
  const grid = document.querySelector("[data-doctor-grid]");
  if (!grid) return;
  const params = new URLSearchParams();
  document.querySelectorAll("[data-doctor-filter]").forEach((input) => {
    if (input.value) params.set(input.name, input.value);
  });
  const payload = await api.request(`/api/doctors?${params}`);
  grid.innerHTML = payload.doctors.map((doctor) => doctorCard(doctor)).join("");
}

function doctorCard(doctor) {
  return `
    <div class="col-md-6 col-xl-4">
      <article class="doctor-card">
        <img class="doctor-avatar mb-3" src="${doctor.profile_image || "https://images.unsplash.com/photo-1537368910025-700350fe46c7?auto=format&fit=crop&w=700&q=80"}" alt="${escapeHtml(doctor.name)}">
        <h3 class="h5 mb-1">${escapeHtml(doctor.name)}</h3>
        <p class="text-muted mb-2">${escapeHtml(doctor.specialty || "General Medicine")} &middot; ${doctor.experience_years} yrs</p>
        <p class="small">${escapeHtml(doctor.qualification || "")}</p>
        <div class="d-flex justify-content-between align-items-center">
          <span class="badge text-bg-success">${escapeHtml(doctor.availability_status)}</span>
          <strong>$${doctor.consultation_fee}</strong>
        </div>
        <button class="btn btn-outline-primary btn-sm mt-3" data-open-tab="/profile/doctor/${doctor.id}"><i class="bi bi-box-arrow-up-right me-2"></i>Open Profile</button>
      </article>
    </div>`;
}

function bindSmartNavigation() {
  const nav = document.querySelector("[data-smart-nav]");
  if (!nav) return;
  const toggle = document.querySelector("[data-sidebar-toggle]");
  toggle?.addEventListener("click", () => nav.classList.toggle("is-open"));
  nav.addEventListener("click", (event) => {
    const link = event.target.closest("a[href^='#']");
    if (!link) return;
    event.preventDefault();
    activateDashboardSection(link.getAttribute("href"));
    nav.classList.remove("is-open");
  });
  const current = location.hash && nav.querySelector(`a[href="${location.hash}"]`);
  activateDashboardSection(current ? current.getAttribute("href") : "#dashboard", true);
  window.addEventListener("popstate", () => {
    const active = location.hash && nav.querySelector(`a[href="${location.hash}"]`);
    activateDashboardSection(active ? active.getAttribute("href") : "#dashboard", true);
  });
}

function activateDashboardSection(hash, replace = false) {
  const target = document.querySelector(hash);
  const sections = document.querySelectorAll("main > [data-nav-section]");
  if (!target || !sections.length) return;
  sections.forEach((section) => {
    section.classList.toggle("dashboard-tab-hidden", section !== target);
    section.classList.toggle("dashboard-tab-active", section === target);
  });
  document.querySelectorAll("[data-smart-nav] .nav-link").forEach((item) => {
    item.classList.toggle("active", item.getAttribute("href") === hash);
  });
  if (replace) {
    history.replaceState(null, "", hash);
  } else {
    history.pushState(null, "", hash);
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function bindNewTabActions(root = document) {
  root.addEventListener("click", async (event) => {
    const tabButton = event.target.closest("[data-open-tab]");
    if (tabButton) {
      openTab(tabButton.dataset.openTab);
      return;
    }
    const joinButton = event.target.closest("[data-join-path]");
    if (joinButton && !joinButton.disabled) {
      openTab(joinButton.dataset.joinPath);
      return;
    }
    const statusButton = event.target.closest("[data-appointment-status]");
    if (statusButton) {
      await changeAppointmentStatus(statusButton.dataset.appointmentId, statusButton.dataset.appointmentStatus);
      return;
    }
    const downloadButton = event.target.closest("[data-download-report]");
    if (downloadButton) {
      await downloadReport(downloadButton.dataset.downloadReport);
    }
  });
}

async function loadDashboard(role) {
  if (!document.querySelector("[data-dashboard]")) return;
  if (!api.token) {
    window.location.href = "/login";
    return;
  }
  document.querySelectorAll("[data-user-name]").forEach((node) => (node.textContent = api.user?.full_name || "User"));
  const baseRequests = [
    api.request("/api/appointments"),
    api.request("/api/payments"),
    api.request("/api/reports"),
    api.request("/api/notifications"),
    api.request("/api/video/sessions").catch(() => ({ sessions: [] })),
  ];
  if (role === "admin") await loadAdmin(baseRequests);
  if (role === "patient") await loadPatient(baseRequests);
  if (role === "doctor") await loadDoctor(baseRequests);
  renderMeetingCards();
  scheduleDashboardRefresh(role);
}

async function loadAdmin(baseRequests) {
  const [analytics, users, doctors, ...base] = await Promise.all([
    api.request("/api/admin/analytics"),
    api.request("/api/admin/users"),
    api.request("/api/admin/doctors"),
    ...baseRequests,
  ]);
  const [appointments, payments, reports, notifications, sessions] = base;
  dashboardState = { appointments: appointments.appointments, payments: payments.payments, reports: reports.reports, notifications: notifications.notifications, doctors: doctors.doctors, sessions: sessions.sessions };
  setMetric("users", analytics.cards.users);
  setMetric("appointments", analytics.cards.appointments);
  setMetric("revenue", `$${analytics.cards.revenue}`);
  setMetric("reports", analytics.cards.reports);
  fillTable("usersTable", users.users, ["full_name", "email", "role", "status"]);
  renderDashboardDoctors(doctors.doctors);
  renderAppointments("admin");
  renderPayments();
  renderReports("admin");
  renderNotifications();
}

async function loadPatient(baseRequests) {
  const [doctors, profile, ...base] = await Promise.all([
    api.request("/api/doctors"),
    api.request("/api/patients/me").catch(() => ({ patient: null })),
    ...baseRequests,
  ]);
  const [appointments, payments, reports, notifications, sessions] = base;
  dashboardState = { appointments: appointments.appointments, payments: payments.payments, reports: reports.reports, notifications: notifications.notifications, doctors: doctors.doctors, sessions: sessions.sessions };
  setMetric("doctors", doctors.doctors.length);
  setMetric("appointments", appointments.appointments.length);
  setMetric("payments", payments.payments.length);
  setMetric("reports", reports.reports.length);
  renderDashboardDoctors(doctors.doctors.slice(0, 3));
  renderProfile(profile.patient);
  renderAppointments("patient");
  renderPayments();
  renderReports("patient");
  renderNotifications();
  const select = document.querySelector("[name=doctor_id]");
  if (select) select.innerHTML = doctors.doctors.map((doctor) => `<option value="${doctor.id}">${escapeHtml(doctor.name)} - ${escapeHtml(doctor.specialty || "General Medicine")}</option>`).join("");
}

async function loadDoctor(baseRequests) {
  const [doctorProfile, ...base] = await Promise.all([
    api.request("/api/doctors/me").catch(() => ({ doctor: null })),
    ...baseRequests,
  ]);
  const [appointments, payments, reports, notifications, sessions] = base;
  dashboardState = { appointments: appointments.appointments, payments: payments.payments, reports: reports.reports, notifications: notifications.notifications, doctors: [], sessions: sessions.sessions };
  setMetric("appointments", appointments.appointments.length);
  setMetric("reports", reports.reports.length);
  setMetric("notifications", notifications.notifications.length);
  renderProfile(doctorProfile.doctor);
  renderAppointments("doctor");
  renderDoctorPatients(appointments.appointments);
  renderPayments();
  renderReports("doctor");
  renderNotifications();
}

function setMetric(key, value) {
  const node = document.querySelector(`[data-metric="${key}"]`);
  if (node) node.textContent = value;
}

function renderDashboardDoctors(doctors) {
  const grid = document.querySelector("[data-dashboard-doctors]");
  if (!grid) return;
  grid.innerHTML = doctors.length ? doctors.map(doctorCard).join("") : `<p class="text-muted mb-0">No doctors available.</p>`;
}

function renderProfile(profile) {
  const target = document.querySelector("[data-profile-summary]");
  if (!target) return;
  if (!profile) {
    target.innerHTML = `<p class="text-muted mb-0">Profile details are available after sign in.</p>`;
    return;
  }
  const user = profile.user || profile;
  target.innerHTML = `
    <div class="detail-grid">
      ${detailItem("Name", user.full_name || profile.name)}
      ${detailItem("Email", user.email || profile.email)}
      ${detailItem("Phone", user.phone || profile.phone || "Not set")}
      ${detailItem("Status", profile.status || profile.availability_status || user.status || "active")}
    </div>`;
}

function renderAppointments(role) {
  const body = document.querySelector("#appointmentsTable tbody");
  if (!body) return;
  const rows = dashboardState.appointments;
  body.innerHTML = rows.length
    ? rows.map((appointment) => appointmentRow(appointment, role)).join("")
    : `<tr><td colspan="5" class="text-muted">No appointments yet</td></tr>`;
}

function appointmentRow(appointment, role) {
  const actions = [
    actionButton("View Appointment", `/appointment/${appointment.id}`, "calendar-event"),
    appointment.meeting_id ? joinAction(appointment) : "",
  ];
  if (role === "doctor" && ["pending", "confirmed"].includes(appointment.status)) {
    actions.push(`<button class="btn btn-success btn-sm" data-appointment-id="${appointment.id}" data-appointment-status="confirmed"><i class="bi bi-check-lg"></i></button>`);
    actions.push(`<button class="btn btn-outline-danger btn-sm" data-appointment-id="${appointment.id}" data-appointment-status="cancelled"><i class="bi bi-x-lg"></i></button>`);
  }
  if (role === "admin") {
    return `
      <tr>
        <td>${escapeHtml(appointment.patient)}</td>
        <td>${escapeHtml(appointment.doctor)}</td>
        <td>${appointment.date} ${appointment.time}</td>
        <td><span class="status-pill status-${appointment.status}">${appointment.status.replace("_", " ")}</span></td>
        <td><div class="table-actions">${actions.join("")}</div></td>
      </tr>`;
  }
  const personCell = role === "patient" ? appointment.doctor : appointment.patient;
  return `
    <tr>
      <td>${escapeHtml(personCell)}</td>
      <td>${appointment.date}</td>
      <td>${appointment.time}</td>
      <td><span class="status-pill status-${appointment.status}">${appointment.status.replace("_", " ")}</span></td>
      <td><div class="table-actions">${actions.join("")}</div></td>
    </tr>`;
}

function renderDoctorPatients(appointments) {
  const target = document.querySelector("#patientsTableWrap");
  if (!target) return;
  const unique = new Map(appointments.map((item) => [item.patient_id, item]));
  target.innerHTML = unique.size
    ? `<table class="table"><thead><tr><th>Patient</th><th>Last appointment</th><th>Actions</th></tr></thead><tbody>${[...unique.values()].map((item) => `<tr><td>${escapeHtml(item.patient)}</td><td>${item.date} ${item.time}</td><td>${actionButton("Open Profile", `/profile/patient/${item.patient_id}`, "person-vcard")}</td></tr>`).join("")}</tbody></table>`
    : `<p class="text-muted mb-0">No assigned patients yet.</p>`;
}

function renderPayments() {
  const body = document.querySelector("#paymentsTable tbody");
  if (!body) return;
  const rows = dashboardState.payments;
  body.innerHTML = rows.length
    ? rows.map((payment) => `
      <tr>
        <td>#${payment.appointment_id}</td>
        <td>${payment.currency} ${payment.amount}</td>
        <td><span class="status-pill status-${payment.status}">${payment.status}</span></td>
        <td>${payment.receipt_number || ""}</td>
        <td>${actionButton("Payment Details", `/payment/${payment.id}`, "receipt")}</td>
      </tr>`).join("")
    : `<tr><td colspan="5" class="text-muted">No payments yet</td></tr>`;
}

function renderReports(role) {
  const body = document.querySelector("#reportsTable tbody");
  if (!body) return;
  const rows = dashboardState.reports;
  body.innerHTML = rows.length
    ? rows.map((report) => {
        const person = role === "patient" ? report.doctor : report.patient;
        return `
          <tr>
            <td>${escapeHtml(report.title)}</td>
            <td>${escapeHtml(person || "")}</td>
            <td>${escapeHtml(report.patient_status || "")}</td>
            <td>${formatDate(report.created_at)}</td>
            <td><div class="table-actions">${actionButton("View Report", `/report/${report.id}`, "file-earmark-medical")}${actionButton("Print Result", `/report/${report.id}?print=1`, "printer")}</div></td>
          </tr>`;
      }).join("")
    : `<tr><td colspan="5" class="text-muted">No reports yet</td></tr>`;
}

function renderNotifications() {
  const list = document.querySelector("#notificationList");
  if (!list) return;
  list.innerHTML = dashboardState.notifications.length
    ? dashboardState.notifications.map((item) => `<li class="list-group-item notification-item"><strong>${escapeHtml(item.title)}</strong><span>${escapeHtml(item.body || item.message || "")}</span></li>`).join("")
    : `<li class="list-group-item text-muted">No notifications</li>`;
}

function renderMeetingCards() {
  const target = document.querySelector("[data-meeting-cards]");
  if (!target) return;
  meetingIntervals.forEach(clearInterval);
  meetingIntervals = [];
  const sessions = dashboardState.sessions;
  target.innerHTML = sessions.length
    ? sessions.map(meetingCard).join("")
    : `<p class="text-muted mb-0">Confirmed consultations will appear here after the doctor accepts the appointment.</p>`;
  sessions.forEach((session) => startCountdown(session.meeting_id, session.seconds_until_start));
}

function meetingCard(session) {
  const appointment = session.appointment || {};
  return `
    <article class="meeting-card">
      <div>
        <span class="status-pill status-${session.status}">${session.status}</span>
        <h3 class="h6 fw-bold mb-1">${escapeHtml(appointment.doctor || appointment.patient || "Video consultation")}</h3>
        <p class="text-muted small mb-0">${appointment.date || ""} ${appointment.time || ""} &middot; ${escapeHtml(session.meeting_id)}</p>
      </div>
      <div class="meeting-card-actions">
        <div class="countdown small" data-countdown-id="${session.meeting_id}">${formatSeconds(session.seconds_until_start || 0)}</div>
        <button class="btn btn-primary btn-sm" data-join-path="/video-call/${session.meeting_id}" ${session.can_join ? "" : "disabled"}><i class="bi bi-camera-video me-2"></i>Join Meeting</button>
      </div>
    </article>`;
}

function joinAction(appointment) {
  const session = dashboardState.sessions.find((item) => item.meeting_id === appointment.meeting_id);
  const canJoin = session?.can_join || appointment.meeting_status === "active" || appointment.meeting_status === "waiting";
  return `<button class="btn btn-primary btn-sm" data-join-path="/video-call/${appointment.meeting_id}" ${canJoin ? "" : "disabled"}><i class="bi bi-camera-video"></i></button>`;
}

function actionButton(label, path, icon) {
  return `<button class="btn btn-outline-primary btn-sm" type="button" data-open-tab="${path}" title="${label}"><i class="bi bi-${icon}"></i></button>`;
}

async function changeAppointmentStatus(appointmentId, status) {
  try {
    await api.request(`/api/appointments/${appointmentId}/status`, {
      method: "PUT",
      body: JSON.stringify({ status }),
    });
    toast(status === "confirmed" ? "Meeting room generated and locked until appointment time." : "Appointment updated.");
    window.setTimeout(() => location.reload(), 700);
  } catch (error) {
    toast(error.message, "danger");
  }
}

function scheduleDashboardRefresh(role) {
  window.setInterval(async () => {
    try {
      const sessions = await api.request("/api/video/sessions");
      dashboardState.sessions = sessions.sessions;
      renderMeetingCards();
      if (role) renderAppointments(role);
    } catch {
      return;
    }
  }, 30000);
}

function bindDashboardForms() {
  bindJsonForm("#appointmentForm", "/api/appointments", "Appointment booked. Complete payment so the doctor can confirm it.");
  bindJsonForm("#paymentForm", "/api/payments", "Payment completed. Your doctor will accept or reject the consultation.");
  bindJsonForm("#complaintForm", "/api/patients/me/complaints", "Complaint recorded.");
  bindJsonForm("#scheduleForm", "/api/doctors/me/schedules", "Schedule saved.");
  bindJsonForm("#reportForm", "/api/reports", "Report created.");
  bindJsonForm("#announcementForm", "/api/notifications/announcements", "Announcement sent.");
}

function bindJsonForm(selector, path, success) {
  const form = document.querySelector(selector);
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api.request(path, {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      toast(success);
      window.setTimeout(() => location.reload(), 900);
    } catch (error) {
      toast(error.message, "danger");
    }
  });
}

async function initDetailPage() {
  const type = document.body.dataset.detailType;
  const id = document.body.dataset.detailId;
  if (!type || !id) return;
  if (!api.token) {
    window.location.href = "/login";
    return;
  }
  const map = {
    appointment: `/api/appointments/${id}`,
    payment: `/api/payments/${id}`,
    report: `/api/reports/${id}`,
    "doctor-profile": `/api/doctors/${id}`,
    "patient-profile": `/api/patients/${id}`,
  };
  try {
    const payload = await api.request(map[type]);
    renderDetail(type, payload);
  } catch (error) {
    toast(error.message, "danger");
    document.querySelector("[data-detail-title]").textContent = "Unable to open record";
  }
}

function renderDetail(type, payload) {
  const data = payload.appointment || payload.payment || payload.report || payload.doctor || payload.patient;
  document.querySelector("[data-detail-kicker]").textContent = type.replace("-", " ");
  document.querySelector("[data-detail-title]").textContent = data.title || data.name || data.patient || data.doctor || `Record #${data.id}`;
  const content = document.querySelector("[data-detail-content]");
  content.innerHTML = Object.entries(flattenDetail(data)).map(([key, value]) => detailItem(labelize(key), value)).join("");
  const actions = document.querySelector("[data-detail-actions]");
  if (type === "report") {
    actions.innerHTML = `<button class="btn btn-primary btn-sm" data-download-report="${data.id}"><i class="bi bi-download me-2"></i>Download PDF</button><button class="btn btn-outline-primary btn-sm" onclick="window.print()"><i class="bi bi-printer me-2"></i>Print Result</button>`;
  } else if (type === "appointment" && data.meeting_id) {
    actions.innerHTML = `<button class="btn btn-primary btn-sm" data-open-tab="/video-call/${data.meeting_id}"><i class="bi bi-camera-video me-2"></i>Join Meeting</button>`;
  }
}

async function downloadReport(reportId) {
  const response = await fetch(`/api/reports/${reportId}/download`, { headers: api.headers(false) });
  if (!response.ok) {
    toast("Unable to download report.", "danger");
    return;
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `report-${reportId}.pdf`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function flattenDetail(data) {
  const result = {};
  Object.entries(data || {}).forEach(([key, value]) => {
    if (value && typeof value === "object") {
      Object.entries(value).forEach(([innerKey, innerValue]) => (result[`${key}_${innerKey}`] = innerValue));
    } else {
      result[key] = value;
    }
  });
  return result;
}

async function initVideoRoom() {
  const meetingId = document.body.dataset.videoRoom;
  if (!meetingId) return;
  if (!api.token) {
    window.location.href = "/login";
    return;
  }
  const room = new VideoRoom(meetingId);
  await room.load();
}

class VideoRoom {
  constructor(meetingId) {
    this.meetingId = meetingId;
    this.localVideo = document.querySelector("#localVideo");
    this.remoteVideo = document.querySelector("#remoteVideo");
    this.joinButton = document.querySelector("[data-join-meeting]");
    this.audioButton = document.querySelector("[data-toggle-audio]");
    this.videoButton = document.querySelector("[data-toggle-video]");
    this.endButton = document.querySelector("[data-end-meeting]");
    this.fullscreenButton = document.querySelector("[data-fullscreen]");
    this.lock = document.querySelector("[data-meeting-lock]");
    this.remoteWaiting = document.querySelector("[data-remote-waiting]");
    this.message = document.querySelector("[data-meeting-message]");
    this.countdown = document.querySelector("[data-countdown]");
    this.status = document.querySelector("[data-call-status]");
    this.chat = document.querySelector("[data-chat-messages]");
    this.session = null;
    this.stream = null;
    this.peer = null;
    this.socket = null;
    this.startedAt = null;
    this.pendingIceCandidates = [];
    this.hasCreatedOffer = false;
    this.hasRemoteStream = false;
  }

  async load() {
    await this.refresh();
    this.joinButton.addEventListener("click", () => this.join());
    this.audioButton.addEventListener("click", () => this.toggleAudio());
    this.videoButton.addEventListener("click", () => this.toggleVideo());
    this.fullscreenButton.addEventListener("click", () => document.documentElement.requestFullscreen?.());
    this.endButton.addEventListener("click", () => this.end());
    this.bindChat();
    window.setInterval(() => this.refresh(), 15000);
  }

  async refresh() {
    try {
      const payload = await api.request(`/api/video/meetings/${this.meetingId}`);
      this.session = payload.session;
      this.renderState();
      if (this.session.can_join && this.session.status === "waiting") {
        toast("Your consultation is starting now. Click Join Meeting.");
        this.playAlert();
      }
    } catch (error) {
      this.message.textContent = error.message;
      this.status.textContent = "Access denied";
    }
  }

  renderState() {
    const appointment = this.session.appointment || {};
    document.querySelector("[data-call-title]").textContent = appointment.doctor || appointment.patient || "Consultation";
    this.status.textContent = `${this.session.status} &middot; ${appointment.date || ""} ${appointment.time || ""}`;
    this.joinButton.disabled = !this.session.can_join;
    this.message.textContent = this.session.can_join ? "Your consultation is ready." : "The meeting opens at the scheduled appointment time.";
    this.countdown.textContent = formatSeconds(this.session.seconds_until_start || 0);
    if (this.session.can_join || this.session.status === "active") this.lock.classList.add("is-ready");
  }

  async join() {
    try {
      const payload = await api.request(`/api/video/meetings/${this.meetingId}/join`, { method: "POST" });
      this.session = payload.session;
      this.stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      this.localVideo.muted = true;
      this.localVideo.srcObject = this.stream;
      this.remoteVideo.srcObject = new MediaStream();
      this.remoteVideo.autoplay = true;
      this.remoteVideo.playsInline = true;
      this.enableControls();
      this.lock.classList.add("is-hidden");
      this.showRemoteWaiting(true);
      this.startedAt = Date.now();
      window.setInterval(() => this.updateTimer(), 1000);
      this.connectSocket();
      await this.loadMessages();
      toast("You joined the consultation room.");
    } catch (error) {
      toast(error.message, error.status === 423 ? "warning" : "danger");
      if (error.payload?.seconds_until_start) this.countdown.textContent = formatSeconds(error.payload.seconds_until_start);
    }
  }

  enableControls() {
    [this.audioButton, this.videoButton, this.endButton, this.fullscreenButton].forEach((button) => (button.disabled = false));
    this.joinButton.disabled = true;
    this.joinButton.innerHTML = `<i class="bi bi-check2-circle me-2"></i>Joined`;
  }

  showRemoteWaiting(show) {
    this.remoteWaiting?.classList.toggle("is-visible", Boolean(show));
  }

  connectSocket() {
    if (!window.io) return;
    this.socket = io();
    this.peer = new RTCPeerConnection({ iceServers: [{ urls: "stun:stun.l.google.com:19302" }] });
    this.stream.getTracks().forEach((track) => this.peer.addTrack(track, this.stream));
    this.peer.ontrack = (event) => {
      if (!this.remoteVideo.srcObject) this.remoteVideo.srcObject = new MediaStream();
      event.streams[0].getTracks().forEach((track) => {
        const alreadyAdded = this.remoteVideo.srcObject.getTracks().some((item) => item.id === track.id);
        if (!alreadyAdded) this.remoteVideo.srcObject.addTrack(track);
      });
      this.hasRemoteStream = true;
      this.showRemoteWaiting(false);
      this.remoteVideo.play().catch(() => {});
    };
    this.peer.onconnectionstatechange = () => {
      if (this.peer.connectionState === "connected") {
        this.status.textContent = "Connected with remote participant";
      }
      if (["failed", "disconnected"].includes(this.peer.connectionState)) {
        this.status.textContent = "Trying to reconnect video...";
      }
    };
    this.peer.onicecandidate = (event) => {
      if (event.candidate) this.socket.emit("webrtc_ice_candidate", { meeting_id: this.meetingId, candidate: event.candidate });
    };
    this.socket.on("meeting_participant_joined", (payload) => {
      if (this.shouldCreateOffer(payload)) this.makeOffer();
    });
    this.socket.on("webrtc_offer", async ({ offer }) => {
      if (api.user?.role === "doctor") return;
      await this.peer.setRemoteDescription(new RTCSessionDescription(offer));
      await this.flushIceCandidates();
      const answer = await this.peer.createAnswer();
      await this.peer.setLocalDescription(answer);
      this.socket.emit("webrtc_answer", { meeting_id: this.meetingId, answer: this.peer.localDescription });
    });
    this.socket.on("webrtc_answer", async ({ answer }) => {
      if (api.user?.role !== "doctor" || this.peer.signalingState !== "have-local-offer") return;
      await this.peer.setRemoteDescription(new RTCSessionDescription(answer));
      await this.flushIceCandidates();
    });
    this.socket.on("webrtc_ice_candidate", async ({ candidate }) => {
      if (!candidate) return;
      if (!this.peer.remoteDescription) {
        this.pendingIceCandidates.push(candidate);
        return;
      }
      try {
        await this.peer.addIceCandidate(new RTCIceCandidate(candidate));
      } catch {
        return;
      }
    });
    this.socket.on("meeting_chat", (message) => this.appendChat(message));
    this.socket.on("meeting_ended", () => toast("Consultation ended.", "warning"));
    this.socket.on("connect", () => {
      this.socket.emit("join_meeting", { meeting_id: this.meetingId, token: api.token }, (payload) => {
        if (this.shouldCreateOffer(payload)) this.makeOffer();
      });
    });
  }

  shouldCreateOffer(payload) {
    return api.user?.role === "doctor" && payload?.participants?.includes("patient") && this.peer?.signalingState === "stable" && !this.hasCreatedOffer;
  }

  async makeOffer() {
    if (!this.peer || this.peer.signalingState !== "stable") return;
    this.hasCreatedOffer = true;
    const offer = await this.peer.createOffer();
    await this.peer.setLocalDescription(offer);
    this.socket.emit("webrtc_offer", { meeting_id: this.meetingId, offer: this.peer.localDescription });
  }

  async flushIceCandidates() {
    while (this.pendingIceCandidates.length) {
      const candidate = this.pendingIceCandidates.shift();
      try {
        await this.peer.addIceCandidate(new RTCIceCandidate(candidate));
      } catch {
        return;
      }
    }
  }

  bindChat() {
    const form = document.querySelector("[data-chat-form]");
    form?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const body = new FormData(form).get("body");
      if (!body || !this.session?.consultation_id) return;
      const payload = await api.request(`/api/video/consultations/${this.session.consultation_id}/messages`, {
        method: "POST",
        body: JSON.stringify({ body }),
      });
      this.appendChat(payload.message);
      this.socket?.emit("meeting_chat", { meeting_id: this.meetingId, ...payload.message });
      form.reset();
    });
    document.querySelector("[data-file-form] input")?.addEventListener("change", async (event) => {
      if (!event.target.files.length || !this.session?.consultation_id) return;
      const body = new FormData();
      body.append("file", event.target.files[0]);
      const payload = await api.request(`/api/video/consultations/${this.session.consultation_id}/files`, { method: "POST", body });
      this.appendChat(payload.message);
    });
  }

  async loadMessages() {
    if (!this.session?.consultation_id) return;
    const payload = await api.request(`/api/video/consultations/${this.session.consultation_id}/messages`);
    this.chat.innerHTML = "";
    payload.messages.forEach((message) => this.appendChat(message));
  }

  appendChat(message) {
    if (!this.chat) return;
    const item = document.createElement("div");
    item.className = "chat-message";
    item.innerHTML = `<strong>${escapeHtml(message.sender || "Participant")}</strong><span>${escapeHtml(message.body || "")}</span>${message.file_name ? `<a href="/${message.file_path}" target="_blank">${escapeHtml(message.file_name)}</a>` : ""}`;
    this.chat.appendChild(item);
    this.chat.scrollTop = this.chat.scrollHeight;
  }

  toggleAudio() {
    this.stream?.getAudioTracks().forEach((track) => (track.enabled = !track.enabled));
  }

  toggleVideo() {
    this.stream?.getVideoTracks().forEach((track) => (track.enabled = !track.enabled));
  }

  async end() {
    await api.request(`/api/video/meetings/${this.meetingId}/end`, { method: "POST" });
    this.stream?.getTracks().forEach((track) => track.stop());
    this.showRemoteWaiting(false);
    toast("Consultation ended. The doctor can now complete the report.");
    this.lock.classList.remove("is-hidden");
  }

  updateTimer() {
    if (!this.startedAt) return;
    document.querySelector("[data-meeting-timer]").textContent = formatSeconds(Math.floor((Date.now() - this.startedAt) / 1000));
  }

  playAlert() {
    try {
      const context = new AudioContext();
      const oscillator = context.createOscillator();
      oscillator.frequency.value = 880;
      oscillator.connect(context.destination);
      oscillator.start();
      setTimeout(() => oscillator.stop(), 180);
    } catch {
      return;
    }
  }
}

function startCountdown(id, seconds) {
  const node = document.querySelector(`[data-countdown-id="${id}"]`);
  if (!node) return;
  let remaining = seconds || 0;
  node.textContent = formatSeconds(remaining);
  const interval = setInterval(() => {
    remaining = Math.max(0, remaining - 1);
    node.textContent = formatSeconds(remaining);
    if (remaining === 0) clearInterval(interval);
  }, 1000);
  meetingIntervals.push(interval);
}

function formatSeconds(total) {
  const hours = String(Math.floor(total / 3600)).padStart(2, "0");
  const minutes = String(Math.floor((total % 3600) / 60)).padStart(2, "0");
  const seconds = String(total % 60).padStart(2, "0");
  return `${hours} : ${minutes} : ${seconds}`;
}

function formatDate(value) {
  return value ? new Date(value).toLocaleDateString() : "";
}

function detailItem(label, value) {
  return `<div class="detail-item"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value ?? "")}</strong></div>`;
}

function labelize(key) {
  return key.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char]));
}

document.addEventListener("DOMContentLoaded", () => {
  bindLogin();
  bindSignup();
  bindPasswordForms();
  bindSmartNavigation();
  bindNewTabActions();
  bindDashboardForms();
  renderDoctors().catch(() => {});
  document.querySelectorAll("[data-doctor-filter]").forEach((input) => input.addEventListener("input", () => renderDoctors().catch(() => {})));
  const role = document.body.dataset.role;
  if (role) loadDashboard(role).catch((error) => toast(error.message, "danger"));
  initDetailPage();
  initVideoRoom();
});
