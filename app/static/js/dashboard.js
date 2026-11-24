(() => {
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

    const explanationSection = appendSection('Model explanation');
    addTextElement(
      explanationSection,
      'p',
      'modal-explanation',
      `Naive Bayes signal: ${result.nb_prediction || 'Not available'}. ` +
      `Leading SHAP driver: ${result.shap_driver || 'Not available'}` +
      (result.shap_impact ? ` (+${result.shap_impact}% impact).` : '.')
    );

    const reasonsSection = appendSection('Signals and recommended next step');
    const reasons = Array.isArray(studentData.reasons) ? studentData.reasons : [];
    const recourse = result.counterfactual_recourse;
    if (recourse) {
      addTextElement(reasonsSection, 'p', 'modal-explanation', `Suggested action: ${recourse}`);
    }
    if (reasons.length) {
      const list = document.createElement('ul');
      list.className = 'modal-reason-list';
      reasons.forEach((reason) => addTextElement(list, 'li', '', reason));
      reasonsSection.appendChild(list);
    } else if (!recourse) {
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
