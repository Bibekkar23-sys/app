/* =========================================================
   Graminova AI / SkillSetu - Edit Profile Controller
   ========================================================= */
(function () {
  "use strict";

  const MAX_AVATAR_BYTES = 1024 * 1024; // 1 MB

  function initials(name) {
    const parts = String(name || "Student").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "ST";
    return parts.slice(0, 2).map((p) => p[0].toUpperCase()).join("");
  }

  document.addEventListener("DOMContentLoaded", async function () {
    const form = document.getElementById("edit-profile-page-form");
    if (!form) return;

    if (window.GramSkillStore && window.GramSkillStore.ready) {
      await window.GramSkillStore.ready();
    }

    const student = (window.GramSkillData && window.GramSkillData.student) || {};
    let avatarDataUrl = student.avatar || "";

    const el = {
      avatarInput: document.getElementById("ep-avatar"),
      avatarPreview: document.getElementById("ep-avatar-preview"),
      avatarFallback: document.getElementById("ep-avatar-fallback"),
      avatarRemove: document.getElementById("ep-avatar-remove"),
      avatarError: document.getElementById("ep-avatar-error"),
      studentId: document.getElementById("ep-student-id"),
      copyId: document.getElementById("ep-copy-id"),
      name: document.getElementById("ep-name"),
      email: document.getElementById("ep-email"),
      phone: document.getElementById("ep-phone"),
      location: document.getElementById("ep-location"),
      school: document.getElementById("ep-school"),
      language: document.getElementById("ep-language"),
      bio: document.getElementById("ep-bio"),
      bioCount: document.getElementById("ep-bio-count"),
      lowData: document.getElementById("ep-low-data"),
      waLite: document.getElementById("ep-wa-lite"),
      saveMsg: document.getElementById("ep-save-msg"),
      prevAvatarFallback: document.getElementById("prev-avatar-fallback"),
      prevAvatarImg: document.getElementById("prev-avatar-img"),
      prevName: document.getElementById("prev-name"),
      prevLocation: document.getElementById("prev-location"),
      prevBio: document.getElementById("prev-bio"),
      prevLang: document.getElementById("prev-lang"),
      prevSchool: document.getElementById("prev-school"),
      completePct: document.getElementById("ep-complete-pct"),
      completeBar: document.getElementById("ep-complete-bar"),
      logoutBtn: document.getElementById("ep-logout-btn")
    };

    // Populate language dropdown from GramI18n
    const langs = (window.GramI18n && window.GramI18n.LANGUAGES) || [
      { code: "en", nativeName: "English", englishName: "English" },
      { code: "hi", nativeName: "हिन्दी", englishName: "Hindi" },
      { code: "or", nativeName: "ଓଡ଼ିଆ", englishName: "Odia" },
      { code: "bn", nativeName: "বাংলা", englishName: "Bengali" }
    ];
    el.language.innerHTML = langs
      .map((l) => `<option value="${l.englishName}">${l.nativeName} (${l.englishName})</option>`)
      .join("");

    // Seed values
    el.studentId.textContent = student.id || "STU-2026-01";
    el.name.value = student.name || "";
    el.email.value = student.email || "";
    el.phone.value = String(student.phone || "").replace(/^\s*\+91[\s-]*/, "").replace(/\D/g, "").slice(0, 10);
    el.location.value = student.location || "";
    el.school.value = student.school || "";
    el.bio.value = student.bio || "";
    if (student.language) {
      const matched = Array.from(el.language.options).find(
        (opt) => opt.value.toLowerCase() === String(student.language).toLowerCase()
      );
      if (matched) {
        el.language.value = matched.value;
      } else {
        const custom = document.createElement("option");
        custom.value = student.language;
        custom.textContent = student.language;
        el.language.appendChild(custom);
        el.language.value = student.language;
      }
    }
    el.lowData.checked = Boolean(window.GramSkillData && window.GramSkillData.lowDataMode);
    el.waLite.checked = Boolean(window.GramSkillData && window.GramSkillData.whatsappLite);

    function renderAvatar() {
      const init = initials(el.name.value || student.name);
      el.avatarFallback.textContent = init;
      el.prevAvatarFallback.textContent = init;
      if (avatarDataUrl) {
        el.avatarPreview.src = avatarDataUrl;
        el.avatarPreview.style.display = "block";
        el.avatarFallback.style.display = "none";
        el.avatarRemove.style.display = "inline-flex";
        el.prevAvatarImg.src = avatarDataUrl;
        el.prevAvatarImg.style.display = "block";
        el.prevAvatarFallback.style.display = "none";
      } else {
        el.avatarPreview.removeAttribute("src");
        el.avatarPreview.style.display = "none";
        el.avatarFallback.style.display = "grid";
        el.avatarRemove.style.display = "none";
        el.prevAvatarImg.removeAttribute("src");
        el.prevAvatarImg.style.display = "none";
        el.prevAvatarFallback.style.display = "grid";
      }
    }

    function updatePreviewAndCompleteness() {
      const nameVal = el.name.value.trim();
      const locVal = el.location.value.trim();
      const bioVal = el.bio.value;
      const schoolVal = el.school.value.trim();
      const langVal = el.language.value || "English";

      el.prevName.textContent = nameVal || "Student";
      el.prevLocation.textContent = locVal || "Location not set";
      el.prevBio.textContent = bioVal.trim() || "Your bio will appear here.";
      el.prevLang.textContent = langVal;
      el.prevSchool.textContent = schoolVal || "Partner Center";
      el.bioCount.textContent = `${bioVal.length} / 280`;

      const checks = [
        Boolean(avatarDataUrl),
        Boolean(el.phone.value.trim()),
        Boolean(locVal),
        Boolean(schoolVal),
        Boolean(bioVal.trim())
      ];
      const pct = Math.round((checks.filter(Boolean).length / checks.length) * 100);
      el.completePct.textContent = pct + "%";
      el.completeBar.style.width = pct + "%";
      renderAvatar();
    }

    // Avatar upload with 1 MB limit
    el.avatarInput.addEventListener("change", function (e) {
      el.avatarError.textContent = "";
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      if (file.size > MAX_AVATAR_BYTES) {
        el.avatarError.textContent = "Image must be 1 MB or smaller.";
        el.avatarInput.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = function () {
        avatarDataUrl = String(reader.result || "");
        updatePreviewAndCompleteness();
      };
      reader.readAsDataURL(file);
    });

    el.avatarRemove.addEventListener("click", async function () {
      avatarDataUrl = "";
      el.avatarInput.value = "";
      el.avatarError.textContent = "";
      updatePreviewAndCompleteness();
      if (window.GramSkillStore && window.GramSkillStore.updateStudentProfile) {
        await window.GramSkillStore.updateStudentProfile({ avatar: "" });
      }
      if (window.GramSkillUI && window.GramSkillUI.showToast) {
        window.GramSkillUI.showToast("Profile photo removed.");
      }
    });

    // Copy Student ID
    el.copyId.addEventListener("click", async function () {
      const idText = el.studentId.textContent.trim();
      try {
        await navigator.clipboard.writeText(idText);
        if (window.GramSkillUI && window.GramSkillUI.showToast) {
          window.GramSkillUI.showToast("Student ID copied: " + idText);
        }
      } catch (_) {
        el.copyId.textContent = "Copied!";
        setTimeout(() => { el.copyId.textContent = "Copy ID"; }, 1200);
      }
    });

    // Live updates
    el.phone.addEventListener("input", () => {
      el.phone.value = el.phone.value.replace(/\D/g, "").slice(0, 10);
    });
    [el.name, el.email, el.phone, el.location, el.school, el.language, el.bio].forEach((input) => {
      input.addEventListener("input", updatePreviewAndCompleteness);
      input.addEventListener("change", updatePreviewAndCompleteness);
    });

    // Save handler
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      if (window.GramSkillStore && window.GramSkillStore.updateStudentProfile) {
        await window.GramSkillStore.updateStudentProfile({
          name: el.name.value.trim(),
          email: el.email.value.trim(),
          phone: el.phone.value.replace(/\D/g, "").slice(0, 10)
            ? "+91 " + el.phone.value.replace(/\D/g, "").slice(0, 10)
            : "",
          location: el.location.value.trim(),
          school: el.school.value.trim(),
          language: el.language.value,
          bio: el.bio.value.trim(),
          avatar: avatarDataUrl
        });
      }
      if (window.GramSkillStore && window.GramSkillStore.setLowDataMode) {
        await window.GramSkillStore.setLowDataMode(el.lowData.checked);
      }
      if (window.GramSkillStore && window.GramSkillStore.setWhatsappLite) {
        await window.GramSkillStore.setWhatsappLite(el.waLite.checked);
      }
      el.saveMsg.textContent = "Profile updated! Redirecting...";
      if (window.GramSkillUI && window.GramSkillUI.showToast) {
        window.GramSkillUI.showToast("Profile updated!");
      }
      setTimeout(() => {
        window.location.href = "profile.html";
      }, 650);
    });

    // Logout
    if (el.logoutBtn) {
      el.logoutBtn.addEventListener("click", async function (e) {
        e.preventDefault();
        if (window.GramSkillAPI && window.GramSkillAPI.logout) {
          try { await window.GramSkillAPI.logout(); } catch (_) {}
        }
        localStorage.removeItem("graminova_api_token");
        window.location.href = "login.html";
      });
    }

    updatePreviewAndCompleteness();
  });
})();
