(function () {
  const loginTarget = window.location.pathname.includes("/pages/")
    ? "login.html"
    : "pages/login.html";
  try {
    if (!localStorage.getItem("graminova_api_token")) {
      window.location.replace(loginTarget);
    }
  } catch (_e) {
    window.location.replace(loginTarget);
  }
})();
