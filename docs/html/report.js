// Hành vi chung cho báo cáo HTML: nút copy cho khối lệnh, đánh dấu mục đang đọc trong mục lục, nút đổi sáng / tối.
(function () {
  document.querySelectorAll(".cmd").forEach(function (box) {
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-label", "Copy lệnh");
    button.addEventListener("click", function () {
      var text = box.querySelector("pre").innerText.trim();
      navigator.clipboard.writeText(text).then(function () {
        button.textContent = "Đã copy";
        setTimeout(function () {
          button.textContent = "Copy";
        }, 1500);
      });
    });
    box.appendChild(button);
  });

  var links = Array.prototype.slice.call(document.querySelectorAll("nav.toc a"));
  var byId = {};
  links.forEach(function (a) {
    byId[a.getAttribute("href").slice(1)] = a;
  });
  var observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (a) {
          a.classList.remove("active");
        });
        var link = byId[e.target.id];
        if (link) link.classList.add("active");
      });
    },
    { rootMargin: "0px 0px -70% 0px" }
  );
  document.querySelectorAll("main h2[id]").forEach(function (h) {
    observer.observe(h);
  });

  var root = document.documentElement;
  var params = new URLSearchParams(location.search);
  var forced = params.get("theme");
  if (params.get("embed")) document.body.classList.add("embedded");
  var saved = localStorage.getItem("report-theme");
  // Studio truyền ?theme=dark|light khi nhúng; mở riêng thì theo lựa chọn đã lưu, chưa chọn thì theo hệ thống
  if (forced === "dark" || forced === "light") root.dataset.theme = forced;
  else if (saved) root.dataset.theme = saved;
  var toggle = document.querySelector(".theme-toggle");
  if (toggle)
    toggle.addEventListener("click", function () {
      var dark = root.dataset.theme
        ? root.dataset.theme === "dark"
        : matchMedia("(prefers-color-scheme: dark)").matches;
      root.dataset.theme = dark ? "light" : "dark";
      localStorage.setItem("report-theme", root.dataset.theme);
    });
})();
