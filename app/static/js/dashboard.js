(() => {
  const overview = document.getElementById('dashboard-overview');
  const riskMonitor = document.getElementById('student-risk-monitor');
  const navigationLinks = document.querySelectorAll('.sidebar-nav-link');

  if (overview && riskMonitor) {
    const views = [overview, riskMonitor];

    function activateView(activeViewId) {
      views.forEach((view) => {
        view.hidden = view.id !== activeViewId;
      });

      navigationLinks.forEach((link) => {
        const active = link.hash === `#${activeViewId}`;
        link.classList.toggle('is-active', active);
        if (active) {
          link.setAttribute('aria-current', 'page');
        } else {
          link.removeAttribute('aria-current');
        }
      });
    }

    const activateViewFromLocation = () => {
      const hash = window.location.hash;
      const filterParams = new URLSearchParams(window.location.search);
      const hasMonitorFilters = ['level', 'risk', 'q', 'search', 'sort']
        .some((name) => filterParams.has(name));
      let activeViewId = 'dashboard-overview';

      if (hash === '#student-risk-monitor' || hash === '#student-monitor'
        || (hash !== '#dashboard-overview'
          && (hasMonitorFilters || filterParams.get('tab') === 'monitor'))) {
        activeViewId = 'student-risk-monitor';
      }

      activateView(activeViewId);
    };

    navigationLinks.forEach((link) => {
      link.addEventListener('click', (event) => {
        const activeViewId = link.hash.slice(1);
        if (!views.some((view) => view.id === activeViewId)) {
          return;
        }

        event.preventDefault();
        activateView(activeViewId);
        if (window.location.hash !== link.hash) {
          window.history.pushState(null, '', link.hash);
        }
      });
    });

    activateViewFromLocation();
    window.addEventListener('hashchange', activateViewFromLocation);
    window.addEventListener('popstate', activateViewFromLocation);
  }

  const modal = document.getElementById('studentModal');
  const closeButton = document.getElementById('modalClose');
  const studentName = document.getElementById('modalStudentName');
  const studentSubtitle = document.getElementById('modalStudentSubtitle');
  const detailBody = document.getElementById('modalDetailBody');

  if (!modal || !closeButton || !studentName || !studentSubtitle || !detailBody) {
    return;
  }

  let lastTrigger = null;

  function addTextElement(parent, tagName, className, text) {
    const element = document.createElement(tagName);
    if (className) {
      element.className = className;
    }
    element.textContent = text;
    parent.appendChild(element);
    return element;
  }

  function appendSection(title) {
    const section = document.createElement('section');
    section.className = 'modal-section';
    addTextElement(section, 'h4', 'modal-section-title', title);
    detailBody.appendChild(section);
    return section;
  }

  function showStudent(studentData, trigger) {
    const student = studentData.student || {};
    const result = studentData.result || {};
    const level = String(studentData.level || 'GREEN').toLowerCase();
    const score = Number(studentData.score) || 0;
    lastTrigger = trigger;

    studentName.textContent = student.full_name || 'Student Diagnostic';
    studentSubtitle.textContent = `Roll number ${student.roll_no || 'N/A'} · Detailed risk breakdown`;
    detailBody.replaceChildren();

    const overview = document.createElement('div');
    overview.className = 'modal-risk-overview';
    const badge = addTextElement(overview, 'span', `badge-risk badge-${level}`, '');
    addTextElement(badge, 'span', `status-dot dot-${level}`, '');
    badge.appendChild(document.createTextNode(
      level === 'red' ? 'High Risk' : level === 'yellow' ? 'Moderate Risk' : 'On Track'
    ));
    addTextElement(overview, 'span', 'modal-risk-score', `${score}% risk score`);
    detailBody.appendChild(overview);

    const indicatorsSection = appendSection('Six risk indicators');
    const indicators = document.createElement('div');
    indicators.className = 'modal-indicators';
    (Array.isArray(studentData.indicators) ? studentData.indicators : []).forEach((indicator) => {
      const value = Math.max(0, Math.min(100, Number(indicator.value) || 0));
      const row = document.createElement('div');
      row.className = 'modal-indicator';
      addTextElement(row, 'span', '', indicator.name || 'Indicator');
      addTextElement(row, 'strong', '', `${value}${indicator.unit || '%'}`);
      const track = document.createElement('div');
      track.className = 'modal-indicator-track';
      const fill = document.createElement('span');
      fill.className = `modal-indicator-fill${value < 60 ? ' is-low' : ''}`;
      fill.style.width = `${value}%`;
      track.appendChild(fill);
      row.appendChild(track);
      indicators.appendChild(row);
    });
    if (!indicators.childElementCount) {
      addTextElement(indicators, 'p', 'modal-explanation', 'No indicator measurements are available.');
    }
    indicatorsSection.appendChild(indicators);

    const reasonsSection = appendSection('Risk signals');
    const reasons = Array.isArray(studentData.reasons) ? studentData.reasons : [];
    if (reasons.length) {
      const list = document.createElement('ul');
      list.className = 'modal-reason-list';
      reasons.forEach((reason) => addTextElement(list, 'li', '', reason));
      reasonsSection.appendChild(list);
    } else {
      addTextElement(reasonsSection, 'p', 'modal-explanation', 'No risk signals require follow-up.');
    }

    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-open');
    closeButton.focus();
  }

  function closeModal() {
    if (!modal.classList.contains('is-open')) {
      return;
    }
    modal.classList.remove('is-open');
    modal.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('modal-open');
    if (lastTrigger) {
      lastTrigger.focus();
    }
  }

  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const trigger = target && target.closest('.btn-student-detail');
    if (trigger) {
      try {
        showStudent(JSON.parse(trigger.dataset.student), trigger);
      } catch (error) {
        console.error('Unable to load student diagnostic details.', error);
      }
    }
  });

  closeButton.addEventListener('click', closeModal);
  modal.addEventListener('click', (event) => {
    if (event.target === modal) {
      closeModal();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeModal();
    }
  });
})();
