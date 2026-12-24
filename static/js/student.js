/**
 * Student Dashboard interactions: browse events, reserve seats, view & cancel registrations.
 */

document.addEventListener("DOMContentLoaded", () => {
    const eventsGrid = document.getElementById("studentEventsGrid");
    const registrationsBody = document.getElementById("myRegistrationsBody");
    const searchInput = document.getElementById("studentEventSearch");
    const categoryFilter = document.getElementById("studentCategoryFilter");

    let allEvents = [];

    function renderEvents(events) {
        if (!events.length) {
            eventsGrid.innerHTML = `<div class="empty-state">No matching events found.</div>`;
            return;
        }

        eventsGrid.innerHTML = events
            .map((ev) => {
                const isFull = ev.remaining_seats <= 0;
                const seatClass = isFull
                    ? "badge-danger"
                    : ev.remaining_seats <= 5
                    ? "badge-warning"
                    : "badge-success";
                const seatLabel = isFull
                    ? "Capacity Full"
                    : `${ev.remaining_seats} / ${ev.capacity} seats left`;

                let actionBtn = "";
                if (ev.is_registered) {
                    actionBtn = `<button class="btn btn-outline btn-sm" disabled>Already Registered</button>`;
                } else if (ev.is_deadline_passed) {
                    actionBtn = `<button class="btn btn-outline btn-sm" disabled>Deadline Passed</button>`;
                } else if (isFull) {
                    actionBtn = `<button class="btn btn-outline btn-sm" disabled>Event Full</button>`;
                } else {
                    actionBtn = `<button class="btn btn-primary btn-sm register-btn" data-id="${ev.event_id}">Register Now</button>`;
                }

                return `
                    <article class="card event-card">
                        <div class="card-top">
                            <span class="badge badge-primary">${escapeHtml(ev.category)}</span>
                            <span class="badge ${seatClass}">${seatLabel}</span>
                        </div>
                        <h3>${escapeHtml(ev.title)}</h3>
                        <p class="card-desc">${escapeHtml(ev.description)}</p>
                        <div class="event-meta">
                            <span><strong>Date:</strong> ${escapeHtml(ev.event_date)}</span>
                            <span><strong>Time:</strong> ${escapeHtml(ev.event_time)}</span>
                            <span><strong>Venue:</strong> ${escapeHtml(ev.venue)}</span>
                            <span><strong>Deadline:</strong> ${escapeHtml(ev.registration_deadline || ev.event_date)}</span>
                        </div>
                        <div class="card-actions">${actionBtn}</div>
                    </article>
                `;
            })
            .join("");

        document.querySelectorAll(".register-btn").forEach((btn) => {
            btn.addEventListener("click", () => registerForEvent(btn.dataset.id));
        });
    }

    function applyEventFilters() {
        const query = (searchInput.value || "").trim().toLowerCase();
        const category = categoryFilter.value;

        const filtered = allEvents.filter((ev) => {
            const matchesQuery =
                !query ||
                ev.title.toLowerCase().includes(query) ||
                ev.venue.toLowerCase().includes(query) ||
                ev.category.toLowerCase().includes(query);
            const matchesCat = !category || ev.category === category;
            return matchesQuery && matchesCat;
        });

        renderEvents(filtered);
    }

    async function loadEvents() {
        try {
            const data = await apiFetch("/api/events");
            allEvents = data.events || [];
            applyEventFilters();
        } catch (err) {
            eventsGrid.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
        }
    }

    async function loadMyRegistrations() {
        try {
            const data = await apiFetch("/api/student/registrations");
            const rows = data.registrations || [];
            if (!rows.length) {
                registrationsBody.innerHTML = `<tr><td colspan="7" class="muted">You have not registered for any events yet.</td></tr>`;
                return;
            }

            registrationsBody.innerHTML = rows
                .map((reg) => {
                    const isConfirmed = reg.status === "CONFIRMED";
                    const statusBadge = isConfirmed ? "badge-success" : "badge-danger";
                    const actionCell = isConfirmed
                        ? `<button class="btn btn-danger btn-sm cancel-reg-btn" data-id="${reg.registration_id}">Cancel</button>`
                        : `<span class="muted">Cancelled</span>`;

                    return `
                        <tr>
                            <td><strong>${escapeHtml(reg.title)}</strong></td>
                            <td>${escapeHtml(reg.category)}</td>
                            <td>${escapeHtml(reg.event_date)} &middot; ${escapeHtml(reg.event_time)}</td>
                            <td>${escapeHtml(reg.venue)}</td>
                            <td><span class="badge ${statusBadge}">${escapeHtml(reg.status)}</span></td>
                            <td>${escapeHtml(reg.registered_at)}</td>
                            <td>${actionCell}</td>
                        </tr>
                    `;
                })
                .join("");

            document.querySelectorAll(".cancel-reg-btn").forEach((btn) => {
                btn.addEventListener("click", () => cancelRegistration(btn.dataset.id));
            });
        } catch (err) {
            registrationsBody.innerHTML = `<tr><td colspan="7" class="muted">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function registerForEvent(eventId) {
        try {
            const res = await apiFetch(`/api/student/events/${eventId}/register`, {
                method: "POST",
            });
            showToast(res.message, "success");
            await Promise.all([loadEvents(), loadMyRegistrations()]);
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    async function cancelRegistration(registrationId) {
        if (!confirm("Are you sure you want to cancel this registration?")) return;
        try {
            const res = await apiFetch(`/api/student/registrations/${registrationId}/cancel`, {
                method: "POST",
            });
            showToast(res.message, "success");
            await Promise.all([loadEvents(), loadMyRegistrations()]);
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    searchInput.addEventListener("input", applyEventFilters);
    categoryFilter.addEventListener("change", applyEventFilters);

    const profileForm = document.getElementById("studentProfileForm");
    async function loadProfile() {
        if (!profileForm) return;
        try {
            const data = await apiFetch("/api/student/profile");
            const p = data.profile;
            document.getElementById("profName").value = p.name;
            document.getElementById("profUsn").value = p.usn;
            document.getElementById("profDepartment").value = p.department;
            document.getElementById("profEmail").value = p.email;
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    if (profileForm) {
        profileForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
                const res = await apiFetch("/api/student/profile", {
                    method: "PUT",
                    body: JSON.stringify({
                        name: document.getElementById("profName").value,
                        usn: document.getElementById("profUsn").value,
                        department: document.getElementById("profDepartment").value,
                        email: document.getElementById("profEmail").value,
                        current_password: document.getElementById("profCurrentPassword").value,
                        new_password: document.getElementById("profNewPassword").value,
                    }),
                });
                showToast(res.message, "success");
                document.getElementById("profCurrentPassword").value = "";
                document.getElementById("profNewPassword").value = "";
            } catch (err) {
                showToast(err.message, "error");
            }
        });
    }

    loadEvents();
    loadMyRegistrations();
    loadProfile();
});
