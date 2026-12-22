(function () {
  "use strict";

  const MB_PER_VIDEO = 18;

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getDownloadedCourses() {
    if (!window.GramSkillData || typeof window.GramSkillData.getCourses !== "function") {
      return [];
    }
    return window.GramSkillData.getCourses().filter((c) => Boolean(c.offlineSaved));
  }

  function getCourseVideos(course) {
    if (Array.isArray(course.lessons) && course.lessons.length > 0) {
      return course.lessons.map((lesson, idx) => ({
        title: lesson.title || `Lesson ${idx + 1}`,
        duration: lesson.duration || "6 min",
        sizeMb: MB_PER_VIDEO
      }));
    }
    return [
      {
        title: `${course.title} — Core Video`,
        duration: course.duration || "6 min",
        sizeMb: MB_PER_VIDEO
      }
    ];
  }

  function renderKpis(courses) {
    const kpiRow = document.getElementById("downloads-kpi-row");
    if (!kpiRow) return;

    const totalVideos = courses.reduce((sum, c) => sum + getCourseVideos(c).length, 0);
    const totalMb = totalVideos * MB_PER_VIDEO;

    kpiRow.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Downloaded Courses</div>
        <div class="kpi-value">${courses.length}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Offline Videos</div>
        <div class="kpi-value">${totalVideos}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Storage Used</div>
        <div class="kpi-value">${totalMb} MB</div>
      </div>
    `;
  }

  function renderDownloads(query) {
    const listEl = document.getElementById("downloads-list");
    if (!listEl) return;

    const allDownloaded = getDownloadedCourses();
    renderKpis(allDownloaded);

    const q = (query || "").trim().toLowerCase();
    const filtered = q
      ? allDownloaded.filter((course) => {
          const inCourse =
            (course.title || "").toLowerCase().includes(q) ||
            (course.category || "").toLowerCase().includes(q);
          const inVideos = getCourseVideos(course).some((v) =>
            v.title.toLowerCase().includes(q)
          );
          return inCourse || inVideos;
        })
      : allDownloaded;

    if (filtered.length === 0) {
      listEl.innerHTML = `
        <div class="panel" style="grid-column:1 / -1; text-align:center; padding:2rem 1rem">
          <h3 style="margin-top:0">${q ? "No matching downloaded videos" : "No downloaded videos yet"}</h3>
          <p style="color:var(--text-muted); margin-bottom:1rem">
            ${
              q
                ? "Try a different search term or clear the filter."
                : "Save any micro-pathway for offline viewing from the Courses page to watch videos without internet."
            }
          </p>
          <a class="btn btn-primary" href="pages/courses.html">Browse Courses</a>
        </div>
      `;
      return;
    }

    listEl.innerHTML = filtered
      .map((course) => {
        const videos = getCourseVideos(course);
        const videoItems = videos
          .map(
            (v, idx) => `
              <li style="display:flex; justify-content:space-between; align-items:center; gap:.5rem; padding:.4rem 0; border-bottom:1px solid var(--border, #e5e7eb); font-size:.9rem">
                <span>▶ ${idx + 1}. ${escapeHtml(v.title)}</span>
                <span style="color:var(--text-muted); white-space:nowrap">${escapeHtml(v.duration)} · ${v.sizeMb} MB</span>
              </li>
            `
          )
          .join("");

        return `
          <article class="course-card" style="display:flex; flex-direction:column; justify-content:space-between; gap:.8rem">
            <div>
              <div style="display:flex; justify-content:space-between; align-items:center; gap:.5rem; margin-bottom:.4rem">
                <span class="badge">${escapeHtml(course.category || "Skill")}</span>
                <span class="badge" style="background:var(--success-bg, #dcfce7); color:var(--success-text, #166534)">Offline Ready</span>
              </div>
              <h3 style="margin:.2rem 0 .5rem">${escapeHtml(course.title)}</h3>
              <ul style="list-style:none; padding:0; margin:0">
                ${videoItems}
              </ul>
            </div>
            <div style="display:flex; gap:.5rem; flex-wrap:wrap; margin-top:.4rem">
              <a class="btn btn-primary btn-sm" href="pages/course-details.html?id=${encodeURIComponent(course.id)}">Watch Offline</a>
              <button class="btn btn-outline btn-sm" type="button" data-remove-download="${escapeHtml(course.id)}">Remove</button>
            </div>
          </article>
        `;
      })
      .join("");
  }

  async function initDownloadPage() {
    if (window.GramSkillData && typeof window.GramSkillData.init === "function") {
      try {
        await window.GramSkillData.init();
      } catch (_) {}
    }

    const searchInput = document.getElementById("downloads-search");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        renderDownloads(e.target.value);
      });
    }

    const listEl = document.getElementById("downloads-list");
    if (listEl) {
      listEl.addEventListener("click", async (e) => {
        const btn = e.target.closest("[data-remove-download]");
        if (!btn) return;
        const courseId = btn.getAttribute("data-remove-download");
        if (!courseId || !window.GramSkillData || typeof window.GramSkillData.toggleOfflinePack !== "function") {
          return;
        }
        await window.GramSkillData.toggleOfflinePack(courseId);
        renderDownloads(searchInput ? searchInput.value : "");
      });
    }

    renderDownloads("");
  }

  document.addEventListener("DOMContentLoaded", initDownloadPage);
})();
