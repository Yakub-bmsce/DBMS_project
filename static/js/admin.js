/**
 * Admin Dashboard interactions: event CRUD, student directory, registrations log, and analytics.
 */

document.addEventListener("DOMContentLoaded", () => {
    const modal = document.getElementById("eventModal");
    const modalTitle = document.getElementById("eventModalTitle");
    const eventForm = document.getElementById("eventForm");
    const eventIdField = document.getElementById("eventIdField");

    const openCreateBtn = document.getElementById("openCreateEventBtn");
    const uploadCsvBtn = document.getElementById("uploadCsvEventsBtn");
    const csvFileInput = document.getElementById("csvEventFileInput");
    const closeModalBtn = document.getElementById("closeEventModalBtn");
    const cancelModalBtn = document.getElementById("cancelEventModalBtn");

    const regEventFilter = document.getElementById("regEventFilter");
    const regStatusFilter = document.getElementById("regStatusFilter");

    let eventsCache = [];
    let chartInstances = {};

    function renderChart(key, canvasId, config) {
        if (typeof window.Chart === "undefined") return;
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;
        if (chartInstances[key]) {
            chartInstances[key].destroy();
        }
        chartInstances[key] = new window.Chart(canvas, config);
    }

    function openModal(eventData = null) {
        if (eventData) {
            modalTitle.textContent = "Edit Event";
            eventIdField.value = eventData.event_id;
            document.getElementById("eventTitle").value = eventData.title;
            document.getElementById("eventCategory").value = eventData.category;
            document.getElementById("eventCapacity").value = eventData.capacity;
            document.getElementById("eventDate").value = eventData.event_date;
            document.getElementById("eventTime").value = eventData.event_time;
            document.getElementById("eventVenue").value = eventData.venue;
            document.getElementById("eventDeadline").value = eventData.registration_deadline || eventData.event_date;
            document.getElementById("eventDescription").value = eventData.description;
        } else {
            modalTitle.textContent = "Add New Event";
            eventForm.reset();
            eventIdField.value = "";
        }
        modal.classList.remove("hidden");
    }

    function closeModal() {
        modal.classList.add("hidden");
    }

    openCreateBtn.addEventListener("click", () => openModal(null));
    uploadCsvBtn.addEventListener("click", () => csvFileInput.click());
    csvFileInput.addEventListener("change", async () => {
        const file = csvFileInput.files[0];
        if (!file) return;
        const formData = new FormData();
        formData.append("file", file);
        try {
            const response = await fetch("/api/admin/events/upload", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "CSV upload failed.");
            }
            showToast(data.message, "success");
            await refreshAll();
        } catch (err) {
            showToast(err.message, "error");
        } finally {
            csvFileInput.value = "";
        }
    });
    closeModalBtn.addEventListener("click", closeModal);
    cancelModalBtn.addEventListener("click", closeModal);
    modal.addEventListener("click", (e) => {
        if (e.target === modal) closeModal();
    });

    eventForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const eventId = eventIdField.value;
        const payload = {
            title: document.getElementById("eventTitle").value,
            category: document.getElementById("eventCategory").value,
            capacity: Number(document.getElementById("eventCapacity").value),
            event_date: document.getElementById("eventDate").value,
            event_time: document.getElementById("eventTime").value,
            venue: document.getElementById("eventVenue").value,
            registration_deadline: document.getElementById("eventDeadline").value,
            description: document.getElementById("eventDescription").value,
        };

        try {
            if (eventId) {
                const res = await apiFetch(`/api/admin/events/${eventId}`, {
                    method: "PUT",
                    body: JSON.stringify(payload),
                });
                showToast(res.message, "success");
            } else {
                const res = await apiFetch("/api/admin/events", {
                    method: "POST",
                    body: JSON.stringify(payload),
                });
                showToast(res.message, "success");
            }
            closeModal();
            await refreshAll();
        } catch (err) {
            showToast(err.message, "error");
        }
    });

    async function loadAnalytics() {
        try {
            const data = await apiFetch("/api/admin/analytics");
            const s = data.summary;

            document.getElementById("kpiTotalEvents").textContent = s.total_events;
            document.getElementById("kpiCapacityRange").textContent =
                `Cap Min/Max: ${s.min_event_capacity} / ${s.max_event_capacity}`;
            document.getElementById("kpiTotalStudents").textContent = s.total_students;
            document.getElementById("kpiTopDept").textContent = `Top Dept: ${s.top_department}`;
            document.getElementById("kpiTotalConfirmed").textContent = s.total_confirmed_registrations;
            document.getElementById("kpiCancelledCount").textContent =
                `Cancelled: ${s.total_cancelled_registrations}`;
            document.getElementById("kpiOccupancy").textContent = `${s.overall_occupancy_percent}%`;
            document.getElementById("kpiAvgPerEvent").textContent =
                `Avg / Event: ${s.avg_registrations_per_event}`;

            const events = data.events_breakdown || [];
            const depts = data.department_participation || [];
            const cats = data.category_breakdown || [];

            // Chart 1: Event Registrations vs Remaining Seats
            renderChart("events", "eventsChart", {
                type: "bar",
                data: {
                    labels: events.map((e) =>
                        e.title.length > 18 ? e.title.slice(0, 18) + "..." : e.title
                    ),
                    datasets: [
                        {
                            label: "Confirmed",
                            data: events.map((e) => e.confirmed_count),
                            backgroundColor: "#2563eb",
                        },
                        {
                            label: "Remaining Seats",
                            data: events.map((e) => e.remaining_seats),
                            backgroundColor: "#cbd5e1",
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } },
                },
            });

            // Chart 2: Department Participation
            renderChart("departments", "departmentChart", {
                type: "doughnut",
                data: {
                    labels: depts.map((d) => d.department),
                    datasets: [
                        {
                            data: depts.map((d) => d.confirmed_registrations),
                            backgroundColor: [
                                "#2563eb",
                                "#16a34a",
                                "#d97706",
                                "#7c3aed",
                                "#dc2626",
                                "#0891b2",
                            ],
                        },
                    ],
                },
                options: { responsive: true, maintainAspectRatio: false },
            });

            // Chart 3: Category Breakdown
            renderChart("categories", "categoryChart", {
                type: "bar",
                data: {
                    labels: cats.map((c) => c.category),
                    datasets: [
                        {
                            label: "Confirmed Registrations",
                            data: cats.map((c) => c.confirmed_registrations),
                            backgroundColor: "#16a34a",
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: { y: { beginAtZero: true } },
                },
            });

            // DBMS Insight Lists
            const aboveAvgEl = document.getElementById("aboveAverageList");
            const aboveAvg = data.above_average_events || [];
            aboveAvgEl.innerHTML = aboveAvg.length
                ? aboveAvg
                      .map(
                          (ev) => `
                              <div class="insight-item">
                                  <span><strong>${escapeHtml(ev.title)}</strong> (${escapeHtml(ev.category)})</span>
                                  <span class="badge badge-success">${ev.confirmed_count} reg</span>
                              </div>
                          `
                      )
                      .join("")
                : `<p class="muted">No events exceed the average yet.</p>`;

            const zeroRegEl = document.getElementById("zeroRegList");
            const zeroReg = data.zero_registration_events || [];
            zeroRegEl.innerHTML = zeroReg.length
                ? zeroReg
                      .map(
                          (ev) => `
                              <div class="insight-item">
                                  <span><strong>${escapeHtml(ev.title)}</strong> (${escapeHtml(ev.event_date)})</span>
                                  <span class="badge badge-warning">0 / ${ev.capacity}</span>
                              </div>
                          `
                      )
                      .join("")
                : `<p class="muted">All events have at least 1 active registration.</p>`;

            const multiEl = document.getElementById("multiEventStudentsList");
            const multiStudents = data.multi_event_students || [];
            multiEl.innerHTML = multiStudents.length
                ? multiStudents
                      .map(
                          (st) => `
                              <div class="insight-item">
                                  <span><strong>${escapeHtml(st.name)}</strong> (<code>${escapeHtml(st.usn)}</code>)</span>
                                  <span class="badge badge-primary">${st.active_event_count} events</span>
                              </div>
                          `
                      )
                      .join("")
                : `<p class="muted">No students registered for multiple events yet.</p>`;

            // Event Breakdown Table
            const tbody = document.getElementById("analyticsEventsBody");
            if (!events.length) {
                tbody.innerHTML = `<tr><td colspan="5" class="muted">No events created yet.</td></tr>`;
            } else {
                tbody.innerHTML = events
                    .map((ev) => {
                        const pct = Math.min(100, Math.max(0, ev.occupancy_percent));
                        return `
                            <tr>
                                <td>
                                    <strong>${escapeHtml(ev.title)}</strong>
                                    <div class="muted">${escapeHtml(ev.event_date)} &middot; ${escapeHtml(ev.category)}</div>
                                </td>
                                <td>${ev.confirmed_count} / ${ev.capacity}</td>
                                <td>${ev.remaining_seats}</td>
                                <td>${ev.cancelled_count}</td>
                                <td>
                                    <div class="progress-wrap">
                                        <div class="progress-track">
                                            <div class="progress-fill" style="width: ${pct}%"></div>
                                        </div>
                                        <span>${pct}%</span>
                                    </div>
                                </td>
                            </tr>
                        `;
                    })
                    .join("");
            }

            // Department Participation Bars
            const deptList = document.getElementById("departmentAnalyticsList");
            const maxDeptReg = Math.max(1, ...depts.map((d) => d.confirmed_registrations));
            deptList.innerHTML = depts.length
                ? depts
                      .map((d) => {
                          const width = Math.round((d.confirmed_registrations / maxDeptReg) * 100);
                          return `
                              <div>
                                  <div class="bar-item-head">
                                      <strong>${escapeHtml(d.department)}</strong>
                                      <span class="muted">${d.confirmed_registrations} reg (${d.student_count} students)</span>
                                  </div>
                                  <div class="progress-track">
                                      <div class="progress-fill" style="width: ${width}%"></div>
                                  </div>
                              </div>
                          `;
                      })
                      .join("")
                : `<p class="muted">No student data yet.</p>`;

            // Category Breakdown Bars
            const catList = document.getElementById("categoryAnalyticsList");
            const maxCatReg = Math.max(1, ...cats.map((c) => c.confirmed_registrations));
            catList.innerHTML = cats.length
                ? cats
                      .map((c) => {
                          const width = Math.round((c.confirmed_registrations / maxCatReg) * 100);
                          return `
                              <div>
                                  <div class="bar-item-head">
                                      <strong>${escapeHtml(c.category)}</strong>
                                      <span class="muted">${c.confirmed_registrations} reg (${c.event_count} events)</span>
                                  </div>
                                  <div class="progress-track">
                                      <div class="progress-fill" style="width: ${width}%"></div>
                                  </div>
                              </div>
                          `;
                      })
                      .join("")
                : `<p class="muted">No category data yet.</p>`;
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    async function loadEventsTable() {
        const tbody = document.getElementById("adminEventsBody");
        try {
            const data = await apiFetch("/api/events");
            eventsCache = data.events || [];

            // Populate registration event filter dropdown
            const currentFilter = regEventFilter.value;
            regEventFilter.innerHTML = `<option value="">All Events</option>` +
                eventsCache
                    .map((ev) => `<option value="${ev.event_id}">${escapeHtml(ev.title)}</option>`)
                    .join("");
            regEventFilter.value = currentFilter;

            if (!eventsCache.length) {
                tbody.innerHTML = `<tr><td colspan="9" class="muted">No events found. Click "+ Add New Event" to create one.</td></tr>`;
                return;
            }

            tbody.innerHTML = eventsCache
                .map((ev) => {
                    let statusBadge = `<span class="badge badge-success">Open</span>`;
                    if (ev.is_deadline_passed) {
                        statusBadge = `<span class="badge badge-danger">Deadline Passed</span>`;
                    } else if (ev.remaining_seats <= 0) {
                        statusBadge = `<span class="badge badge-warning">Full</span>`;
                    }
                    return `
                        <tr>
                            <td><strong>${escapeHtml(ev.title)}</strong></td>
                            <td><span class="badge badge-primary">${escapeHtml(ev.category)}</span></td>
                            <td>${escapeHtml(ev.event_date)} &middot; ${escapeHtml(ev.event_time)}</td>
                            <td>${escapeHtml(ev.venue)}</td>
                            <td>${escapeHtml(ev.registration_deadline || ev.event_date)}</td>
                            <td>${ev.confirmed_count} / ${ev.capacity}</td>
                            <td><strong>${ev.remaining_seats}</strong></td>
                            <td>${statusBadge}</td>
                            <td>
                                <div class="card-actions">
                                    <button class="btn btn-outline btn-sm view-event-regs-btn" data-id="${ev.event_id}">Students</button>
                                    <button class="btn btn-outline btn-sm edit-event-btn" data-id="${ev.event_id}">Edit</button>
                                    <button class="btn btn-danger btn-sm delete-event-btn" data-id="${ev.event_id}">Delete</button>
                                </div>
                            </td>
                        </tr>
                    `;
                })
                .join("");

            document.querySelectorAll(".view-event-regs-btn").forEach((btn) => {
                btn.addEventListener("click", async () => {
                    regEventFilter.value = btn.dataset.id;
                    regStatusFilter.value = "";
                    const regsTabBtn = document.querySelector('.tab-btn[data-tab="allRegistrationsTab"]');
                    if (regsTabBtn) regsTabBtn.click();
                    await loadRegistrationsTable();
                });
            });

            document.querySelectorAll(".edit-event-btn").forEach((btn) => {
                btn.addEventListener("click", () => {
                    const ev = eventsCache.find((item) => item.event_id === Number(btn.dataset.id));
                    if (ev) openModal(ev);
                });
            });

            document.querySelectorAll(".delete-event-btn").forEach((btn) => {
                btn.addEventListener("click", () => deleteEvent(btn.dataset.id));
            });
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="9" class="muted">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function deleteEvent(eventId) {
        if (!confirm("Delete this event? All associated registrations will also be removed.")) return;
        try {
            const res = await apiFetch(`/api/admin/events/${eventId}`, { method: "DELETE" });
            showToast(res.message, "success");
            await refreshAll();
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    async function loadStudentsTable() {
        const tbody = document.getElementById("adminStudentsBody");
        try {
            const data = await apiFetch("/api/admin/students");
            const students = data.students || [];
            if (!students.length) {
                tbody.innerHTML = `<tr><td colspan="6" class="muted">No students registered yet.</td></tr>`;
                return;
            }
            tbody.innerHTML = students
                .map(
                    (st) => `
                        <tr>
                            <td><code>${escapeHtml(st.usn)}</code></td>
                            <td><strong>${escapeHtml(st.name)}</strong></td>
                            <td>${escapeHtml(st.email)}</td>
                            <td>${escapeHtml(st.department)}</td>
                            <td>${st.confirmed_registrations}</td>
                            <td>${escapeHtml(st.created_at)}</td>
                        </tr>
                    `
                )
                .join("");
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="6" class="muted">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function loadRegistrationsTable() {
        const tbody = document.getElementById("adminRegistrationsBody");
        const params = new URLSearchParams();
        if (regEventFilter.value) params.set("event_id", regEventFilter.value);
        if (regStatusFilter.value) params.set("status", regStatusFilter.value);

        const query = params.toString() ? `?${params.toString()}` : "";
        try {
            const data = await apiFetch(`/api/admin/registrations${query}`);
            const rows = data.registrations || [];
            if (!rows.length) {
                tbody.innerHTML = `<tr><td colspan="6" class="muted">No registrations match the selected filters.</td></tr>`;
                return;
            }

            tbody.innerHTML = rows
                .map((r) => {
                    const badgeClass = r.status === "CONFIRMED" ? "badge-success" : "badge-danger";
                    return `
                        <tr>
                            <td><strong>${escapeHtml(r.student_name)}</strong></td>
                            <td><code>${escapeHtml(r.usn)}</code></td>
                            <td>${escapeHtml(r.department)}</td>
                            <td>${escapeHtml(r.event_title)}</td>
                            <td><span class="badge ${badgeClass}">${escapeHtml(r.status)}</span></td>
                            <td>${escapeHtml(r.registered_at)}</td>
                        </tr>
                    `;
                })
                .join("");
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="6" class="muted">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function refreshAll() {
        await Promise.all([
            loadAnalytics(),
            loadEventsTable(),
            loadStudentsTable(),
            loadRegistrationsTable(),
        ]);
    }

    const adminProfileForm = document.getElementById("adminProfileForm");
    async function loadAdminProfile() {
        if (!adminProfileForm) return;
        try {
            const data = await apiFetch("/api/admin/profile");
            const p = data.profile;
            document.getElementById("adminProfName").value = p.name;
            document.getElementById("adminProfEmail").value = p.email;
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    if (adminProfileForm) {
        adminProfileForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
                const res = await apiFetch("/api/admin/profile", {
                    method: "PUT",
                    body: JSON.stringify({
                        name: document.getElementById("adminProfName").value,
                        email: document.getElementById("adminProfEmail").value,
                        current_password: document.getElementById("adminCurrentPassword").value,
                        new_password: document.getElementById("adminNewPassword").value,
                    }),
                });
                showToast(res.message, "success");
                document.getElementById("adminCurrentPassword").value = "";
                document.getElementById("adminNewPassword").value = "";
            } catch (err) {
                showToast(err.message, "error");
            }
        });
    }

    regEventFilter.addEventListener("change", loadRegistrationsTable);
    regStatusFilter.addEventListener("change", loadRegistrationsTable);

    refreshAll();
    loadAdminProfile();
});
