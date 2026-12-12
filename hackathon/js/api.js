/* =========================================================
   Graminova AI / SkillSetu - Backend API Client
   ========================================================= */
(function () {
  "use strict";

  const TOKEN_KEY = "graminova_api_token";

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || "";
    } catch {
      return "";
    }
  }

  function setToken(token) {
    try {
      if (token) {
        localStorage.setItem(TOKEN_KEY, token);
      } else {
        localStorage.removeItem(TOKEN_KEY);
      }
    } catch {
      // Ignore storage errors
    }
  }

  async function request(path, options) {
    const opts = Object.assign({ method: "GET", headers: {} }, options || {});
    const token = getToken();
    if (token) {
      opts.headers["Authorization"] = "Bearer " + token;
    }
    if (opts.body && typeof opts.body !== "string") {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }

    const res = await fetch(path, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.error || "Request failed (" + res.status + ")");
      err.status = res.status;
      throw err;
    }
    return data;
  }

  window.GramSkillAPI = {
    getToken,
    setToken,
    isAuthenticated: function () {
      return Boolean(getToken());
    },
    health: function () {
      return request("/api/health");
    },
    login: async function (email, password) {
      const data = await request("/api/auth/login", {
        method: "POST",
        body: { email, password }
      });
      if (data.token) setToken(data.token);
      return data;
    },
    register: async function (name, email, password, phone, location, school) {
      const data = await request("/api/auth/register", {
        method: "POST",
        body: { name, email, password, phone, location, school }
      });
      if (data.token) setToken(data.token);
      return data;
    },
    logout: async function () {
      try {
        await request("/api/auth/logout", { method: "POST" });
      } finally {
        setToken("");
      }
    },
    getState: function () {
      return request("/api/student/state");
    },
    updateProfile: function (profile) {
      return request("/api/student/profile", { method: "PUT", body: profile });
    },
    setEnroll: function (courseId, enrolled) {
      return request("/api/student/enroll", {
        method: "POST",
        body: { courseId, enrolled }
      });
    },
    setProgress: function (courseId, lessonIndex, done) {
      return request("/api/student/progress", {
        method: "POST",
        body: { courseId, lessonIndex, done }
      });
    },
    saveQuizScore: function (courseId, score) {
      return request("/api/student/quiz", {
        method: "POST",
        body: { courseId, score }
      });
    },
    sendOtp: function (channel) {
      return request("/api/student/otp/send", {
        method: "POST",
        body: { channel }
      });
    },
    verifyOtp: function (channel, code) {
      return request("/api/student/otp/verify", {
        method: "POST",
        body: { channel, code }
      });
    }
  };
})();
