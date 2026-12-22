(function () {
  "use strict";

  const STUDENTS = [
    { id: "STU-2026-01", name: "Aarav Verma", course: "Solar & Home Electrical", progress: 86, quiz: "88%", modules: "6 / 7", lastActive: "10 mins ago", status: "Active" },
    { id: "STU-2026-02", name: "Priya Nair", course: "UPI & Digital Finance", progress: 92, quiz: "94%", modules: "7 / 7", lastActive: "25 mins ago", status: "Active" },
    { id: "STU-2026-03", name: "Rohan Das", course: "Python Basics", progress: 48, quiz: "71%", modules: "3 / 6", lastActive: "2 days ago", status: "Needs Attention" },
    { id: "STU-2026-04", name: "Meera Patel", course: "Agri-Tech Sensors", progress: 78, quiz: "84%", modules: "5 / 6", lastActive: "1 hour ago", status: "Active" }
  ];

  const TEACHERS = [
    { id: "TCH-2026-01", name: "Dr. Kavita Rao", dept: "Electrical & Solar", students: 312, doubts: 148, defaultRating: 4.8, defaultCount: 24, status: "Online" },
    { id: "TCH-2026-02", name: "Prof. Suresh Iyer", dept: "Digital Finance", students: 285, doubts: 132, defaultRating: 4.6, defaultCount: 19, status: "Online" },
    { id: "TCH-2026-03", name: "Ananya Sen", dept: "Python & Coding", students: 410, doubts: 194, defaultRating: 4.9, defaultCount: 31, status: "Active" }
  ];

  function getTeacherRatingText(teacher) {
    let stored = {};
    try {
      stored = JSON.parse(localStorage.getItem("graminova_teacher_ratings") || "{}");
    } catch (_) {
      stored = {};
    }
    const extra = stored[teacher.id];
    const baseTotal = teacher.defaultRating * teacher.defaultCount;
    const total = baseTotal + (extra ? Number(extra.total || 0) : 0);
    const count = teacher.defaultCount + (extra ? Number(extra.count || 0) : 0);
    const avg = count > 0 ? (total / count).toFixed(1) : "0.0";
    return `★ ${avg} (${count})`;
  }

  const TEACHER_ACTIVITY = [
    { teacherId: "TCH-2026-01", teacher: "Dr. Kavita Rao", action: "Resolved Doubt", target: "RCCB & Earthing Basics", time: "12 mins ago" },
    { teacherId: "TCH-2026-02", teacher: "Prof. Suresh Iyer", action: "Posted Announcement", target: "UPI Safety Quiz Live", time: "45 mins ago" },
    { teacherId: "TCH-2026-03", teacher: "Ananya Sen", action: "Updated Lesson", target: "Python Loops Micro-Video", time: "2 hours ago" }
  ];

  const TAB_TITLES = {
    overview: "Overview",
    students: "Students",
    teachers: "Teachers",
    progress: "Student Progress",
    activity: "Teacher Activity",
    reports: "Reports"
  };

  function getAssignments() {
    try {
      return JSON.parse(localStorage.getItem("graminova_teacher_assignments") || "{}");
    } catch (_) {
      return {};
    }
  }

  function saveAssignment(studentId, teacherId) {
    const map = getAssignments();
    map[studentId] = teacherId;
    localStorage.setItem("graminova_teacher_assignments", JSON.stringify(map));
  }

  function renderAssignCell(student) {
    const assignments = getAssignments();
    const assignedId = assignments[student.id] || "";

    if (student.status !== "Needs Attention" && !assignedId) {
      return `<span style="color:var(--admin-muted)">—</span>`;
    }

    const options = TEACHERS.map((t) =>
      `<option value="${t.id}" ${t.id === assignedId ? "selected" : ""}>${t.name} (${t.dept})</option>`
    ).join("");

    return `
      <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
        <select data-assign-select="${student.id}" aria-label="Assign teacher to ${student.name}" style="padding:4px 6px;border:1px solid var(--admin-border);border-radius:6px;font-size:0.78rem">
          <option value="">Select teacher...</option>
          ${options}
        </select>
        <button type="button" data-assign-btn="${student.id}" style="padding:4px 8px;border:0;border-radius:6px;background:var(--admin-blue);color:#fff;font-size:0.76rem;cursor:pointer">Assign</button>
      </div>
    `;
  }

  function getAssignedStudentsForTeacher(teacherId) {
    const assignments = getAssignments();
    const matched = STUDENTS.filter((s) => assignments[s.id] === teacherId);
    if (matched.length === 0) return `<span style="color:var(--admin-muted)">None</span>`;
    return matched.map((s) => `<span class="status-pill status-warn">${s.name} (${s.id})</span>`).join(" ");
  }

  function renderTables(filterText) {
    const q = (filterText || "").trim().toLowerCase();

    const studentsBody = document.getElementById("admin-students-tbody");
    if (studentsBody) {
      const rows = STUDENTS.filter((s) =>
        !q || s.id.toLowerCase().includes(q) || s.name.toLowerCase().includes(q) || s.course.toLowerCase().includes(q)
      );
      studentsBody.innerHTML = rows
        .map((s) => `
          <tr>
            <td><code>${s.id}</code></td>
            <td><strong>${s.name}</strong></td>
            <td>${s.course}</td>
            <td><div class="progress-bar"><div class="progress-fill" style="width:${s.progress}%"></div></div> ${s.progress}%</td>
            <td>${s.quiz}</td>
            <td><span class="status-pill ${s.status === "Active" ? "status-active" : "status-warn"}">${s.status}</span></td>
            <td>${renderAssignCell(s)}</td>
          </tr>
        `)
        .join("");
    }

    const teachersBody = document.getElementById("admin-teachers-tbody");
    if (teachersBody) {
      const rows = TEACHERS.filter((t) =>
        !q || t.id.toLowerCase().includes(q) || t.name.toLowerCase().includes(q) || t.dept.toLowerCase().includes(q)
      );
      teachersBody.innerHTML = rows
        .map((t) => `
          <tr>
            <td><code>${t.id}</code></td>
            <td><strong>${t.name}</strong></td>
            <td>${t.dept}</td>
            <td>${t.students}</td>
            <td>${getAssignedStudentsForTeacher(t.id)}</td>
            <td>${t.doubts}</td>
            <td><strong>${getTeacherRatingText(t)}</strong></td>
            <td><span class="status-pill status-active">${t.status}</span></td>
          </tr>
        `)
        .join("");
    }

    const progressBody = document.getElementById("admin-progress-tbody");
    if (progressBody) {
      const rows = STUDENTS.filter((s) =>
        !q || s.id.toLowerCase().includes(q) || s.name.toLowerCase().includes(q)
      );
      progressBody.innerHTML = rows.map((s) => `
        <tr>
          <td><code>${s.id}</code></td>
          <td><strong>${s.name}</strong></td>
          <td>${s.modules}</td>
          <td>${s.lastActive}</td>
          <td><div class="progress-bar"><div class="progress-fill" style="width:${s.progress}%"></div></div> ${s.progress}%</td>
        </tr>
      `).join("");
    }

    const activityBody = document.getElementById("admin-activity-tbody");
    if (activityBody) {
      const rows = TEACHER_ACTIVITY.filter((a) =>
        !q || a.teacherId.toLowerCase().includes(q) || a.teacher.toLowerCase().includes(q) || a.action.toLowerCase().includes(q)
      );
      activityBody.innerHTML = rows.map((a) => `
        <tr>
          <td><code>${a.teacherId}</code></td>
          <td><strong>${a.teacher}</strong></td>
          <td>${a.action}</td>
          <td>${a.target}</td>
          <td>${a.time}</td>
        </tr>
      `).join("");
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    const navButtons = document.querySelectorAll("[data-admin-tab]");
    const panels = document.querySelectorAll(".admin-tab-panel");
    const titleEl = document.getElementById("admin-page-title");
    const searchInput = document.getElementById("admin-sidebar-search");

    navButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.getAttribute("data-admin-tab");
        navButtons.forEach((b) => b.classList.toggle("active", b === btn));
        panels.forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
        if (titleEl && TAB_TITLES[tab]) {
          titleEl.textContent = TAB_TITLES[tab];
        }
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        renderTables(e.target.value);
      });
    }

    document.querySelectorAll("[data-tab-search]").forEach((input) => {
      input.addEventListener("input", (e) => {
        renderTables(e.target.value);
      });
    });

    const studentsBody = document.getElementById("admin-students-tbody");
    if (studentsBody) {
      studentsBody.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-assign-btn]");
        if (!btn) return;
        const studentId = btn.getAttribute("data-assign-btn");
        const select = studentsBody.querySelector(`[data-assign-select="${studentId}"]`);
        if (!select || !select.value) return;
        saveAssignment(studentId, select.value);
        renderTables(searchInput ? searchInput.value : "");
      });
    }

    renderTables("");
  });
})();
