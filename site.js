// Shared behaviour for all pages. Each part only runs on pages that have the elements it needs.
(function () {
  // Collapse long author lists; the full list stays visible without JavaScript.
  document.querySelectorAll("span.authors").forEach(function (el) {
    var toggle = el.querySelector(".toggle");
    var more = toggle.textContent;
    el.classList.add("collapsible", "collapsed");
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", function () {
      var collapsed = el.classList.toggle("collapsed");
      toggle.textContent = collapsed ? more : "[show less]";
      toggle.setAttribute("aria-expanded", String(!collapsed));
    });
  });

  // Match the photo height to the text next to it.
  function fitPhoto() {
    var photo = document.querySelector("img.photo");
    if (!photo) {
      return;
    }
    var cell = photo.parentNode.nextElementSibling;
    var paragraphs = cell.getElementsByTagName("p");
    var top = cell.getElementsByTagName("name")[0].getBoundingClientRect().top;
    var bottom = paragraphs[paragraphs.length - 1].getBoundingClientRect().bottom;
    photo.style.setProperty("--photo-height", Math.round(bottom - top) + "px");
  }
  window.addEventListener("load", fitPhoto);
  window.addEventListener("resize", fitPhoto);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(fitPhoto);
  }

  // Footer date.
  var updated = document.getElementById("last-updated");
  if (updated) {
    updated.textContent = new Date(document.lastModified).toLocaleDateString();
  }

  // Use one snapshot for the date and all three numbers. The original dynamic
  // badges and the undated warning also work without JavaScript or a readable JSON file.
  async function showCitations(note) {
    var badges = Array.from(document.querySelectorAll("img[data-citation]"));
    try {
      var response = await fetch(note.dataset.source, { cache: "no-cache" });
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      var snapshot = await response.json();
      var checked = new Date(snapshot.checked + "T00:00:00Z");
      var counts = badges.map(function (badge) { return snapshot[badge.dataset.citation]; });
      if (Number.isNaN(checked.getTime()) || checked.toISOString().slice(0, 10) !== snapshot.checked ||
          checked > Date.now() ||
          counts.some(function (n) { return !Number.isSafeInteger(n) || n < 0; })) {
        throw new Error("Invalid citation data");
      }
      badges.forEach(function (badge, i) {
        badge.alt += ": " + counts[i];
        badge.src = "https://img.shields.io/badge/Citations-" + counts[i] +
          "-AF5266?labelColor=8A3A4D&logo=googlescholar&logoColor=white";
      });
      var date = document.createElement("time");
      date.dateTime = snapshot.checked;
      date.textContent = checked.toLocaleDateString("en-GB", {
        day: "numeric", month: "short", year: "numeric", timeZone: "UTC"
      });
      note.replaceChildren("last checked ", date);
      if (Date.now() - checked.getTime() > 30 * 86400000) {
        note.append(" (may be out of date)");
      }
    } catch (error) {
      note.textContent = "may be out of date (last check unavailable)";
      console.warn("Could not verify citation freshness", error);
    }
  }
  var citationCheck = document.getElementById("citation-check");
  if (citationCheck) {
    showCitations(citationCheck);
  }

  // Highlight the section currently on screen in the top bar.
  var navLinks = document.querySelectorAll("div.topbar nav.sections a");
  if (!navLinks.length) {
    return;
  }
  // The sticky bar can wrap to two or more lines on narrow screens.
  var bar = document.querySelector(".topbar");
  function fitSectionOffset() {
    document.documentElement.style.setProperty("--section-offset", (bar.offsetHeight + 8) + "px");
  }
  fitSectionOffset();
  if (window.ResizeObserver) {
    new ResizeObserver(fitSectionOffset).observe(bar);
  }
  var clickedLink = null;
  var settleTimer = null;

  function setActive(link) {
    for (var i = 0; i < navLinks.length; i++) {
      navLinks[i].classList.toggle("on", navLinks[i] === link);
    }
  }

  function sectionOnScreen() {
    var current = null;
    for (var i = 0; i < navLinks.length; i++) {
      var section = document.getElementById(navLinks[i].getAttribute("href").slice(1));
      if (section.getBoundingClientRect().top <= window.innerHeight * 0.3) {
        current = navLinks[i];
      }
    }
    var page = document.scrollingElement || document.documentElement;
    if (page.scrollTop + window.innerHeight >= page.scrollHeight - 2) {
      current = navLinks[navLinks.length - 1];
    }
    return current;
  }

  // A clicked section stays highlighted until its scroll has finished, even if the page
  // cannot scroll far enough to bring that section to the top.
  function holdClicked() {
    clearTimeout(settleTimer);
    settleTimer = setTimeout(function () {
      clickedLink = null;
    }, 200);
  }

  for (var k = 0; k < navLinks.length; k++) {
    navLinks[k].addEventListener("click", function () {
      clickedLink = this;
      setActive(clickedLink);
      holdClicked();
    });
    if (navLinks[k].getAttribute("href") === location.hash) {
      clickedLink = navLinks[k];
    }
  }

  window.addEventListener("scroll", function () {
    if (clickedLink) {
      holdClicked();
    } else {
      setActive(sectionOnScreen());
    }
  }, { passive: true });
  window.addEventListener("resize", function () {
    if (!clickedLink) {
      setActive(sectionOnScreen());
    }
  });
  setActive(clickedLink || sectionOnScreen());
  if (clickedLink) {
    holdClicked();
  }
})();
