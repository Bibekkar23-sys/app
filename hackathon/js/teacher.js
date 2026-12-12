/* =========================================================
   Graminova AI - Teacher Portal Logic
   ========================================================= */
(function () {
  "use strict";

  function readStore(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_e) {
      return fallback;
    }
  }

  function writeStore(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch (_e) {}
  }

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Welcome banner
    const welcomeEl = document.getElementById("teacher-welcome");
    if (welcomeEl) {
      const u = readStore("graminova_current_user", null);
      if (u && u.name) {
        welcomeEl.textContent = "Signed in as " + u.name + (u.email ? " (" + u.email + ")" : "");
      }
    }

    // 2. Log Out
    const logoutBtn = document.getElementById("teacher-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", function () {
        if (window.GramSkillAPI) window.GramSkillAPI.setToken("");
        localStorage.removeItem("graminova_current_user");
        window.location.href = "login.html";
      });
    }

    // 3. Student Progress Search (teacher-students.html)
    const searchInput = document.getElementById("student-search");
    if (searchInput) {
      searchInput.addEventListener("input", function (e) {
        const q = e.target.value.toLowerCase();
        document.querySelectorAll("#students-table tbody tr").forEach(function (tr) {
          tr.style.display = tr.textContent.toLowerCase().includes(q) ? "" : "none";
        });
      });
    }

    // 4. Add Micro-Lesson (teacher-courses.html)
    const lessonForm = document.getElementById("add-lesson-form");
    const lessonList = document.getElementById("teacher-lessons-list");
    if (lessonForm && lessonList) {
      const savedLessons = readStore("graminova_teacher_lessons", []);
      savedLessons.forEach(function (item) {
        const li = document.createElement("li");
        li.innerHTML = "<div><strong></strong><span></span></div>";
        li.querySelector("strong").textContent = item.course;
        li.querySelector("span").textContent = item.title + " · " + item.duration;
        lessonList.prepend(li);
      });

      lessonForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const course = document.getElementById("lesson-course").value;
        const titleEl = document.getElementById("lesson-title");
        const durEl = document.getElementById("lesson-duration");
        const title = titleEl.value.trim();
        const duration = durEl.value.trim();
        if (!title) return;

        const li = document.createElement("li");
        li.innerHTML = "<div><strong></strong><span></span></div>";
        li.querySelector("strong").textContent = course;
        li.querySelector("span").textContent = title + " · " + duration;
        lessonList.prepend(li);

        savedLessons.push({ course: course, title: title, duration: duration });
        writeStore("graminova_teacher_lessons", savedLessons);
        titleEl.value = "";
      });
    }

    // 5. Resolve Doubts (teacher-dashboard.html & teacher-doubts.html)
    const doubtBtns = document.querySelectorAll("[data-resolve-doubt]");
    if (doubtBtns.length) {
      doubtBtns.forEach(function (btn) {
        btn.addEventListener("click", function () {
          btn.textContent = "Resolved ✓";
          btn.disabled = true;
          btn.classList.remove("btn-secondary");
          btn.classList.add("btn-outline");
          const countEl = document.getElementById("pending-doubts-count");
          if (countEl) {
            const remaining = document.querySelectorAll("[data-resolve-doubt]:not(:disabled)").length;
            countEl.textContent = String(remaining);
          }
        });
      });
    }

    // 6. Schedule Doubt Session (teacher-doubts.html)
    const sessionForm = document.getElementById("session-form");
    const sessionList = document.getElementById("session-list");
    if (sessionForm && sessionList) {
      const savedSessions = readStore("graminova_teacher_sessions", []);
      savedSessions.forEach(function (s) {
        const li = document.createElement("li");
        li.innerHTML = "<div><strong></strong><span></span></div>";
        li.querySelector("strong").textContent = s.topic;
        li.querySelector("span").textContent = "Scheduled: " + s.time;
        sessionList.prepend(li);
      });

      sessionForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const topicEl = document.getElementById("session-topic");
        const timeEl = document.getElementById("session-time");
        const topic = topicEl.value.trim();
        const time = timeEl.value.trim();
        if (!topic || !time) return;

        const li = document.createElement("li");
        li.innerHTML = "<div><strong></strong><span></span></div>";
        li.querySelector("strong").textContent = topic;
        li.querySelector("span").textContent = "Scheduled: " + time;
        sessionList.prepend(li);

        savedSessions.push({ topic: topic, time: time });
        writeStore("graminova_teacher_sessions", savedSessions);
        topicEl.value = "";
        timeEl.value = "";
      });
    }

    // 7. Class Announcements (teacher-dashboard.html & teacher-announcements.html)
    const annForm = document.getElementById("teacher-announcement-form");
    const annList = document.getElementById("announcement-list");
    if (annForm && annList) {
      const savedAnns = readStore("graminova_teacher_announcements", []);
      savedAnns.forEach(function (msg) {
        const li = document.createElement("li");
        li.innerHTML = "<div><strong>Class Announcement</strong><span></span></div>";
        li.querySelector("span").textContent = msg;
        annList.prepend(li);
      });

      annForm.addEventListener("submit", function (e) {
        e.preventDefault();
        const input = document.getElementById("announcement-input");
        const msg = input.value.trim();
        if (!msg) return;

        const li = document.createElement("li");
        li.innerHTML = "<div><strong>Class Announcement</strong><span></span></div>";
        li.querySelector("span").textContent = msg;
        annList.prepend(li);

        savedAnns.push(msg);
        writeStore("graminova_teacher_announcements", savedAnns);
        input.value = "";
      });
    }
  });
})();
