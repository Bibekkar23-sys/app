/* =========================================================
   Graminova AI - Teacher Student Progress Page Logic
   ========================================================= */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("student-search");
    const tableBody = document.querySelector("#students-table tbody");
    if (!searchInput || !tableBody) return;

    searchInput.addEventListener("input", function (e) {
      const q = e.target.value.trim().toLowerCase();
      tableBody.querySelectorAll("tr").forEach(function (tr) {
        tr.style.display = tr.textContent.toLowerCase().includes(q) ? "" : "none";
      });
    });
  });
})();
