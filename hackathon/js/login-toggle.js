document.addEventListener("DOMContentLoaded", function () {
  var btn = document.getElementById("toggle-pin-vis");
  var input = document.getElementById("login-pin");
  if (!btn || !input || btn.dataset.bound === "1") return;
  btn.dataset.bound = "1";
  btn.addEventListener("click", function () {
    var show = input.type === "password";
    input.type = show ? "text" : "password";
    input.setAttribute("type", show ? "text" : "password");
    btn.textContent = show ? "Hide" : "Show";
  });
});
