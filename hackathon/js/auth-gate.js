(function () {
  try {
    if (!localStorage.getItem("graminova_api_token")) {
      window.location.replace("pages/login.html");
    }
  } catch (_e) {
    window.location.replace("pages/login.html");
  }
})();
