/* ==========================================================================
   Django 学习实验室 —— 全局脚本（原生 JS，无需构建工具）
   功能：1) 移动端导航  2) 点赞（fetch + CSRF）  3) select 自动提交
   ========================================================================== */
(function () {
  "use strict";

  // ---------- 1. 移动端导航折叠 ----------
  var toggle = document.querySelector("[data-nav-toggle]");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var nav = document.querySelector("[data-nav]");
      var user = document.querySelector(".nav-user");
      var expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!expanded));
      if (nav) nav.classList.toggle("open", !expanded);
      if (user) user.classList.toggle("open", !expanded);
    });
  }

  // ---------- 2. 读取 CSRF Cookie ----------
  function getCookie(name) {
    var cookies = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < cookies.length; i++) {
      var parts = cookies[i].trim().split("=");
      if (parts[0] === name) return decodeURIComponent(parts.slice(1).join("="));
    }
    return null;
  }
  var csrfToken = getCookie("csrftoken");

  // ---------- 3. 点赞按钮（AJAX 示例） ----------
  document.querySelectorAll("[data-like-url]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var url = btn.getAttribute("data-like-url");
      btn.disabled = true;
      fetch(url, {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfToken || "",
          "X-Requested-With": "XMLHttpRequest",
          "Accept": "application/json"
        }
      })
        .then(function (resp) {
          if (resp.status === 403) throw new Error("需要先登录");
          if (!resp.ok) throw new Error("请求失败：" + resp.status);
          return resp.json();
        })
        .then(function (data) {
          btn.classList.toggle("is-liked", data.liked);
          var icon = btn.querySelector("[data-like-icon]");
          var count = btn.querySelector("[data-like-count]");
          if (icon) icon.textContent = data.liked ? "♥" : "♡";
          if (count) count.textContent = data.like_count;
          btn.setAttribute("title", data.liked ? "取消点赞" : "点赞");
        })
        .catch(function (err) {
          // 未登录时跳登录页，与后端 @login_required 行为一致
          if (String(err.message).indexOf("登录") >= 0) {
            window.location.href = "/accounts/login/?next=" +
              encodeURIComponent(window.location.pathname);
            return;
          }
          btn.setAttribute("title", err.message);
          window.alert(err.message);
        })
        .finally(function () {
          btn.disabled = false;
        });
    });
  });

  // ---------- 4. 带 data-auto-submit 的 select 变更即提交 ----------
  document.querySelectorAll("[data-auto-submit]").forEach(function (el) {
    el.addEventListener("change", function () {
      var form = el.closest("form");
      if (form) form.submit();
    });
  });
})();
