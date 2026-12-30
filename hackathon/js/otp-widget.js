/* =========================================================
   Graminova AI / SkillSetu - Reusable Email & SMS OTP Widget
   Connects to POST /api/otp/send and POST /api/otp/verify
   ========================================================= */
(function () {
  "use strict";

  const RESEND_COOLDOWN_SEC = 30;

  function mount(container, options) {
    if (!container) return;
    const opts = options || {};
    let timerId = null;
    let remaining = 0;

    container.innerHTML = `
      <div class="otp-widget" style="display:flex;flex-direction:column;gap:.7rem">
        <div class="input-group">
          <label for="otp-email-input">Email Address</label>
          <input id="otp-email-input" type="email" placeholder="you@example.com" value="${opts.email || ""}" />
        </div>
        <div class="input-group">
          <label for="otp-phone-input">Phone Number (India +91)</label>
          <div style="display:flex;align-items:center">
            <span aria-hidden="true" style="padding:.65rem .75rem;border:1px solid hsl(var(--border));border-right:0;border-radius:10px 0 0 10px;background:hsl(var(--muted));color:var(--text-muted);font-weight:700;user-select:none">+91</span>
            <input id="otp-phone-input" type="tel" inputmode="numeric" maxlength="10" placeholder="9876543210" value="${opts.phone || ""}" style="border-radius:0 10px 10px 0;flex:1" />
          </div>
        </div>
        <button type="button" class="btn btn-primary btn-sm" id="otp-send-btn">Send OTP</button>
        <div class="input-group" id="otp-code-group" style="display:none">
          <label for="otp-code-input">Enter 6-Digit OTP</label>
          <div style="display:flex;gap:.5rem">
            <input id="otp-code-input" type="text" inputmode="numeric" maxlength="6" placeholder="123456" style="flex:1" />
            <button type="button" class="btn btn-primary btn-sm" id="otp-verify-btn">Verify</button>
          </div>
        </div>
        <div id="otp-status-msg" role="status" aria-live="polite" style="font-size:.86rem"></div>
      </div>
    `;

    const emailEl = container.querySelector("#otp-email-input");
    const phoneEl = container.querySelector("#otp-phone-input");
    const sendBtn = container.querySelector("#otp-send-btn");
    const codeGroup = container.querySelector("#otp-code-group");
    const codeEl = container.querySelector("#otp-code-input");
    const verifyBtn = container.querySelector("#otp-verify-btn");
    const statusEl = container.querySelector("#otp-status-msg");

    function setStatus(msg, isError) {
      statusEl.textContent = msg;
      statusEl.style.color = isError ? "#dc2626" : "var(--green-dark, #15803d)";
    }

    function startCooldown() {
      if (timerId) clearInterval(timerId);
      remaining = RESEND_COOLDOWN_SEC;
      sendBtn.disabled = true;
      sendBtn.textContent = `Resend OTP (${remaining}s)`;
      timerId = setInterval(() => {
        remaining -= 1;
        if (remaining <= 0) {
          clearInterval(timerId);
          timerId = null;
          sendBtn.disabled = false;
          sendBtn.textContent = "Resend OTP";
        } else {
          sendBtn.textContent = `Resend OTP (${remaining}s)`;
        }
      }, 1000);
    }

    phoneEl.addEventListener("input", () => {
      phoneEl.value = phoneEl.value.replace(/\D/g, "").slice(0, 10);
    });

    sendBtn.addEventListener("click", async () => {
      const email = emailEl.value.trim();
      const phone = phoneEl.value.replace(/\D/g, "").slice(0, 10);
      if (!email && !phone) {
        setStatus("Please enter your email or 10-digit phone number.", true);
        return;
      }
      sendBtn.disabled = true;
      sendBtn.textContent = "Sending...";
      setStatus("", false);

      try {
        const res = await fetch("/api/otp/send", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, phone })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setStatus(data.error || "Failed to send OTP.", true);
          sendBtn.disabled = false;
          sendBtn.textContent = "Send OTP";
          return;
        }
        codeGroup.style.display = "block";
        setStatus(data.message || "OTP sent! Valid for 5 minutes.", false);
        startCooldown();
      } catch (_) {
        setStatus("Network error while sending OTP.", true);
        sendBtn.disabled = false;
        sendBtn.textContent = "Send OTP";
      }
    });

    verifyBtn.addEventListener("click", async () => {
      const email = emailEl.value.trim();
      const phone = phoneEl.value.replace(/\D/g, "").slice(0, 10);
      const otp = codeEl.value.replace(/\D/g, "").slice(0, 6);
      if (otp.length !== 6) {
        setStatus("Enter the 6-digit OTP code.", true);
        return;
      }
      verifyBtn.disabled = true;
      verifyBtn.textContent = "Verifying...";

      try {
        const res = await fetch("/api/otp/verify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, phone, otp })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setStatus(data.error || "Invalid OTP.", true);
          verifyBtn.disabled = false;
          verifyBtn.textContent = "Verify";
          return;
        }
        setStatus("OTP verified successfully!", false);
        verifyBtn.textContent = "Verified";
        if (typeof opts.onVerified === "function") opts.onVerified(data);
      } catch (_) {
        setStatus("Network error while verifying OTP.", true);
        verifyBtn.disabled = false;
        verifyBtn.textContent = "Verify";
      }
    });
  }

  window.GramSkillOTP = { mount };
})();
