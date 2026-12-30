/* =========================================================
   Graminova AI / SkillSetu - Reusable Tab Pill Glide
   Automatically animates a sliding pill behind active tabs
   in .role-switcher, .auth-tabs, and .nav-links.
   ========================================================= */
(function () {
  "use strict";

  const HOST_SELECTOR = ".role-switcher, .auth-tabs, .nav-links";

  function getItems(host) {
    return Array.from(host.querySelectorAll("button, a")).filter(
      (el) => el.style.display !== "none"
    );
  }

  function getActive(host) {
    return host.querySelector(".active") || null;
  }

  function attachGlide(host) {
    if (host.dataset.tabGlideInit === "1") return;
    host.dataset.tabGlideInit = "1";
    host.classList.add("tab-glide-host");

    const pill = document.createElement("span");
    pill.className = "tab-glide-pill";
    pill.setAttribute("aria-hidden", "true");
    host.insertBefore(pill, host.firstChild);

    function moveTo(target, instant) {
      if (!target || target.style.display === "none") {
        pill.style.opacity = "0";
        return;
      }
      if (instant) pill.style.transition = "none";
      pill.style.opacity = "1";
      pill.style.width = target.offsetWidth + "px";
      pill.style.height = target.offsetHeight + "px";
      pill.style.transform = `translate3d(${target.offsetLeft}px, ${target.offsetTop}px, 0)`;
      if (instant) {
        // Force reflow so subsequent transitions animate smoothly
        void pill.offsetWidth;
        pill.style.transition = "";
      }
    }

    function sync(instant) {
      moveTo(getActive(host), instant);
    }

    // Initial position after layout settles
    requestAnimationFrame(() => sync(true));

    // React to .active class changes made by any existing script
    const observer = new MutationObserver(() => sync(false));
    observer.observe(host, {
      attributes: true,
      subtree: true,
      attributeFilter: ["class", "style"]
    });

    // Smooth hover preview on top nav links
    if (host.classList.contains("nav-links")) {
      getItems(host).forEach((item) => {
        item.addEventListener("mouseenter", () => moveTo(item, false));
      });
      host.addEventListener("mouseleave", () => sync(false));
    }

    // Update position on viewport resize
    window.addEventListener("resize", () => sync(true));
  }

  function initAll() {
    document.querySelectorAll(HOST_SELECTOR).forEach(attachGlide);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
