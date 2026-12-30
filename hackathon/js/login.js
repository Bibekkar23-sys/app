/* =========================================================
   Graminova AI - Student Login & Registration (Backend)
   ========================================================= */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const loginForm = document.getElementById("student-login-form");
    const signupForm = document.getElementById("student-signup-form");
    if (!loginForm) return;

    const idInput = document.getElementById("login-student-id");
    const pinInput = document.getElementById("login-pin");
    const errBox = document.getElementById("login-error");
    const toggleBtn = document.getElementById("toggle-pin-vis");

    const sName = document.getElementById("signup-name");
    const sId = document.getElementById("signup-student-id");
    const sPhone = document.getElementById("signup-phone");
    const sLocation = document.getElementById("signup-location");
    const sSchool = document.getElementById("signup-school");
    const sPin = document.getElementById("signup-pin");
    const sConfirm = document.getElementById("signup-pin-confirm");
    const sErr = document.getElementById("signup-error");

    function getLocalUsers() {
      try {
        return JSON.parse(localStorage.getItem("graminova_local_users") || "{}");
      } catch (_e) {
        return {};
      }
    }

    function saveLocalUser(name, id, password, phone, location, school) {
      const users = getLocalUsers();
      const studentId = "STU-2026-" + String(Object.keys(users).length + 2).padStart(2, "0");
      users[id.trim().toLowerCase()] = {
        name: name.trim(),
        password: password,
        phone: (phone || "").trim(),
        location: (location || "").trim(),
        school: (school || "").trim(),
        studentId: studentId
      };
      localStorage.setItem("graminova_local_users", JSON.stringify(users));
      return studentId;
    }

    function setCurrentUser(name, email, studentId, phone, location, school) {
      localStorage.setItem(
        "graminova_current_user",
        JSON.stringify({
          name: name || "",
          email: email || "",
          studentId: studentId || "",
          phone: phone || "",
          location: location || "",
          school: school || ""
        })
      );
    }

    function showError(box, msg) {
      if (!box) return;
      box.textContent = msg;
      box.classList.add("show");
    }

    function clearError(box) {
      if (!box) return;
      box.textContent = "";
      box.classList.remove("show");
    }

    // Tab switching
    document.querySelectorAll("[data-auth-tab]").forEach(function (tab) {
      tab.addEventListener("click", function () {
        const mode = tab.getAttribute("data-auth-tab");
        document.querySelectorAll("[data-auth-tab]").forEach(function (t) {
          const active = t === tab;
          t.classList.toggle("active", active);
          t.setAttribute("aria-selected", active ? "true" : "false");
        });
        if (signupForm) {
          loginForm.style.display = mode === "login" ? "block" : "none";
          signupForm.style.display = mode === "signup" ? "block" : "none";
        }
        clearError(errBox);
        clearError(sErr);
      });
    });

    // Show / Hide password
    if (toggleBtn && pinInput && toggleBtn.dataset.bound !== "1") {
      toggleBtn.dataset.bound = "1";
      toggleBtn.addEventListener("click", function () {
        const show = pinInput.type === "password";
        pinInput.type = show ? "text" : "password";
        toggleBtn.textContent = show ? "Hide" : "Show";
      });
    }

    // Sign In submit -> POST /api/auth/login
    if (loginForm.dataset.bound !== "1") {
      loginForm.dataset.bound = "1";
      loginForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        clearError(errBox);
        const idVal = (idInput ? idInput.value : "").trim();
        const pinVal = pinInput ? pinInput.value : "";

        if (!idVal || !pinVal) {
          showError(errBox, "Please enter your Student ID/Email and password.");
          return;
        }

        if (window.GramSkillAPI) {
          try {
            await window.GramSkillAPI.login(idVal, pinVal);
            window.location.href = "../index.html";
            return;
          } catch (apiErr) {
            if (apiErr && apiErr.status === 401) {
              showError(errBox, "Invalid ID or password.");
              return;
            }
          }
        }

        // Offline / local registered user fallback
        if (idVal.toUpperCase() === "STU-2026-01" && pinVal === "Student@2026") {
          if (window.GramSkillAPI) window.GramSkillAPI.setToken("local-demo-session");
          localStorage.setItem(
            "graminova_current_user",
            JSON.stringify({ role: "student", studentId: "STU-2026-01" })
          );
          window.location.href = "../index.html";
          return;
        }

        const localUsers = getLocalUsers();
        const foundLocal = localUsers[idVal.toLowerCase()];
        if (foundLocal && foundLocal.password === pinVal) {
          if (window.GramSkillAPI) window.GramSkillAPI.setToken("local-demo-session");
          setCurrentUser(foundLocal.name, idVal, foundLocal.studentId || "", foundLocal.phone || "", foundLocal.location || "", foundLocal.school || "");
          window.location.href = "../index.html";
          return;
        }

        if (window.GramSkillSecurity && window.GramSkillSecurity.loginStudent) {
          const localRes = await window.GramSkillSecurity.loginStudent(idVal, pinVal);
          if (localRes.ok) {
            if (window.GramSkillAPI) window.GramSkillAPI.setToken("local-demo-session");
            window.location.href = "../index.html";
            return;
          }
        }

        showError(errBox, "Invalid ID or password.");
      });
    }

    // Sign Up submit -> POST /api/auth/register
    if (signupForm && signupForm.dataset.bound !== "1") {
      signupForm.dataset.bound = "1";
      signupForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        clearError(sErr);
        const nameVal = (sName ? sName.value : "").trim();
        const idVal = (sId ? sId.value : "").trim();
        const phoneDigits = (sPhone ? sPhone.value : "").replace(/\D/g, "").slice(0, 10);
        const phoneVal = phoneDigits ? "+91 " + phoneDigits : "";
        const locationVal = (sLocation ? sLocation.value : "").trim();
        const schoolVal = (sSchool ? sSchool.value : "").trim();
        const pinVal = sPin ? sPin.value : "";
        const confirmVal = sConfirm ? sConfirm.value : "";

        if (!nameVal || !idVal || phoneDigits.length !== 10 || !locationVal || !schoolVal || pinVal.length < 4) {
          showError(sErr, "Name, email/ID, valid 10-digit Indian phone number (+91), address, school/center, and password (min 4 chars) are required.");
          return;
        }
        if (pinVal !== confirmVal) {
          showError(sErr, "Passwords do not match.");
          return;
        }

        const existingLocal = getLocalUsers();
        if (existingLocal[idVal.toLowerCase()]) {
          showError(sErr, "An account with this Email ID already exists. Please sign in.");
          return;
        }

        if (window.GramSkillAPI) {
          try {
            const regRes = await window.GramSkillAPI.register(nameVal, idVal, pinVal, phoneVal, locationVal, schoolVal);
            const assignedId = (regRes && regRes.student && regRes.student.studentId) || saveLocalUser(nameVal, idVal, pinVal, phoneVal, locationVal, schoolVal);
            saveLocalUser(nameVal, idVal, pinVal, phoneVal, locationVal, schoolVal);
            setCurrentUser(nameVal, idVal, assignedId, phoneVal, locationVal, schoolVal);
            if (regRes && regRes.student && regRes.student.studentId) {
              saveLocalUser(nameVal, regRes.student.studentId, pinVal, phoneVal, locationVal, schoolVal);
            }
            window.location.href = "../index.html";
            return;
          } catch (apiErr) {
            if (apiErr && (apiErr.status === 400 || apiErr.status === 409)) {
              showError(sErr, apiErr.message || "Registration failed.");
              return;
            }
          }
        }

        const assignedId = saveLocalUser(nameVal, idVal, pinVal, phoneVal, locationVal, schoolVal);
        setCurrentUser(nameVal, idVal, assignedId, phoneVal, locationVal, schoolVal);
        if (window.GramSkillAPI) window.GramSkillAPI.setToken("local-demo-session");
        window.location.href = "../index.html";
      });
    }

    // Role tab switching (Student / Teacher / Admin)
    const rolePanels = {
      student: document.getElementById("role-panel-student"),
      teacher: document.getElementById("role-panel-teacher"),
      admin: document.getElementById("role-panel-admin")
    };
    document.querySelectorAll("[data-role-tab]").forEach(function (tab) {
      tab.addEventListener("click", function () {
        const role = tab.getAttribute("data-role-tab");
        document.querySelectorAll("[data-role-tab]").forEach(function (t) {
          const active = t === tab;
          t.classList.toggle("active", active);
          t.setAttribute("aria-selected", active ? "true" : "false");
        });
        Object.keys(rolePanels).forEach(function (key) {
          if (rolePanels[key]) {
            rolePanels[key].style.display = key === role ? "block" : "none";
          }
        });
      });
    });

    const requestedRole = new URLSearchParams(window.location.search).get("role");
    if (requestedRole && rolePanels[requestedRole]) {
      const targetTab = document.querySelector(`[data-role-tab="${requestedRole}"]`);
      if (targetTab) targetTab.click();
    }

    // Teacher OTP & Login
    const teacherForm = document.getElementById("teacher-login-form");
    if (teacherForm && teacherForm.dataset.bound !== "1") {
      teacherForm.dataset.bound = "1";
      const tId = document.getElementById("teacher-id");
      const tEmail = document.getElementById("teacher-email");
      const tPass = document.getElementById("teacher-password");
      const tOtp = document.getElementById("teacher-otp");
      const tSendOtp = document.getElementById("teacher-send-otp");
      const tOtpHint = document.getElementById("teacher-otp-hint");
      const tErr = document.getElementById("teacher-error");
      let generatedTeacherOtp = "";

      if (tSendOtp) {
        tSendOtp.addEventListener("click", function () {
          clearError(tErr);
          const emailVal = (tEmail ? tEmail.value : "").trim();
          if (!emailVal || !emailVal.includes("@")) {
            showError(tErr, "Please enter a valid Email ID first.");
            return;
          }
          generatedTeacherOtp = String(Math.floor(100000 + Math.random() * 900000));
          if (tOtpHint) {
            tOtpHint.textContent = "OTP sent to " + emailVal + " (Demo OTP: " + generatedTeacherOtp + ")";
          }
        });
      }

      teacherForm.addEventListener("submit", function (e) {
        e.preventDefault();
        clearError(tErr);
        const idVal = (tId ? tId.value : "").trim();
        const emailVal = (tEmail ? tEmail.value : "").trim();
        const passVal = tPass ? tPass.value : "";
        const otpVal = (tOtp ? tOtp.value : "").trim();

        if (!idVal || !emailVal || !passVal) {
          showError(tErr, "Teacher ID, Email ID, and Password are required.");
          return;
        }
        if (!generatedTeacherOtp || otpVal !== generatedTeacherOtp) {
          showError(tErr, "Invalid or missing Email OTP. Click 'Send OTP' and enter the 6-digit code.");
          return;
        }
        if (window.GramSkillAPI) window.GramSkillAPI.setToken("teacher-session-" + idVal);
        localStorage.setItem(
          "graminova_current_user",
          JSON.stringify({
            role: "teacher",
            name: "Teacher (" + idVal + ")",
            email: emailVal,
            teacherId: idVal
          })
        );
        window.location.href = "teacher-dashboard.html";
      });
    }

    // Admin Login (Username & Password only)
    const adminForm = document.getElementById("admin-login-form");
    if (adminForm && adminForm.dataset.bound !== "1") {
      adminForm.dataset.bound = "1";
      const aUser = document.getElementById("admin-username");
      const aPass = document.getElementById("admin-password");
      const aErr = document.getElementById("admin-error");

      adminForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        clearError(aErr);
        const userVal = (aUser ? aUser.value : "").trim();
        const passVal = aPass ? aPass.value : "";

        if (!userVal || !passVal) {
          showError(aErr, "Username and password are required.");
          return;
        }

        try {
          const res = await fetch("/api/admin/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: userVal, password: passVal })
          });
          const data = await res.json().catch(() => ({}));
          if (res.ok && data.token) {
            if (window.GramSkillAPI) window.GramSkillAPI.setToken(data.token);
            window.location.href = "admin-dashboard.html";
            return;
          }
          if (res.status === 401) {
            showError(aErr, "Invalid username or password.");
            return;
          }
        } catch (_e) {
          // Offline / static-server fallback
        }

        if (userVal === "admin" && passVal === "admin@123") {
          if (window.GramSkillAPI) window.GramSkillAPI.setToken("admin-demo-session");
          window.location.href = "admin-dashboard.html";
          return;
        }

        showError(aErr, "Invalid username or password.");
      });
    }
  });
})();
